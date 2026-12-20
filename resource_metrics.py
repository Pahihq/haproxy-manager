"""Read-only Linux host telemetry. No network calls, shell commands or dependencies."""
import os,pathlib,platform,time


def parse_cpu(text):
    line=next((line for line in text.splitlines() if line.startswith('cpu ')),None)
    if not line:return None
    try:values=[int(v) for v in line.split()[1:]]
    except ValueError:return None
    if len(values)<4:return None
    # guest/guest_nice are already included in user/nice.
    total=sum(values[:8]);idle=values[3] if len(values)>3 else 0;iowait=values[4] if len(values)>4 else 0
    return {'total':total,'idle':idle,'iowait':iowait}


def cpu_delta(before,after):
    if not before or not after:return {'percent':None,'iowait_percent':None}
    total=after['total']-before['total']
    if total<=0:return {'percent':None,'iowait_percent':None}
    idle=max(0,after['idle']-before['idle']);wait=max(0,after['iowait']-before['iowait'])
    return {'percent':round(max(0,min(100,(total-idle-wait)*100/total)),1),'iowait_percent':round(min(100,wait*100/total),1)}


def parse_memory(text):
    fields={}
    for line in text.splitlines():
        key,_,value=line.partition(':');parts=value.split()
        if parts:
            try:fields[key]=int(parts[0])*1024
            except ValueError:pass
    total=fields.get('MemTotal',0)
    if not total:return None
    available=fields.get('MemAvailable',fields.get('MemFree',0)+fields.get('Buffers',0)+fields.get('Cached',0)+fields.get('SReclaimable',0)-fields.get('Shmem',0))
    available=max(0,min(total,available));used=total-available
    swap_total=fields.get('SwapTotal',0);swap_free=max(0,min(swap_total,fields.get('SwapFree',0)));swap_used=swap_total-swap_free
    return {'total_bytes':total,'available_bytes':available,'used_bytes':used,'percent':round(used*100/total,1),
            'swap_total_bytes':swap_total,'swap_used_bytes':swap_used,'swap_percent':round(swap_used*100/swap_total,1) if swap_total else None}


def parse_network(text,route_text=''):
    counters={}
    for line in text.splitlines():
        if ':' not in line:continue
        name,values=line.split(':',1);name=name.strip();parts=values.split()
        if len(parts)<16:continue
        try:counters[name]={'name':name,'rx_bytes':int(parts[0]),'tx_bytes':int(parts[8]),'rx_errors':int(parts[2]),'tx_errors':int(parts[10]),'rx_drops':int(parts[3]),'tx_drops':int(parts[11])}
        except ValueError:continue
    defaults=[]
    for line in route_text.splitlines()[1:]:
        parts=line.split()
        try:
            if len(parts)>7 and parts[1]=='00000000' and int(parts[3],16)&1 and parts[0] in counters:defaults.append((int(parts[6]),parts[0]))
        except ValueError:continue
    names=[min(defaults)[1]] if defaults else [name for name in counters if name!='lo' and not name.startswith(('veth','docker','br-','virbr','tun','tap','wg'))]
    selected=[counters[name] for name in names]
    return {'interfaces':selected,'rx_bytes':sum(v['rx_bytes'] for v in selected),'tx_bytes':sum(v['tx_bytes'] for v in selected),'available':bool(selected)}


def disk_usage(path,statvfs=os.statvfs):
    values=statvfs(path);total=values.f_blocks*values.f_frsize;free=values.f_bfree*values.f_frsize;available=values.f_bavail*values.f_frsize
    used=max(0,total-free);inode_total=values.f_files;inode_used=max(0,inode_total-values.f_ffree)
    return {'mount':path,'total_bytes':total,'used_bytes':used,'available_bytes':available,'percent':round(used*100/total,1) if total else None,
            'inodes_total':inode_total,'inodes_used':inode_used,'inodes_percent':round(inode_used*100/inode_total,1) if inode_total else None}


def collect(sample_seconds=.12,proc_root='/proc'):
    root=pathlib.Path(proc_root);errors=[]
    def read(name):
        try:return (root/name).read_text()
        except OSError:errors.append(name+' недоступен');return ''
    before=parse_cpu(read('stat'))
    if sample_seconds:time.sleep(sample_seconds)
    after=parse_cpu(read('stat'));cpu=cpu_delta(before,after);cpu['cores']=os.cpu_count() or 1
    memory=parse_memory(read('meminfo'));network=parse_network(read('net/dev'),read('net/route'))
    try:uptime=float(read('uptime').split()[0])
    except (ValueError,IndexError):uptime=None
    try:load=[float(x) for x in read('loadavg').split()[:3]]
    except ValueError:load=[]
    disks=[];mounts=['/']
    mountinfo=read('self/mountinfo')
    for row in mountinfo.splitlines():
        left,sep,right=row.partition(' - ');fields=left.split();kind=right.split()[0] if sep and right else ''
        if len(fields)>4 and kind in ('ext2','ext3','ext4','xfs','btrfs','zfs','f2fs'):
            path=fields[4].replace('\\040',' ').replace('\\011','\t').replace('\\134','\\')
            if path not in mounts:mounts.append(path)
    devices=set()
    for mount in mounts[:16]:
        try:
            if not os.path.isdir(mount):continue
            device=os.stat(mount).st_dev
            if device in devices:continue
            devices.add(device);disks.append(disk_usage(mount))
        except OSError:errors.append('Раздел '+mount+' недоступен')
    boot_id=read('sys/kernel/random/boot_id').strip()
    try:processes=sum(p.name.isdigit() for p in root.iterdir())
    except OSError:processes=None
    os_name='Linux'
    try:
        for line in pathlib.Path('/etc/os-release').read_text().splitlines():
            if line.startswith('PRETTY_NAME='):os_name=line.split('=',1)[1].strip('"')
    except OSError:pass
    return {'ts':int(time.time()),'boot_id':boot_id,'hostname':platform.node(),'os':os_name,'kernel':platform.release(),'cpu':cpu,'memory':memory,
            'network':network,'disks':disks,'load_average':load,'uptime_seconds':uptime,'processes':processes,'errors':errors}
