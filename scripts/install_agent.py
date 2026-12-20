#!/usr/bin/env python3
"""Administrator bootstrap, also used by authenticated one-time SSH provisioning."""
import argparse,base64,ipaddress,os,pathlib,pwd,re,secrets,shutil,stat,subprocess,tempfile,time
ROOT=pathlib.Path(__file__).resolve().parents[1]

def validate_key(value):
 parts=value.strip().split()
 if len(parts)<2 or parts[0]!='ssh-ed25519':raise ValueError('Expected an ed25519 public key')
 data=base64.b64decode(parts[1],validate=True)
 if len(data)!=51 or data[:15]!=b'\x00\x00\x00\x0bssh-ed25519' or data[15:19]!=b'\x00\x00\x00\x20':raise ValueError('Invalid ed25519 public key')
 return parts[0]+' '+parts[1]

def write_authorized_key(home,uid,gid,line,key):
 ssh=pathlib.Path(home)/'.ssh'
 if ssh.is_symlink():raise ValueError('Refusing symlinked .ssh directory')
 ssh.mkdir(mode=0o700,exist_ok=True)
 directory=os.open(ssh,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
 try:
  info=os.fstat(directory)
  if info.st_uid not in (0,uid):raise ValueError('Unexpected .ssh directory owner')
  os.fchmod(directory,0o700);os.fchown(directory,uid,gid)
  old=''
  try:
   fd=os.open('authorized_keys',os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=directory)
  except FileNotFoundError:fd=None
  if fd is not None:
   with os.fdopen(fd,'r') as f:
    info=os.fstat(f.fileno())
    if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1:raise ValueError('authorized_keys must be a regular non-hardlinked file')
    old=f.read(1024*1024+1)
    if len(old)>1024*1024:raise ValueError('authorized_keys is unexpectedly large')
  def create(name,text):
   fd=os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=directory)
   with os.fdopen(fd,'w') as f:
    f.write(text);f.flush();os.fsync(f.fileno());os.fchown(f.fileno(),uid,gid)
  if old:create('authorized_keys.before-wow-relay-'+str(time.time_ns()),old)
  kept=[row for row in old.splitlines() if key not in row.split()]
  temp='.authorized_keys.new-'+secrets.token_hex(8)
  try:create(temp,'\n'.join(kept+[line])+'\n');os.replace(temp,'authorized_keys',src_dir_fd=directory,dst_dir_fd=directory);os.fsync(directory)
  finally:
   try:os.unlink(temp,dir_fd=directory)
   except FileNotFoundError:pass
 finally:os.close(directory)


def main():
 parser=argparse.ArgumentParser();parser.add_argument('--ssh-user',default='root');parser.add_argument('--source-ip',required=True);parser.add_argument('--public-key-file',required=True);parser.add_argument('--dry-run',action='store_true');args=parser.parse_args()
 if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_-]{0,31}',args.ssh_user):raise ValueError('Invalid SSH user')
 network=ipaddress.ip_network(args.source_ip,strict=False)
 if network.prefixlen==0:raise ValueError('Use the panel source IP or a specific trusted subnet')
 source=str(network);public=validate_key(pathlib.Path(args.public_key_file).read_text())
 command='/usr/bin/python3 /usr/local/lib/wow-relay/agent.py'
 if args.ssh_user!='root':command='/usr/bin/sudo -n '+command
 line=f'from="{source}",restrict,command="{command}" {public} wow-relay-control-v2'
 if args.dry_run:print('Install root-owned agent.py, config_rules.py, udp_relay.py, resource_metrics.py; authorize forced command for '+args.ssh_user+' from '+source);return
 if os.geteuid()!=0:raise ValueError('Run this one-time installer as root')
 account=pwd.getpwnam(args.ssh_user);dest=pathlib.Path('/usr/local/lib/wow-relay');
 if dest.is_symlink():raise ValueError('Refusing symlinked installation directory')
 dest.mkdir(parents=True,exist_ok=True);dest.chmod(0o755);os.chown(dest,0,0)
 for name in ['agent.py','config_rules.py','udp_relay.py','resource_metrics.py']:
  path=dest/name
  with tempfile.NamedTemporaryFile(dir=dest,delete=False) as f:
   f.write((ROOT/name).read_bytes());f.flush();os.fsync(f.fileno());temp=pathlib.Path(f.name)
  try:temp.chmod(0o644);os.chown(temp,0,0);os.replace(temp,path)
  finally:
   if temp.exists():temp.unlink()
 if args.ssh_user!='root':
  path=pathlib.Path('/etc/sudoers.d/wow-relay-agent');text=args.ssh_user+' ALL=(root) NOPASSWD: /usr/bin/python3 /usr/local/lib/wow-relay/agent.py\n'
  temp=pathlib.Path('/etc/sudoers.d/.wow-relay-agent-new');temp.write_text(text);temp.chmod(0o440)
  try:subprocess.run(['visudo','-cf',str(temp)],check=True);os.replace(temp,path)
  finally:
   if temp.exists():temp.unlink()
 write_authorized_key(account.pw_dir,account.pw_uid,account.pw_gid,line,public.split()[1])
 print('Agent installed. The panel key is restricted to the validated agent; other SSH keys were preserved.')

if __name__=='__main__':main()
