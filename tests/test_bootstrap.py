import os,pathlib,tempfile,unittest,subprocess
from unittest.mock import patch
import bootstrap

class BootstrapTests(unittest.TestCase):
 def test_password_bundle_and_remote_installer(self):
  root=pathlib.Path(__file__).resolve().parents[1]
  host={'ssh_user':'root','ssh_port':22,'address':'192.0.2.1'}
  with tempfile.TemporaryDirectory() as tmp:
   key=pathlib.Path(tmp)/'key';key.with_suffix('.pub').write_text('ssh-ed25519 test-public')
   calls=[]
   def ssh(cmd,**kwargs):
    self.assertNotIn('sensitive-password',str(cmd));self.assertEqual(kwargs['env']['WOW_BOOTSTRAP_PASSWORD'],'sensitive-password')
    ask=pathlib.Path(kwargs['env']['SSH_ASKPASS']);self.assertEqual(ask.stat().st_mode&0o777,0o700)
    def installer(args,**kw):
     calls.append(args)
     directory=pathlib.Path(args[1]).parents[1]
     for name in bootstrap.FILES:self.assertEqual((directory/name).read_bytes(),(root/name).read_bytes())
     self.assertIn('203.0.113.7',args);self.assertIn('root',args)
     return subprocess.CompletedProcess(args,0)
    with patch.dict(os.environ,{'SSH_CONNECTION':'203.0.113.7 1234 192.0.2.1 22'}),patch('subprocess.run',side_effect=installer):
     exec(compile(kwargs['input'],'<remote-bootstrap>','exec'),{})
    return subprocess.CompletedProcess(cmd,0,'','')
   with patch('bootstrap.subprocess.run',side_effect=ssh):
    self.assertTrue(bootstrap.install(root,pathlib.Path(tmp),str(key),host,'sensitive-password')['agent_installed'])
   self.assertEqual(len(calls),1);self.assertFalse(list(pathlib.Path(tmp).glob('.bootstrap-*')))
 def test_remote_errors_do_not_echo_password(self):
  root=pathlib.Path(__file__).resolve().parents[1]
  with tempfile.TemporaryDirectory() as tmp:
   key=pathlib.Path(tmp)/'key';pathlib.Path(str(key)+'.pub').write_text('public')
   with patch('bootstrap.subprocess.run',return_value=subprocess.CompletedProcess([],1,'secret','secret')):
    with self.assertRaises(ValueError) as caught:bootstrap.install(root,pathlib.Path(tmp),str(key),{'ssh_user':'root','ssh_port':22,'address':'192.0.2.1'},'secret')
   self.assertNotIn('secret',str(caught.exception))
