import importlib.util, os, pathlib, tempfile, unittest, json, threading, urllib.request, urllib.error, http.cookiejar
TMP=tempfile.TemporaryDirectory();os.environ['CONTROL_DATA']=TMP.name;os.environ['CONTROL_INITIAL_PASSWORD']='test-password-long-enough'
spec=importlib.util.spec_from_file_location('control',pathlib.Path(__file__).parents[1]/'server.py');app=importlib.util.module_from_spec(spec);spec.loader.exec_module(app);app.initialize()

def route(id='abcdef',**kw):return dict(id=id,host_id='host',name='Germany',listen_port=443,upstream='node.example.com',upstream_port=443,sni='node.example.com',enabled=1,**kw)
class RenderTests(unittest.TestCase):
 def test_single_passthrough(self):
  config=app.render([route()]);self.assertIn('default_backend route_abcdef',config);self.assertNotIn('send-proxy',config);self.assertIn('stats socket /run/haproxy/control.sock',config)
 def test_sni_routes(self):
  second=route('second');second['sni']='pl.example.com';config=app.render([route(),second]);self.assertIn('req.ssl_sni -i pl.example.com',config);self.assertNotIn('default_backend',config)
 def test_duplicate_sni_rejected(self):
  with self.assertRaises(ValueError):app.render([route(),route('second')])
 def test_missing_sni_rejected(self):
  second=route('second');second['sni']=''
  with self.assertRaises(ValueError):app.render([route(),second])
 def test_disabled_has_no_listener(self):
  r=route();r['enabled']=0;self.assertNotIn('bind 0.0.0.0:443',app.render([r]))
 def test_shell_config_injection_rejected(self):
  for value in ['a;id','-oProxyCommand=x','a\nbackend p','a b','foo..com','x:443']:
   with self.assertRaises(ValueError):app.valid_host(value)
 def test_shared_bandwidth_uses_one_bucket_for_all_clients(self):
  r=route(upload_mbps=200,download_mbps=200);config=app.render([r])
  self.assertIn('stick-table type integer size 1',config)
  self.assertIn('filter bwlim-in route_upload limit 25000000 key int(1)',config)
  self.assertIn('filter bwlim-out route_download limit 25000000 key int(1)',config)
  self.assertNotIn('key src',config);self.assertNotIn('default-limit',config)
 def test_zero_bandwidth_keeps_unlimited_config(self):
  self.assertNotIn('bwlim',app.render([route(upload_mbps=0,download_mbps=0)]))
 def test_one_direction_only(self):
  config=app.render([route(upload_mbps=0,download_mbps=50)])
  self.assertIn('bwlim-out',config);self.assertNotIn('bwlim-in',config)
 def test_invalid_bandwidth(self):
  for value in [-1,'1.5','1m','2;id',True,100001]:
   with self.assertRaises(ValueError):app.bandwidth(value)
class APITests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler);cls.base='http://127.0.0.1:'+str(cls.server.server_port);threading.Thread(target=cls.server.serve_forever,daemon=True).start()
 @classmethod
 def tearDownClass(cls):cls.server.shutdown();cls.server.server_close()
 def setUp(self):
  self.client=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()));self.csrf=''
 def request(self,path,body=None,csrf=True):
  if path=='hosts/save' and body is not None:body.setdefault('install_agent',False)
  headers={'Content-Type':'application/json'}
  if csrf:headers['X-CSRF-Token']=self.csrf
  req=urllib.request.Request(self.base+'/api/'+path,data=None if body is None else json.dumps(body).encode(),headers=headers)
  try:
   with self.client.open(req) as r:return r.status,json.load(r)
  except urllib.error.HTTPError as r:
   with r:return r.code,json.load(r)
 def login(self):
  status,result=self.request('login',{'username':os.environ.get('CONTROL_USERNAME','admin'),'password':'test-password-long-enough'});self.assertEqual(status,200);self.csrf=result['csrf']
 def test_bearer_lifecycle(self):
  self.login();status,result=self.request('tokens/create',{'name':'Automation'});self.assertEqual(status,201)
  token=result['token'];tid=result['id']
  with app.db() as c:
   digest=c.execute('select digest from api_tokens where id=?',(tid,)).fetchone()[0]
  self.assertNotEqual(digest,token)
  def bearer(path,body=None,value=token):
   req=urllib.request.Request(self.base+'/api/'+path,data=None if body is None else json.dumps(body).encode(),headers={'Authorization':'Bearer '+value,'Content-Type':'application/json'})
   try:
    with urllib.request.urlopen(req) as r:return r.status,json.load(r)
   except urllib.error.HTTPError as r:return r.code,json.load(r)
  self.assertEqual(bearer('hosts')[0],200)
  self.assertEqual(bearer('hosts/save',dict(name='API host',address='192.0.2.100',install_agent=False))[0],200)
  self.assertEqual(bearer('password',{'password':'new-long-password'})[0],403)
  self.assertEqual(bearer('tokens/create',{'name':'Forbidden'})[0],403)
  self.assertEqual(bearer('tokens')[0],403)
  self.assertEqual(bearer('state',value='invalid')[0],401)
  self.assertEqual(self.request('tokens/revoke',{'id':tid})[0],200)
  self.assertEqual(bearer('hosts')[0],401)
 def test_auto_install_success_and_retry(self):
  self.login();original=app.prepare_host;calls=[]
  app.prepare_host=lambda hid,password='':calls.append((hid,password)) or {'installed':True}
  try:
   status,result=self.request('hosts/save',dict(name='Auto',address='192.0.2.101',install_agent=True,bootstrap_password='secret-once'))
   self.assertTrue(result['installed']);self.assertEqual(calls,[(result['id'],'secret-once')])
   with app.db() as c:
    self.assertNotIn('secret-once',str([tuple(x) for x in c.execute('select * from history')]))
   def fail(*args):raise ValueError('SSH failed')
   app.prepare_host=fail
   status,failed=self.request('hosts/save',dict(name='Retry',address='192.0.2.102',install_agent=True))
   self.assertEqual(status,200);self.assertFalse(failed['installed']);self.assertEqual(app.get_host(failed['id'])['name'],'Retry')
   app.prepare_host=lambda *args:{'installed':True}
   self.assertEqual(self.request('hosts/install',{'id':failed['id']})[0],200)
  finally:app.prepare_host=original
 def test_protected(self):self.assertEqual(self.request('state')[0],401)
 def test_wrong_password(self):self.assertEqual(self.request('login',{'password':'wrong'})[0],401)
 def test_csrf(self):
  self.login();self.assertEqual(self.request('hosts/save',{},csrf=False)[0],403)
 def test_crud_and_validation(self):
  self.login();status,h=self.request('hosts/save',dict(name='Test relay',address='192.0.2.1',ssh_user='root',ssh_port=22));self.assertEqual(status,200);hid=h['id']
  status,r=self.request('routes/save',dict(host_id=hid,name='Germany',listen_port=443,upstream='ge.example.com',upstream_port=443,sni='ge.example.com',enabled=True));self.assertEqual(status,200)
  self.assertEqual(self.request('hosts/delete',{'id':hid})[0],400)
  status,p=self.request('hosts/preview',{'id':hid});self.assertEqual(status,200);self.assertIn('ge.example.com:443',p['config'])
  self.assertEqual(self.request('routes/save',dict(host_id=hid,name='Collision',listen_port=443,upstream='pl.example.com',upstream_port=443,sni='ge.example.com'))[0],400)
  self.assertEqual(self.request('routes/delete',{'id':r['id']})[0],200)
 def test_detach_removes_unreachable_relay_and_routes_without_ssh(self):
  self.login()
  _, host = self.request('hosts/save', dict(name='Retired relay', address='192.0.2.11'))
  hid = host['id']
  payload = dict(host_id=hid, name='Pending route', listen_port=443,
                 upstream='ge.example.com', upstream_port=443)
  self.assertEqual(self.request('routes/save', payload)[0], 200)
  with app.db() as c:
   c.execute("UPDATE hosts SET status='online', last_seen=strftime('%s','now') WHERE id=?", (hid,))
  self.assertEqual(self.request('hosts/detach', {'id': hid})[0], 400)
  with app.db() as c:
   c.execute("UPDATE hosts SET status='offline' WHERE id=?", (hid,))
  self.assertEqual(self.request('hosts/delete', {'id': hid})[0], 400)
  self.assertEqual(self.request('hosts/detach', {'id': hid}, csrf=False)[0], 403)

  original = app.remote
  def fail(*args):
   self.fail('Detaching must not contact the relay')
  app.remote = fail
  try:
   self.assertEqual(self.request('hosts/detach', {'id': hid})[0], 200)
  finally:
   app.remote = original

  with app.db() as c:
   self.assertIsNone(c.execute('SELECT id FROM hosts WHERE id=?', (hid,)).fetchone())
   self.assertIsNone(c.execute('SELECT id FROM routes WHERE host_id=?', (hid,)).fetchone())
   event = c.execute("SELECT message FROM history WHERE host_id=? AND action='delete'", (hid,)).fetchone()
   self.assertIsNotNone(event)
 def test_atomic_apply_failure_does_not_commit(self):
  self.login();_,h=self.request('hosts/save',dict(name='Fail relay',address='192.0.2.2',ssh_user='root'))
  original=app.remote
  def fail(*a):raise ValueError('validation failed')
  app.remote=fail
  try:
   with self.assertRaises(ValueError):app.apply_host(h['id'])
   self.assertEqual(app.get_host(h['id'])['applied_revision'],-1)
  finally:app.remote=original
 def test_renaming_host_does_not_dirty_configuration(self):
  self.login();_,h=self.request('hosts/save',dict(name='Before',address='192.0.2.5',ssh_user='root'));hid=h['id']
  with app.db() as c:c.execute('update hosts set applied_revision=revision where id=?',(hid,))
  self.assertEqual(self.request('hosts/save',dict(id=hid,name='After',address='192.0.2.5',ssh_user='root'))[0],200)
  updated=app.get_host(hid);self.assertEqual(updated['revision'],updated['applied_revision'])
  self.assertEqual(self.request('hosts/save',dict(id=hid,name='After',address='192.0.2.6',ssh_user='root'))[0],200)
  updated=app.get_host(hid);self.assertNotEqual(updated['revision'],updated['applied_revision'])
 def test_head_has_no_response_body(self):
  req=urllib.request.Request(self.base+'/',method='HEAD')
  with self.client.open(req) as r:self.assertEqual(r.status,200);self.assertEqual(r.read(),b'')
 def test_apply_then_restore_previous_version(self):
  self.login();_,h=self.request('hosts/save',dict(name='Rollback relay',address='192.0.2.4',ssh_user='root'));hid=h['id']
  _,r=self.request('routes/save',dict(host_id=hid,name='Original',listen_port=443,upstream='ge.example.com',upstream_port=443));rid=r['id']
  original=app.remote;app.remote=lambda *a:{'ok':True}
  try:
   app.apply_host(hid)
   with app.db() as c:version=c.execute("select id from history where host_id=? and action='apply' order by id desc limit 1",(hid,)).fetchone()[0]
   self.request('routes/save',dict(id=rid,host_id=hid,name='Changed',listen_port=443,upstream='pl.example.com',upstream_port=443))
   app.apply_host(hid);app.apply_host(hid,version)
   self.assertEqual(app.get_routes(hid)[0]['upstream'],'ge.example.com')
   self.assertEqual(app.get_host(hid)['revision'],app.get_host(hid)['applied_revision'])
  finally:app.remote=original
 def test_limit_roundtrip_and_rollback(self):
  self.login();_,h=self.request('hosts/save',dict(name='Bandwidth relay',address='192.0.2.8',ssh_user='root'));hid=h['id']
  payload=dict(host_id=hid,name='Capped',listen_port=443,upstream='ge.example.com',upstream_port=443,upload_mbps=200,download_mbps=200)
  status,r=self.request('routes/save',payload);self.assertEqual(status,200);rid=r['id']
  saved=app.get_routes(hid)[0];self.assertEqual((saved['upload_mbps'],saved['download_mbps']),(200,200))
  original=app.remote;app.remote=lambda *a:{'ok':True}
  try:
   app.apply_host(hid)
   with app.db() as c:version=c.execute("select id from history where host_id=? and action='apply' order by id desc limit 1",(hid,)).fetchone()[0]
   payload.update(id=rid,download_mbps=10,upload_mbps=5);self.request('routes/save',payload);app.apply_host(hid);app.apply_host(hid,version)
   restored=app.get_routes(hid)[0];self.assertEqual((restored['upload_mbps'],restored['download_mbps']),(200,200))
  finally:app.remote=original
 def test_database_migration_is_repeatable(self):
  app.initialize();app.initialize()
  with app.db() as c:fields={row['name'] for row in c.execute('pragma table_info(routes)')}
  self.assertTrue({'upload_mbps','download_mbps','proxy_protocol'}<=fields)
 def test_proxy_roundtrip_apply_and_rollback(self):
  self.login();_,h=self.request('hosts/save',dict(name='Proxy relay',address='192.0.2.9',ssh_user='root'));hid=h['id']
  payload=dict(host_id=hid,name='Node B',listen_port=443,upstream='ge.example.com',upstream_port=8443,sni='ge.example.com',proxy_protocol=True)
  status,r=self.request('routes/save',payload);self.assertEqual(status,200);payload['id']=r['id']
  self.assertIn('send-proxy-v2',self.request('hosts/preview',{'id':hid})[1]['config'])
  original=app.remote;app.remote=lambda *a:{'ok':True}
  try:
   app.apply_host(hid)
   with app.db() as c:version=c.execute("select id from history where host_id=? and action='apply' order by id desc limit 1",(hid,)).fetchone()[0]
   payload['proxy_protocol']=False;self.assertEqual(self.request('routes/save',payload)[0],200);app.apply_host(hid)
   self.assertNotIn('send-proxy',app.render(app.get_routes(hid)))
   app.apply_host(hid,version);self.assertEqual(app.get_routes(hid)[0]['proxy_protocol'],1)
   self.assertIn('send-proxy-v2',app.render(app.get_routes(hid)))
  finally:app.remote=original
 def test_counter_resets_do_not_make_negative_traffic(self):
  self.login();_,h=self.request('hosts/save',dict(name='Metrics',address='192.0.2.3',ssh_user='root'));_,r=self.request('routes/save',dict(host_id=h['id'],name='Route',listen_port=443,upstream='ge.example.com',upstream_port=443))
  original=app.remote
  try:
   for bi,bo in [(100,200),(140,260),(10,20)]:
    app.remote=lambda *a:{'rows':[{'pxname':'route_'+r['id'],'svname':'BACKEND','bin':str(bi),'bout':str(bo),'scur':'1'},{'pxname':'route_'+r['id'],'svname':'origin','status':'UP'}]}
    app.collect_host(app.get_host(h['id']))
   with app.db() as c:row=c.execute('select sum(bytes_in),sum(bytes_out) from samples where route_id=?',(r['id'],)).fetchone()
   self.assertEqual(tuple(row),(150,280))
  finally:app.remote=original
if __name__=='__main__':unittest.main()
