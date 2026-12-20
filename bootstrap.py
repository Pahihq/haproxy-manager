"""One-time SSH bootstrap; normal management retains the restricted agent key."""
import base64, json, os, pathlib, subprocess, tempfile

FILES=('agent.py','config_rules.py','udp_relay.py','resource_metrics.py','scripts/install_agent.py')

def install(root, data, key, host, password=''):
    if not isinstance(password,str) or len(password)>1024:raise ValueError('Некорректный SSH-пароль')
    public=pathlib.Path(key+'.pub').read_text().strip()
    bundle={name:base64.b64encode((root/name).read_bytes()).decode() for name in FILES}
    # Source IP comes from sshd, not from an HTTP client. Root installer restricts
    # the panel key to that IP and a fixed command, preserving other keys.
    program='''import os,json,base64,pathlib,tempfile,subprocess,sys
p=json.loads(base64.b64decode(PAYLOAD))
source=os.environ.get('SSH_CONNECTION','').split()
if not source:raise RuntimeError('SSH source address is unavailable')
with tempfile.TemporaryDirectory(prefix='wow-relay-bootstrap-') as tmp:
 root=pathlib.Path(tmp)
 for name,content in p['files'].items():
  path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(base64.b64decode(content))
 public=root/'panel.pub';public.write_text(p['public'])
 subprocess.run([sys.executable,str(root/'scripts/install_agent.py'),'--ssh-user',p['user'],'--source-ip',source[0],'--public-key-file',str(public)],check=True)
'''.replace('PAYLOAD',repr(base64.b64encode(json.dumps({'files':bundle,'public':public,'user':host['ssh_user']}).encode()).decode()))
    with tempfile.TemporaryDirectory(prefix='.bootstrap-',dir=data) as tmp:
        env=os.environ.copy();cmd=['ssh','-F','/dev/null','-o','ConnectTimeout=8','-o','ServerAliveInterval=10','-o','ServerAliveCountMax=2','-o','StrictHostKeyChecking=accept-new','-o',f'UserKnownHostsFile={data}/known_hosts','-o','IdentityAgent=none','-o','IdentitiesOnly=yes','-o','NumberOfPasswordPrompts=1','-p',str(host['ssh_port'])]
        if password:
            askpass=pathlib.Path(tmp)/'askpass';askpass.write_text('#!/bin/sh\nprintf "%s\\n" "$WOW_BOOTSTRAP_PASSWORD"\n');askpass.chmod(0o700)
            env.update(SSH_ASKPASS=str(askpass),SSH_ASKPASS_REQUIRE='force',DISPLAY='wow-bootstrap',WOW_BOOTSTRAP_PASSWORD=password)
            cmd+=['-o','PubkeyAuthentication=no','-o','PreferredAuthentications=password,keyboard-interactive']
        else:
            bootstrap_key=os.environ.get('CONTROL_BOOTSTRAP_SSH_KEY',key)
            if pathlib.Path(bootstrap_key).stat().st_mode&0o077:raise ValueError('SSH-ключ должен иметь права 0600')
            cmd+=['-i',bootstrap_key,'-o','BatchMode=yes']
        command='/usr/bin/python3 -'
        if host['ssh_user']!='root':command='sudo -n /usr/bin/env SSH_CONNECTION="$SSH_CONNECTION" /usr/bin/python3 -'
        result=subprocess.run(cmd+[host['ssh_user']+'@'+host['address'],command],input=program,text=True,capture_output=True,env=env,timeout=90)
        if result.returncode:
            # Never return remote output: it may echo supplied credentials.
            raise ValueError('Не удалось установить агент по SSH. Проверьте пароль или bootstrap-ключ, наличие Python 3 и sudo без пароля для пользователя, отличного от root.')
    return {'agent_installed':True}
