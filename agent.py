"""Remote HAProxy operations. Input is a JSON document, transported over SSH."""
import csv, io, json, os, pathlib, socket, subprocess, sys, tempfile, time, fcntl, ssl, hashlib, ipaddress, struct
from config_rules import render,route_data
from resource_metrics import collect as collect_resources

def run(args, **kw):
    p = subprocess.run(args, text=True, capture_output=True, timeout=180, **kw)
    if p.returncode: raise RuntimeError((p.stderr or p.stdout)[-3000:])
    return p.stdout

def send_proxy_v2(sock):
    # Use the probe's actual endpoints; never impersonate an arbitrary client.
    source, sport = sock.getsockname()[:2]
    dest, dport = sock.getpeername()[:2]
    src, dst = ipaddress.ip_address(source), ipaddress.ip_address(dest)
    if src.version != dst.version:raise ValueError('PROXY address families differ')
    address = src.packed + dst.packed + struct.pack('!HH', sport, dport)
    family = 0x11 if src.version == 4 else 0x21
    sock.sendall(b'\r\n\r\n\x00\r\nQUIT\n' + struct.pack('!BBH', 0x21, family, len(address)) + address)


def main(p):
    action = p['action']
    if action == 'stats':
        rows=[];proxy_error=''
        try:
            with socket.socket(socket.AF_UNIX) as sock:
                sock.settimeout(5);sock.connect('/run/haproxy/control.sock');sock.sendall(b'show stat\n');sock.shutdown(socket.SHUT_WR)
                data=b''
                while True:
                    chunk=sock.recv(65536)
                    if not chunk:break
                    data+=chunk
                    if len(data)>4*1024*1024:raise ValueError('Statistics response too large')
            rows=list(csv.DictReader(io.StringIO(data.decode().lstrip('# '))))
        except (OSError,ValueError) as exc:proxy_error=str(exc)
        services={}
        for name,unit in [('haproxy','haproxy'),('udp','wow-udp-relay')]:
            try:
                result=subprocess.run(['systemctl','is-active',unit],capture_output=True,text=True,timeout=3)
                services[name]=result.stdout.strip() or 'unknown'
            except (OSError,subprocess.TimeoutExpired):services[name]='unknown'
        metrics=pathlib.Path('/var/lib/wow-relay-udp/metrics.json')
        try:
            if metrics.exists():
                udp=json.loads(metrics.read_text());fresh=time.time()-udp.get('ts',0)<30 and services['udp']=='active'
                for rid,item in udp.get('routes',{}).items():
                    rows.append({'pxname':'route_'+rid,'svname':'BACKEND','bin':str(item['bytes_in']),'bout':str(item['bytes_out']),'scur':str(item['sessions'])})
                    rows.append({'pxname':'route_'+rid,'svname':'origin','status':item.get('health','UNKNOWN') if fresh else 'STALE'})
        except (OSError,ValueError,KeyError):pass
        try:resources=collect_resources();resources['services']=services
        except (OSError,ValueError):resources=None
        return {'rows':rows,'active':services['haproxy'],'proxy_error':proxy_error,'resources':resources,'services':services}
    if action == 'probe':
        result = []
        for r in p['routes']:
            item = {'name':r['name']}
            try:
                item['addresses'] = sorted(set(x[4][0] for x in socket.getaddrinfo(r['upstream'],r['upstream_port'],type=socket.SOCK_STREAM)))
                if r.get('protocol')=='udp':
                    item.update(ok=True,udp=True,note='Проверен только DNS. Универсальной проверки доступности UDP нет.');result.append(item);continue
                t = time.monotonic()
                with socket.create_connection((r['upstream'],r['upstream_port']),timeout=6) as s:
                    item['tcp_ms'] = round((time.monotonic()-t)*1000)
                    if route_data(r)['proxy_protocol']:
                        send_proxy_v2(s);item['proxy_protocol']='v2'
                    if r.get('sni'):
                        with ssl.create_default_context().wrap_socket(s,server_hostname=r['sni']) as tls:
                            item['tls'] = tls.version()
                item['ok']=True
            except Exception as e: item.update(ok=False,error=str(e))
            result.append(item)
        return result
    if action == 'install':
        config_path=pathlib.Path('/etc/haproxy/haproxy.cfg')
        had_config=config_path.exists()
        if not pathlib.Path('/usr/sbin/haproxy').exists():
            run(['apt-get','update']); run(['apt-get','install','-y','haproxy'])
            if not had_config and config_path.exists():
                config_path.write_text('# Managed by WOW Relay Control. Fresh package default.\n'+config_path.read_text())
        run(['systemctl','enable','haproxy'])
        return {'installed': True}
    if action != 'apply':raise ValueError('Unknown operation')
    return apply(p)

UDP_UNIT="""[Unit]
Description=WOW UDP relay
After=network-online.target
Wants=network-online.target
[Service]
Type=simple
User=wowudp
Group=wowudp
ExecStart=/usr/bin/python3 /usr/local/lib/wow-relay/udp_relay.py --config /etc/wow-relay/udp.json --stats /var/lib/wow-relay-udp/metrics.json
Restart=on-failure
RestartSec=2
AmbientCapabilities=CAP_NET_BIND_SERVICE
CapabilityBoundingSet=CAP_NET_BIND_SERVICE
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/var/lib/wow-relay-udp
UMask=0077
LimitNOFILE=8192
[Install]
WantedBy=multi-user.target
"""


def write_atomic(path,data,mode=0o644):
    path=pathlib.Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        temp=pathlib.Path(f.name);f.write(data);f.flush();os.fsync(f.fileno())
    try:os.chmod(temp,mode);os.replace(temp,path)
    finally:
        if temp.exists():temp.unlink()


def prepare_udp():
    script=pathlib.Path('/usr/local/lib/wow-relay/udp_relay.py')
    if not script.exists():raise ValueError('Установите новую версию агента администратором на релей')
    info=script.stat()
    if info.st_uid!=0 or info.st_mode&0o022:raise ValueError('UDP engine must be root-owned and not group/world writable')
    if subprocess.run(['id','-u','wowudp'],capture_output=True).returncode:
        run(['useradd','--system','--create-home','--home-dir','/var/lib/wow-relay-udp','--shell','/usr/sbin/nologin','wowudp'])
    run(['install','-d','-m','0700','-o','wowudp','-g','wowudp','/var/lib/wow-relay-udp'])
    unit=pathlib.Path('/etc/systemd/system/wow-udp-relay.service')
    changed=not unit.exists() or unit.read_bytes()!=UDP_UNIT.encode()
    write_atomic(unit,UDP_UNIT.encode());run(['systemctl','daemon-reload'])
    return changed


def apply(p):
    conf=p['config']
    if 'udp_source' in p:raise ValueError('Remote code updates are not allowed')
    if render(p.get('routes',[]))!=conf:raise ValueError('Configuration must match validated route data')
    routes=[{k:r.get(k,0) for k in ('id','listen_port','upstream','upstream_port','upload_mbps','download_mbps')} for r in [dict(route_data(x),id=x['id']) for x in p.get('routes',[])] if r.get('protocol')=='udp' and r.get('enabled')]
    with open('/run/lock/wow-haproxy.lock','w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        target=pathlib.Path('/etc/haproxy/haproxy.cfg');udp_path=pathlib.Path('/etc/wow-relay/udp.json')
        previous=target.read_bytes() if target.exists() else None
        old_udp=udp_path.read_bytes() if udp_path.exists() else None
        if previous and b'# Managed by WOW Relay Control' not in previous and not p.get('adopt'):
            raise ValueError('Existing configuration is unmanaged; enable adoption explicitly')
        backup=pathlib.Path('/var/backups/wow-haproxy');backup.mkdir(mode=0o700,exist_ok=True)
        code_changed=prepare_udp() if routes else False
        udp=json.dumps({'routes':routes}).encode()
        stamp=str(time.time_ns())
        path=None;udp_temp=None;tcp_changed=previous!=conf.encode();udp_changed=(bool(routes) or old_udp is not None) and old_udp!=udp
        udp_was_active=subprocess.run(['systemctl','is-active','--quiet','wow-udp-relay'],capture_output=True).returncode==0
        try:
            with tempfile.NamedTemporaryFile(mode='w',dir='/etc/haproxy',delete=False) as f:f.write(conf);path=f.name
            run(['/usr/sbin/haproxy','-c','-f',path])
            if routes:
                udp_path.parent.mkdir(parents=True,exist_ok=True)
                with tempfile.NamedTemporaryFile(dir=udp_path.parent,delete=False) as f:f.write(udp);udp_temp=f.name
                run(['/usr/bin/python3','/usr/local/lib/wow-relay/udp_relay.py','--config',udp_temp,'--check'])
            if previous:(backup/(stamp+'.cfg')).write_bytes(previous)
            if old_udp:(backup/(stamp+'.udp.json')).write_bytes(old_udp)
            try:
                if tcp_changed:write_atomic(target,conf.encode())
                active=subprocess.run(['systemctl','is-active','--quiet','haproxy'],capture_output=True).returncode==0
                if tcp_changed or not active:run(['systemctl','reload' if active else 'start','haproxy'])
                if udp_changed:write_atomic(udp_path,udp)
                if routes:
                    if udp_changed or code_changed or not udp_was_active:run(['systemctl','restart','wow-udp-relay'])
                    deadline=time.monotonic()+30
                    expected=hashlib.sha256(udp).hexdigest()
                    while True:
                        stats=pathlib.Path('/var/lib/wow-relay-udp/metrics.json')
                        try:ready=stats.exists() and json.loads(stats.read_text()).get('config_hash')==expected
                        except (OSError,ValueError):ready=False
                        if ready:break
                        if time.monotonic()>=deadline:raise ValueError('UDP service did not confirm new configuration')
                        time.sleep(.1)
                    run(['systemctl','is-active','--quiet','wow-udp-relay']);run(['systemctl','enable','wow-udp-relay'])
                elif old_udp is not None:run(['systemctl','stop','wow-udp-relay'])
            except Exception:
                if previous is not None:write_atomic(target,previous);run(['systemctl','reload-or-restart','haproxy'])
                if old_udp is not None:write_atomic(udp_path,old_udp)
                elif udp_path.exists():udp_path.unlink()
                if udp_was_active:run(['systemctl','restart','wow-udp-relay'])
                elif routes:subprocess.run(['systemctl','stop','wow-udp-relay'],capture_output=True)
                raise
            run(['systemctl','enable','haproxy'])
            return {'ok':True,'tcp_changed':tcp_changed,'udp_changed':bool(udp_changed),'message':'Конфигурации проверены и применены'}
        finally:
            for name in (path,udp_temp):
                if name and pathlib.Path(name).exists():os.unlink(name)

if __name__=='__main__':
    try:
        raw=sys.stdin.buffer.read(2*1024*1024+1)
        if len(raw)>2*1024*1024:raise ValueError('Agent request exceeds 2 MiB')
        payload=json.loads(raw)
        if not isinstance(payload,dict):raise ValueError('Agent request must be an object')
        print(json.dumps({'ok':True,'result':main(payload)}))
    except Exception as e:print(json.dumps({'ok':False,'error':str(e)}));sys.exit(1)
