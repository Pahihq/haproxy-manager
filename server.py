#!/usr/bin/env python3
"""Self-hosted relay control: standard-library HTTP app, SQLite, SSH operations."""
import math, base64, concurrent.futures, contextlib, datetime, hashlib, hmac, http.cookies, ipaddress, json, os, pathlib, re, secrets, sqlite3, subprocess, tempfile, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs
import bootstrap
from passkeys import PasskeyError, Passkeys
from config_rules import valid_host,port,label,bandwidth,route_data,render

ROOT=pathlib.Path(__file__).resolve().parent
DATA=pathlib.Path(os.environ.get('CONTROL_DATA',str(ROOT/'data'))); DATA.mkdir(mode=0o700,parents=True,exist_ok=True)
DB=DATA/'control.db'
KEY=os.environ.get('CONTROL_SSH_KEY',str(DATA/'id_ed25519'))
ORIGIN=os.environ.get('CONTROL_ORIGIN','http://127.0.0.1:8790')
SECURE=ORIGIN.startswith('https:')
LOCK=threading.RLock(); HOST_LOCKS={}; SESSIONS={}; ATTEMPTS={}
STOP=threading.Event()
DEMO=os.environ.get('CONTROL_DEMO')=='1'
AUTH_SLOTS=threading.BoundedSemaphore(4)
PASSKEYS = Passkeys(DATA / "passkeys.db", ORIGIN, "HAProxy Manager", os.environ.get("CONTROL_USERNAME", "admin")) if SECURE and not DEMO else None

@contextlib.contextmanager
def db():
    c=sqlite3.connect(DB,timeout=20); c.row_factory=sqlite3.Row; c.execute('pragma foreign_keys=on')
    try:
        with c: yield c
    finally: c.close()

def initialize():
    with db() as c:
        c.executescript('''pragma journal_mode=WAL;
        create table if not exists api_tokens(id text primary key,name text not null,digest text not null unique,created integer not null);
        create table if not exists hosts(id text primary key,name text not null,address text not null,ssh_user text not null,ssh_port integer not null default 22,adopt integer not null default 0,revision integer not null default 0,applied_revision integer not null default -1,status text not null default 'unknown',error text not null default '',last_seen integer default 0);
        create table if not exists routes(id text primary key,host_id text not null references hosts(id),name text not null,listen_port integer not null,upstream text not null,upstream_port integer not null,sni text not null default '',enabled integer not null default 1);
        create table if not exists samples(id integer primary key,ts integer not null,host_id text not null,route_id text not null,bytes_in integer not null,bytes_out integer not null,sessions integer not null,rate_in real not null,rate_out real not null,health text not null);
        create index if not exists samples_route_time on samples(route_id,ts);
        create table if not exists counters(route_id text primary key,ts integer not null,bin integer not null,bout integer not null);
        create table if not exists history(id integer primary key,ts integer not null,host_id text,action text not null,message text not null,config text,routes text);
        create table if not exists host_resources(host_id text primary key,ts integer not null,payload text not null);
        create table if not exists resource_samples(id integer primary key,host_id text not null,ts integer not null,cpu_percent real,ram_percent real,swap_percent real,disk_percent real,net_rx real,net_tx real,load1 real);
        create index if not exists resource_host_time on resource_samples(host_id,ts);
        create index if not exists resource_time on resource_samples(ts);
        ''')
        columns={r['name'] for r in c.execute('pragma table_info(routes)')}
        if 'protocol' not in columns:c.execute("alter table routes add column protocol text not null default 'tcp'")
        for field in ('upload_mbps','download_mbps','proxy_protocol'):
            if field not in columns:c.execute(f'alter table routes add column {field} integer not null default 0')
    password=DATA/'password.json'
    if not password.exists():
        plain=os.environ.get('CONTROL_INITIAL_PASSWORD') or secrets.token_urlsafe(20)
        salt=secrets.token_hex(16)
        password.write_text(json.dumps({'salt':salt,'hash':hashlib.scrypt(plain.encode(),salt=bytes.fromhex(salt),n=16384,r=8,p=1).hex()})); password.chmod(0o600)
        if not os.environ.get('CONTROL_INITIAL_PASSWORD'):
            (DATA/'initial-password').write_text(plain+'\n'); (DATA/'initial-password').chmod(0o600)


def audit(host,action,message,config=None,routes=None):
    with db() as c:c.execute('insert into history(ts,host_id,action,message,config,routes) values(?,?,?,?,?,?)',(int(time.time()),host,action,message,config,json.dumps(routes) if routes is not None else None))

def host_lock(host_id):
    with LOCK:return HOST_LOCKS.setdefault(host_id,threading.RLock())

def remote(host,payload):
    if DEMO:
        if payload['action']=='probe':return [{'name':r['name'],'ok':True,'demo':True,'tcp_ms':None,'addresses':[]} for r in get_routes(host['id'])]
        if payload['action']=='stats':return {'rows':[],'active':'demo'}
        return {'ok':True,'demo':True,'message':'Изменение сохранено только на локальном стенде'}
    # The SSH command is fixed. All variable operation data travels as JSON on stdin.
    key_path=pathlib.Path(KEY)
    if not key_path.is_file():raise ValueError('Отдельный SSH-ключ панели не настроен')
    if key_path.stat().st_mode&0o077:raise ValueError('SSH-ключ должен иметь права 0600')
    cmd=['ssh','-F','/dev/null','-i',KEY,'-o','IdentitiesOnly=yes','-o','IdentityAgent=none','-o','BatchMode=yes','-o','StrictHostKeyChecking=accept-new','-o',f'UserKnownHostsFile={DATA}/known_hosts','-o','ConnectTimeout=8','-o','ServerAliveInterval=10','-o','ServerAliveCountMax=2','-p',str(host['ssh_port']),host['ssh_user']+'@'+host['address']]
    command='/usr/bin/python3 /usr/local/lib/wow-relay/agent.py'
    if host['ssh_user']!='root':command='sudo -n '+command
    p=subprocess.run(cmd+[command],input=json.dumps(payload),capture_output=True,text=True,timeout=230)
    try:r=json.loads(p.stdout)
    except ValueError:raise ValueError((p.stderr or p.stdout or 'SSH failed')[-1800:])
    if not r.get('ok'):raise ValueError(r.get('error','Remote operation failed'))
    if p.returncode:raise ValueError('SSH returned nonzero status')
    return r['result']

def prepare_host(hid,password=''):
    with host_lock(hid):
        host=get_host(hid)
        try:
            if not DEMO:
                if password:bootstrap.install(ROOT,DATA,KEY,host,password)
                else:
                    try:remote(host,{'action':'stats'})
                    except ValueError:bootstrap.install(ROOT,DATA,KEY,host)
            result=remote(host,{'action':'install'})
            collect_host(host)
            audit(hid,'install','Агент и HAProxy установлены')
            return result
        except Exception:
            with db() as c:c.execute("update hosts set status='offline',error=? where id=?",('Установка не завершена. Проверьте SSH-доступ и повторите подготовку.',hid))
            audit(hid,'install_error','Установка не завершена; проверьте SSH-доступ')
            raise

def get_host(hid):
    with db() as c:r=c.execute('select * from hosts where id=?',(hid,)).fetchone()
    if not r:raise ValueError('Сервер не найден')
    return dict(r)

def get_routes(hid):
    with db() as c:return [dict(x) for x in c.execute('select * from routes where host_id=? order by listen_port,name',(hid,))]

def apply_host(hid,rollback=None):
    with host_lock(hid):
        host=get_host(hid); routes=get_routes(hid)
        if rollback is not None:
            with db() as c:old=c.execute('select * from history where id=? and host_id=? and config is not null',(int(rollback),hid)).fetchone()
            if not old:raise ValueError('Версия не найдена')
            routes=json.loads(old['routes'])
        config=render(routes)
        try:
            result=remote(host,{'action':'apply','config':config,'routes':routes,'adopt':bool(host['adopt'])})
            with db() as c:
                if rollback is not None:
                    c.execute('delete from routes where host_id=?',(hid,))
                    for r in routes:c.execute('insert into routes(id,host_id,name,listen_port,upstream,upstream_port,sni,enabled,upload_mbps,download_mbps,protocol,proxy_protocol) values(?,?,?,?,?,?,?,?,?,?,?,?)',tuple(r.get(k,'tcp' if k=='protocol' else 0) for k in ['id','host_id','name','listen_port','upstream','upstream_port','sni','enabled','upload_mbps','download_mbps','protocol','proxy_protocol']))
                    c.execute('update hosts set revision=revision+1 where id=?',(hid,))
                c.execute("update hosts set applied_revision=revision,status='online',error='' where id=?",(hid,))
            audit(hid,'rollback' if rollback else 'apply','Конфигурация проверена и применена',config,routes)
            return result
        except Exception as e:
            audit(hid,'error',str(e)); raise


def finite(value):
    if value is None or isinstance(value,bool):return None
    try:number=float(value)
    except (ValueError,TypeError):return None
    return number if math.isfinite(number) else None


def store_resources(c,hid,resources,now):
    if not isinstance(resources,dict):return
    network=resources.get('network') or {};network['rx_bytes_per_second']=None;network['tx_bytes_per_second']=None
    old=c.execute('select ts,payload from host_resources where host_id=?',(hid,)).fetchone()
    if old:
        previous=json.loads(old['payload']);elapsed=now-old['ts'];last_net=previous.get('network') or {}
        same_boot=bool(resources.get('boot_id')) and resources.get('boot_id')==previous.get('boot_id')
        same_interfaces=sorted(x.get('name','') for x in network.get('interfaces',[]))==sorted(x.get('name','') for x in last_net.get('interfaces',[]))
        if same_boot and same_interfaces and network.get('available') and 0<elapsed<=120:
            for direction in ['rx','tx']:
                current=finite(network.get(direction+'_bytes'));before=finite(last_net.get(direction+'_bytes'))
                if current is not None and before is not None and current>=before:network[direction+'_bytes_per_second']=(current-before)/elapsed
    resources['network']=network;resources['collected_at']=now
    cpu=resources.get('cpu') or {};memory=resources.get('memory') or {};disks=resources.get('disks') or [];disk=next((x for x in disks if x.get('mount')=='/'),disks[0] if disks else {})
    load=resources.get('load_average') or []
    try:payload=json.dumps(resources,allow_nan=False)
    except (ValueError,TypeError):return
    c.execute('insert or replace into host_resources values(?,?,?)',(hid,now,payload))
    c.execute('insert into resource_samples(host_id,ts,cpu_percent,ram_percent,swap_percent,disk_percent,net_rx,net_tx,load1) values(?,?,?,?,?,?,?,?,?)',
              (hid,now,finite(cpu.get('percent')),finite(memory.get('percent')),finite(memory.get('swap_percent')),finite(disk.get('percent')),finite(network.get('rx_bytes_per_second')),finite(network.get('tx_bytes_per_second')),finite(load[0]) if load else None))


def collect_host(host):
    try:
        result=remote(host,{'action':'stats'}); now=int(time.time())
        with db() as c:
            updated = c.execute("update hosts set status='online',error='',last_seen=? where id=?",(now,host['id']))
            if not updated.rowcount:
                return
            store_resources(c,host['id'],result.get('resources'),now)
            for r in get_routes(host['id']):
                name='route_'+r['id']; row=next((x for x in result['rows'] if x.get('pxname')==name and x.get('svname')=='BACKEND'),None)
                server=next((x for x in result['rows'] if x.get('pxname')==name and x.get('svname')=='origin'),{})
                if not row:continue
                bi=int(row.get('bin') or 0); bo=int(row.get('bout') or 0)
                previous=c.execute('select * from counters where route_id=?',(r['id'],)).fetchone()
                # New route: include counters since activation. Reset/reload: start a new counter epoch.
                di=bi if previous is None or bi<previous['bin'] else bi-previous['bin']
                do=bo if previous is None or bo<previous['bout'] else bo-previous['bout']
                elapsed=max(1,now-previous['ts']) if previous else 0
                c.execute('insert into samples(ts,host_id,route_id,bytes_in,bytes_out,sessions,rate_in,rate_out,health) values(?,?,?,?,?,?,?,?,?)',(now,host['id'],r['id'],di,do,int(row.get('scur') or 0),di/elapsed if elapsed else 0,do/elapsed if elapsed else 0,server.get('status','UNKNOWN')))
                c.execute('insert or replace into counters values(?,?,?,?)',(r['id'],now,bi,bo))
    except Exception as e:
        with db() as c:c.execute("update hosts set status='offline',error=? where id=?",(str(e)[-1500:],host['id']))

def collector():
    while not STOP.is_set():
        with db() as c:hosts=[dict(x) for x in c.execute('select * from hosts')]
        if hosts:
            with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:list(pool.map(collect_host,hosts))
        try:
            with db() as c:c.execute('delete from resource_samples where ts<?',(int(time.time())-30*86400,))
        except sqlite3.Error:pass
        STOP.wait(20)

def state(hours=24):
    if hours not in (1,6,24,168):raise ValueError('Период: 1, 6, 24 или 168 часов')
    bucket=60 if hours==1 else (3600 if hours==168 else 300)
    now=int(time.time()); midnight=int(datetime.datetime.now(datetime.timezone.utc).replace(hour=0,minute=0,second=0,microsecond=0).timestamp()); month=int(datetime.datetime.now(datetime.timezone.utc).replace(day=1,hour=0,minute=0,second=0,microsecond=0).timestamp())
    with db() as c:
        hosts=[dict(x) for x in c.execute('select * from hosts order by name')]
        snapshots={x['host_id']:x for x in c.execute('select * from host_resources')}
        for host in hosts:
            record=snapshots.get(host['id']);host['resources']=json.loads(record['payload']) if record else None;host['resources_ts']=record['ts'] if record else None
        resource_rows=c.execute('select host_id,cast(ts/? as integer)*? ts,avg(cpu_percent) cpu,avg(ram_percent) memory,avg(disk_percent) disk,avg(net_rx) rx,avg(net_tx) tx from resource_samples where ts>=? group by host_id,cast(ts/? as integer) order by ts',(bucket,bucket,now-hours*3600,bucket)).fetchall()
        grouped_resources={}
        for row in resource_rows:point=dict(row);grouped_resources.setdefault(point.pop('host_id'),[]).append(point)
        resource_series=[{'host_id':hid,'points':points} for hid,points in grouped_resources.items()]
        routes=[dict(x) for x in c.execute('select * from routes order by name')]
        for r in routes:
            totals=c.execute('select coalesce(sum(bytes_in),0) i,coalesce(sum(bytes_out),0) o,coalesce(sum(case when ts>=? then bytes_in+bytes_out else 0 end),0) today,coalesce(sum(case when ts>=? then bytes_in+bytes_out else 0 end),0) month from samples where route_id=?',(midnight,month,r['id'])).fetchone();r.update(dict(totals))
            last=c.execute('select sessions,rate_in,rate_out,health,ts from samples where route_id=? order by ts desc limit 1',(r['id'],)).fetchone();r['live']=dict(last) if last else None
        history=[dict(x) for x in c.execute('select id,ts,host_id,action,message,(config is not null) as restorable from history order by id desc limit 50')]
        series=[dict(x) for x in c.execute('select cast(ts/300 as integer)*300 ts,sum(bytes_in) bytes_in,sum(bytes_out) bytes_out from samples where ts>=? group by cast(ts/300 as integer) order by ts',(now-86400,))]
        grouped=[dict(x) for x in c.execute('select route_id,cast(ts/? as integer)*? ts,sum(bytes_in) bytes_in,sum(bytes_out) bytes_out,avg(rate_in) rate_in,avg(rate_out) rate_out from samples where ts>=? group by route_id,cast(ts/? as integer) order by ts',(bucket,bucket,now-hours*3600,bucket))]
        by_node={}
        for point in grouped:by_node.setdefault(point.pop('route_id'),[]).append(point)
        node_series=[{'route_id':rid,'points':points} for rid,points in by_node.items()]
        totals=dict(c.execute('select coalesce(sum(bytes_in),0) bytes_in,coalesce(sum(bytes_out),0) bytes_out,coalesce(sum(case when ts>=? then bytes_in+bytes_out else 0 end),0) today,coalesce(sum(case when ts>=? then bytes_in+bytes_out else 0 end),0) month from samples',(midnight,month)).fetchone())
    pub=pathlib.Path(KEY+'.pub');return {'hosts':hosts,'routes':routes,'history':history,'series':series,'node_series':node_series,'resource_series':resource_series,'range_hours':hours,'bucket_seconds':bucket,'demo':DEMO,'totals':totals,'public_key':pub.read_text().strip() if pub.exists() else '', 'now':now,'timezone':'UTC'}

class Handler(BaseHTTPRequestHandler):
    server_version='RelayControl'
    sys_version=''
    def setup(self):
        super().setup();self.connection.settimeout(12)
        self.read_deadline=threading.Timer(12,self.expire_read);self.read_deadline.daemon=True;self.read_deadline.start()
    def expire_read(self):
        try:self.connection.shutdown(__import__('socket').SHUT_RDWR)
        except OSError:pass
    def cancel_deadline(self):
        deadline=getattr(self,'read_deadline',None)
        if deadline:deadline.cancel()
    def finish(self):
        self.cancel_deadline()
        try:super().finish()
        except (BrokenPipeError,ConnectionResetError):pass
    def version_string(self):return self.server_version
    def log_message(self,fmt,*args):pass
    def reply(self,status,data,extra=None):
        body=json.dumps(data,ensure_ascii=False).encode();self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.headers_security()
        for k,v in (extra or {}).items():self.send_header(k,v)
        self.end_headers()
        if self.command!='HEAD': self.wfile.write(body)
    def headers_security(self):
        self.send_header('X-Content-Type-Options','nosniff');self.send_header('X-Frame-Options','DENY');self.send_header('Referrer-Policy','same-origin');self.send_header('Content-Security-Policy',"default-src 'self'; object-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
    def session(self):
        try:
            cookies=http.cookies.SimpleCookie(self.headers.get('Cookie',''));token=cookies['relay_session'].value
        except (KeyError,http.cookies.CookieError):return None
        with LOCK:
            sess=SESSIONS.get(token)
            if sess and sess['expires']>time.time():return sess
            if sess:del SESSIONS[token]
        return None
    def api_identity(self):
        authorization=self.headers.get('Authorization','')
        if authorization:
            if not authorization.startswith('Bearer '):return None
            token=authorization[7:]
            if len(token)>256:return None
            digest=hashlib.sha256(token.encode()).hexdigest()
            with db() as c:row=c.execute('select id from api_tokens where digest=?',(digest,)).fetchone()
            return {'api_token':row['id']} if row else None
        return self.session()
    def body(self):
        if self.headers.get('Transfer-Encoding'):raise ValueError('Передайте JSON с известным размером')
        if self.headers.get('Content-Type','').split(';')[0].strip().lower()!='application/json':raise ValueError('Ожидается application/json')
        n=int(self.headers.get('Content-Length','0'))
        if n<0 or n>65536:raise ValueError('Размер JSON должен быть от 0 до 65536 байт')
        raw=self.rfile.read(n);self.cancel_deadline()
        data=json.loads(raw or b'{}')
        if not isinstance(data,dict):raise ValueError('Ожидается JSON-объект')
        return data
    def do_HEAD(self):
        self.do_GET()
    def do_GET(self):
        self.cancel_deadline()
        path=urlparse(self.path).path
        if path=='/api/session':
            s=self.session();return self.reply(200,{'authenticated':bool(s),'csrf':s['csrf'] if s else None, 'passkeys': PASSKEYS is not None})
        if path.startswith('/api/'):
            if not self.api_identity():return self.reply(401,{'error':'Войдите в панель или передайте Bearer-токен'})
            if path=='/api/tokens':
                if not self.session() or self.headers.get('Authorization'):return self.reply(403,{'error':'Управление токенами доступно только через вход в панель'})
                with db() as c:tokens=[dict(x) for x in c.execute('select id,name,created from api_tokens order by created desc')]
                return self.reply(200,{'tokens':tokens})
            if path=='/api/hosts':return self.reply(200,{'hosts':state()['hosts']})
            if path=='/api/routes':
                with db() as c:routes=[dict(x) for x in c.execute('select * from routes order by name')]
                return self.reply(200,{'routes':routes})
            if path=='/api/docs':return self.reply(200,{'documentation':(ROOT/'docs/API.md').read_text()})
            if path=='/api/state':
                try:return self.reply(200,state(int(parse_qs(urlparse(self.path).query).get('hours',['24'])[0])))
                except ValueError as e:return self.reply(400,{'error':str(e)})
            return self.reply(404,{'error':'Не найдено'})
        files={'/passkeys.js':'passkeys.js','/':'index.html','/app.js':'app.js','/style.css':'style.css','/help.js':'help.js','/monitor.js':'monitor.js'}
        if path not in files:return self.reply(404,{'error':'Не найдено'})
        body=(ROOT/'static'/files[path]).read_bytes();self.send_response(200);self.send_header('Content-Type',{'/passkeys.js':'text/javascript; charset=utf-8','/':'text/html; charset=utf-8','/app.js':'text/javascript; charset=utf-8','/style.css':'text/css; charset=utf-8','/help.js':'text/javascript; charset=utf-8','/monitor.js':'text/javascript; charset=utf-8'}[path]);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-cache');self.headers_security();self.end_headers()
        if self.command!='HEAD': self.wfile.write(body)
    def create_session(self):
        now = time.time()
        token=secrets.token_urlsafe(32);sess={'csrf':secrets.token_urlsafe(24),'expires':now+43200}
        with LOCK:
            for old_token,old_session in list(SESSIONS.items()):
                if old_session['expires']<=now:del SESSIONS[old_token]
            while len(SESSIONS)>=256:SESSIONS.pop(next(iter(SESSIONS)))
            SESSIONS[token]=sess
        return self.reply(200,{'csrf':sess['csrf']},{'Set-Cookie':'relay_session='+token+'; Path=/; HttpOnly; SameSite=Strict; Max-Age=43200'+('; Secure' if SECURE else '')})

    def passkey(self, path):
        parts = path.split('/')
        if not PASSKEYS or len(parts) != 5 or parts[3] not in ('register', 'login') or parts[4] not in ('options', 'finish'):
            return self.reply(404, {'error': 'Ключи доступа недоступны'})
        if self.headers.get('Origin') != ORIGIN:
            return self.reply(403, {'error': 'Origin denied'})
        register = parts[3] == 'register'
        binding = ''
        if register:
            session = self.session()
            if not session or not hmac.compare_digest(self.headers.get('X-CSRF-Token', ''), session['csrf']):
                return self.reply(403, {'error': 'Войдите в панель'})
            binding = session['csrf']
        payload = self.body()
        try:
            if parts[4] == 'options':
                return self.reply(200, PASSKEYS.options(register, binding))
            PASSKEYS.finish(register, binding, payload)
        except PasskeyError as error:
            return self.reply(400, {'error': str(error)})
        return self.reply(200, {}) if register else self.create_session()

    def do_POST(self):
        try:self.post()
        except (ValueError,KeyError,TypeError,sqlite3.IntegrityError) as e:self.reply(400,{'error':str(e)})
        except Exception as e:self.reply(500,{'error':str(e)[-1500:]})
    def post(self):
        path=urlparse(self.path).path
        if self.headers.get('Origin') and self.headers['Origin']!=ORIGIN:return self.reply(403,{'error':'Origin denied'})
        if path.startswith('/api/passkey/'):
            return self.passkey(path)
        if path!='/api/login':
            sess=self.api_identity()
            if not sess:return self.reply(401,{'error':'Войдите в панель'})
            if not sess.get('api_token') and not hmac.compare_digest(self.headers.get('X-CSRF-Token',''),sess['csrf']):return self.reply(403,{'error':'Обновите страницу'})
        p=self.body()
        if path=='/api/login':
            ip=self.headers.get('X-Real-IP',self.client_address[0]);now=time.time()
            with LOCK:
                for old_ip,old_attempts in list(ATTEMPTS.items()):
                    if not old_attempts or old_attempts[-1]<=now-900:ATTEMPTS.pop(old_ip,None)
                while len(ATTEMPTS)>=4096:ATTEMPTS.pop(next(iter(ATTEMPTS)))
                attempts=[x for x in ATTEMPTS.get(ip,[]) if x>now-900];ATTEMPTS[ip]=attempts
                if len(attempts)>=10:return self.reply(429,{'error':'Слишком много попыток. Повторите через 15 минут.'})
                attempts.append(now)
            password=str(p.get('password',''))
            if len(password)>1024:return self.reply(400,{'error':'Пароль слишком длинный'})
            if not AUTH_SLOTS.acquire(blocking=False):return self.reply(429,{'error':'Сервер занят. Повторите вход через несколько секунд.'})
            try:
                stored=json.loads((DATA/'password.json').read_text());digest=hashlib.scrypt(password.encode(),salt=bytes.fromhex(stored['salt']),n=16384,r=8,p=1).hex()
            finally:AUTH_SLOTS.release()
            if not hmac.compare_digest(digest,stored['hash']) or not hmac.compare_digest(str(p.get('username','')),os.environ.get('CONTROL_USERNAME','admin')):return self.reply(401,{'error':'Неверный логин или пароль'})
            with LOCK:
                ATTEMPTS.pop(ip, None)
            return self.create_session()
        sess=self.api_identity()
        if not sess:return self.reply(401,{'error':'Войдите в панель'})
        if not sess.get('api_token') and not hmac.compare_digest(self.headers.get('X-CSRF-Token',''),sess['csrf']):return self.reply(403,{'error':'Обновите страницу'})
        if sess.get('api_token') and path in ('/api/logout','/api/password','/api/tokens/create','/api/tokens/revoke'):
            return self.reply(403,{'error':'Для управления доступом войдите в панель'})
        if path=='/api/tokens/create':
            name=label(p.get('name','API'))
            token='wow_'+secrets.token_urlsafe(32);tid=secrets.token_hex(8)
            with db() as c:
                if c.execute('select count(*) from api_tokens').fetchone()[0]>=50:raise ValueError('Не более 50 токенов')
                c.execute('insert into api_tokens values(?,?,?,?)',(tid,name,hashlib.sha256(token.encode()).hexdigest(),int(time.time())))
            audit(None,'api_token','Создан API-токен: '+name)
            return self.reply(201,{'id':tid,'token':token})
        if path=='/api/tokens/revoke':
            with db() as c:c.execute('delete from api_tokens where id=?',(p['id'],))
            audit(None,'api_token','API-токен отозван')
            return self.reply(200,{'ok':True})
        if path=='/api/logout':
            with LOCK:
                for token,s in list(SESSIONS.items()):
                    if s is sess:del SESSIONS[token]
            return self.reply(200,{}, {'Set-Cookie':'relay_session=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0'})
        if path=='/api/password':
            value=str(p.get('password',''))
            if not 14<=len(value)<=1024:raise ValueError('Пароль должен содержать минимум 14 символов')
            salt=secrets.token_hex(16);stored={'salt':salt,'hash':hashlib.scrypt(value.encode(),salt=bytes.fromhex(salt),n=16384,r=8,p=1).hex()}
            with tempfile.NamedTemporaryFile(mode='w',dir=DATA,delete=False,prefix='.password-') as f:
                json.dump(stored,f);f.flush();os.fsync(f.fileno());temporary=pathlib.Path(f.name)
            try:temporary.chmod(0o600);os.replace(temporary,DATA/'password.json')
            finally:
                if temporary.exists():temporary.unlink()
            bootstrap=DATA/'initial-password'
            if bootstrap.exists():bootstrap.unlink()
            with LOCK:
                for token,s in list(SESSIONS.items()):
                    if s is not sess:del SESSIONS[token]
            audit(None,'password','Пароль изменён');return self.reply(200,{'ok':True})
        if path=='/api/hosts/save':
            hid=p.get('id') or secrets.token_hex(6);address=valid_host(p['address']);user=str(p.get('ssh_user','root')).strip()
            if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_-]{0,31}',user):raise ValueError('Некорректный SSH-пользователь')
            values=(label(p['name']),address,user,port(p.get('ssh_port',22)),int(bool(p.get('adopt',False))))
            with host_lock(hid),db() as c:
                if p.get('id'):
                    old_host=get_host(hid)
                    changed_target=any(old_host[k]!=v for k,v in [('address',address),('ssh_user',user),('ssh_port',values[3])])
                    c.execute('update hosts set name=?,address=?,ssh_user=?,ssh_port=?,adopt=?,revision=revision+? where id=?',values+(int(changed_target),hid))
                else:c.execute('insert into hosts(name,address,ssh_user,ssh_port,adopt,id) values(?,?,?,?,?,?)',values+(hid,))
            audit(hid,'host','Сервер сохранён')
            if p.get('install_agent',not bool(p.get('id'))):
                try:prepare_host(hid,p.get('bootstrap_password',''))
                except Exception as e:return self.reply(200,{'id':hid,'installed':False,'error':str(e)})
                return self.reply(200,{'id':hid,'installed':True})
            return self.reply(200,{'id':hid})
        if path in ('/api/hosts/delete', '/api/hosts/detach'):
            hid = p['id']
            detach = path == '/api/hosts/detach'
            with host_lock(hid), db() as c:
                c.execute('BEGIN IMMEDIATE')
                host = c.execute('SELECT * FROM hosts WHERE id=?', (hid,)).fetchone()
                if not host:
                    raise ValueError('Сервер не найден')
                if detach:
                    if host['status'] == 'online' and (DEMO or time.time() - (host['last_seen'] or 0) < 90):
                        raise ValueError('Сервер в сети. Удалите направления и примените конфигурацию.')
                    removed = c.execute('DELETE FROM routes WHERE host_id=?', (hid,)).rowcount
                    message = f'Сервер исключён без подключения. Удалено направлений: {removed}.'
                else:
                    if c.execute('SELECT 1 FROM routes WHERE host_id=? LIMIT 1', (hid,)).fetchone():
                        raise ValueError('Сначала удалите подключения и примените конфигурацию')
                    if host['revision'] != host['applied_revision']:
                        raise ValueError('Сначала примените конфигурацию без подключений')
                    message = 'Сервер исключён из панели; HAProxy сохранён'
                c.execute('DELETE FROM hosts WHERE id=?', (hid,))
                c.execute('INSERT INTO history(ts,host_id,action,message) VALUES (?,?,?,?)',
                          (int(time.time()), hid, 'delete', message))
            return self.reply(200, {'ok': True})
        if path=='/api/routes/save':
            hid=p['host_id'];get_host(hid);rid=p.get('id') or secrets.token_hex(6)
            with host_lock(hid),db() as c:
                existing=get_routes(hid)
                if p.get('id') and not any(x['id']==rid for x in existing):raise ValueError('Подключение не найдено')
                old_route=next((x for x in existing if x['id']==rid),{})
                r=route_data({**old_route,**p})
                proposed=[x for x in existing if x['id']!=rid]+[dict(r,id=rid,host_id=hid)];render(proposed)
                c.execute('insert into routes(id,host_id,protocol,name,listen_port,upstream,upstream_port,sni,enabled,upload_mbps,download_mbps,proxy_protocol) values(?,?,?,?,?,?,?,?,?,?,?,?) on conflict(id) do update set protocol=excluded.protocol,name=excluded.name,listen_port=excluded.listen_port,upstream=excluded.upstream,upstream_port=excluded.upstream_port,sni=excluded.sni,enabled=excluded.enabled,upload_mbps=excluded.upload_mbps,download_mbps=excluded.download_mbps,proxy_protocol=excluded.proxy_protocol',(rid,hid,*r.values()))
                c.execute('update hosts set revision=revision+1 where id=?',(hid,))
            audit(hid,'route','Подключение сохранено: '+r['name']);return self.reply(200,{'id':rid})
        if path=='/api/routes/delete':
            with db() as c:r=c.execute('select * from routes where id=?',(p['id'],)).fetchone()
            if not r:raise ValueError('Подключение не найдено')
            with host_lock(r['host_id']),db() as c:c.execute('delete from routes where id=?',(p['id'],));c.execute('update hosts set revision=revision+1 where id=?',(r['host_id'],))
            audit(r['host_id'],'route','Подключение удалено из черновика: '+r['name']);return self.reply(200,{'ok':True})
        if path=='/api/hosts/preview':return self.reply(200,{'config':render(get_routes(p['id']))})
        if path=='/api/hosts/apply':return self.reply(200,apply_host(p['id']))
        if path=='/api/hosts/rollback':return self.reply(200,apply_host(p['id'],p['version']))
        if path=='/api/hosts/install':
            return self.reply(200,prepare_host(p['id'],p.get('bootstrap_password','')))
        if path=='/api/hosts/probe':return self.reply(200,remote(get_host(p['id']),{'action':'probe','routes':get_routes(p['id'])}))
        if path=='/api/hosts/refresh':collect_host(get_host(p['id']));return self.reply(200,{'ok':True})
        return self.reply(404,{'error':'Не найдено'})

class ControlHTTPServer(ThreadingHTTPServer):
    daemon_threads=True
    request_queue_size=64
    def __init__(self,*args,**kwargs):
        self.slots=threading.BoundedSemaphore(32);super().__init__(*args,**kwargs)
    def process_request(self,request,address):
        if not self.slots.acquire(blocking=False):
            try:request.settimeout(1);request.sendall(b'HTTP/1.0 503 Service Unavailable\r\nContent-Length: 0\r\nConnection: close\r\n\r\n')
            finally:self.shutdown_request(request)
            return
        try:super().process_request(request,address)
        except Exception:self.slots.release();raise
    def process_request_thread(self,request,address):
        try:super().process_request_thread(request,address)
        finally:self.slots.release()

if __name__=='__main__':
    initialize()
    if DEMO:
        from demo_data import seed,seed_resources
        seed(db);seed_resources(db)
    else:threading.Thread(target=collector,daemon=True).start()
    server=ControlHTTPServer((os.environ.get('CONTROL_BIND','127.0.0.1'),int(os.environ.get('CONTROL_PORT','8790'))),Handler)
    server.serve_forever()
