#!/usr/bin/env python3
"""Bounded asyncio UDP relay. Fixed destinations, per-route shared shaping, local stats.

No SSH or HTTP server. Run on each relay using the packaged systemd unit.
"""
import argparse, asyncio, contextlib, hashlib, json, os, pathlib, re, signal, socket, sys, time

MAX_FLOWS=2048
MAX_QUEUE_BYTES=4*1024*1024
IDLE_SECONDS=120
ACTIVE_FLOWS=0
QUEUED_BYTES=0
MAX_GLOBAL_QUEUE=32*1024*1024
MAX_GLOBAL_FLOWS=4096
NATIVE_EMPTY=sys.version_info>=(3,13)


def validate(routes):
    ports=set();ids=set()
    for r in routes:
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,64}',str(r.get('id',''))):raise ValueError('Invalid route id')
        if r['id'] in ids:raise ValueError('Duplicate route id')
        ids.add(r['id'])
        for name in ['listen_port','upstream_port']:
            if isinstance(r.get(name),bool) or not isinstance(r.get(name),int) or not 1<=r[name]<=65535:raise ValueError('Invalid UDP port')
        if r['listen_port'] in ports:raise ValueError('Duplicate UDP listener')
        ports.add(r['listen_port'])
        host=r.get('upstream','')
        if len(host)>253 or not re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?',host) or '..' in host:raise ValueError('Invalid upstream')
        for name in ['upload_mbps','download_mbps']:
            v=r.get(name,0)
            if isinstance(v,bool) or not isinstance(v,int) or not 0<=v<=100000:raise ValueError('Invalid bandwidth limit')
    if len(routes)>128:raise ValueError('Maximum 128 UDP routes')
    return routes


def send_datagram(transport,data,address=None):
    try:
        if data or NATIVE_EMPTY:transport.sendto(data,address)
        else:
            # Python <3.13 transports ignore zero-length datagrams. Use a short-lived
            # duplicate of the public socket handle; do not depend on private attributes.
            with transport.get_extra_info('socket').dup() as sock:
                if address is None:sock.send(data)
                else:sock.sendto(data,address)
        return True
    except OSError:return False


class Shaper:
    """One queue/token bucket per direction, shared by every flow in its route."""
    def __init__(self,mbps,on_drop):
        self.rate=mbps*125000
        self.capacity=max(65536,min(self.rate*.025,262144))
        self.tokens=self.capacity;self.last=time.monotonic()
        self.queue=asyncio.Queue(maxsize=1024);self.queued_bytes=0
        self.on_drop=on_drop;self.task=asyncio.create_task(self.pump())
    def send(self,data,callback):
        global QUEUED_BYTES
        if not self.rate:callback(data);return
        if self.queued_bytes+len(data)>MAX_QUEUE_BYTES or QUEUED_BYTES+len(data)>MAX_GLOBAL_QUEUE or self.queue.full():self.on_drop();return
        self.queue.put_nowait((data,callback));self.queued_bytes+=len(data);QUEUED_BYTES+=len(data)
    async def pump(self):
        global QUEUED_BYTES
        while True:
            data,callback=await self.queue.get();self.queued_bytes-=len(data);QUEUED_BYTES-=len(data)
            while True:
                now=time.monotonic();self.tokens=min(self.capacity,self.tokens+(now-self.last)*self.rate);self.last=now
                if self.tokens>=len(data):self.tokens-=len(data);break
                await asyncio.sleep((len(data)-self.tokens)/self.rate)
            callback(data)
    def close(self):
        global QUEUED_BYTES
        self.task.cancel();QUEUED_BYTES=max(0,QUEUED_BYTES-self.queued_bytes);self.queued_bytes=0


class Flow(asyncio.DatagramProtocol):
    def __init__(self,route,client):
        self.route=route;self.client=client;self.transport=None;self.last=time.monotonic();self.pending=[];self.pending_bytes=0;self.closed=False
    def connection_made(self,transport):
        if self.closed:transport.close();return
        self.transport=transport
        for data in self.pending:self.route.upload.send(data,self.forward)
        self.pending=[];self.pending_bytes=0
    def datagram_received(self,data,addr):
        if self.closed:return
        self.last=time.monotonic();self.route.download.send(data,self.reply)
    def forward(self,data):
        if self.closed or not self.transport:return
        if send_datagram(self.transport,data):self.route.metrics['bytes_in']+=len(data);self.route.metrics['packets_in']+=1
        else:self.route.drop()
    def reply(self,data):
        if self.closed or not self.route.transport:return
        if send_datagram(self.route.transport,data,self.client):self.route.metrics['bytes_out']+=len(data);self.route.metrics['packets_out']+=1
        else:self.route.drop()
    def send(self,data):
        self.last=time.monotonic()
        if self.transport:self.route.upload.send(data,self.forward)
        elif len(self.pending)<8 and self.pending_bytes+len(data)<=131072:self.pending.append(data);self.pending_bytes+=len(data)
        else:self.route.drop()
    def error_received(self,exc):self.route.metrics['errors']+=1
    def close(self):
        global ACTIVE_FLOWS
        if self.closed:return
        ACTIVE_FLOWS=max(0,ACTIVE_FLOWS-1)
        self.closed=True
        if self.transport:self.transport.close()
        self.pending=[]


class Route(asyncio.DatagramProtocol):
    def __init__(self,config):
        self.config=config;self.transport=None;self.address=None;self.flows={};self.tasks=set()
        self.metrics=dict(bytes_in=0,bytes_out=0,packets_in=0,packets_out=0,drops=0,errors=0,sessions=0,health='STARTING')
        self.upload=Shaper(config.get('upload_mbps',0),self.drop);self.download=Shaper(config.get('download_mbps',0),self.drop)
    def drop(self):self.metrics['drops']+=1
    def connection_made(self,transport):self.transport=transport
    async def resolve(self):
        try:
            addresses=await asyncio.wait_for(asyncio.get_running_loop().getaddrinfo(self.config['upstream'],self.config['upstream_port'],family=socket.AF_INET,type=socket.SOCK_DGRAM),5)
            self.address=addresses[0][4];self.metrics['health']='READY'
        except (OSError,asyncio.TimeoutError):self.metrics['errors']+=1;self.metrics['health']='DNS_ERROR'
    def datagram_received(self,data,client):
        global ACTIVE_FLOWS
        if not self.address:self.drop();return
        flow=self.flows.get(client)
        if not flow:
            if len(self.flows)>=MAX_FLOWS or ACTIVE_FLOWS>=MAX_GLOBAL_FLOWS:self.drop();return
            flow=Flow(self,client);self.flows[client]=flow;ACTIVE_FLOWS+=1
            task=asyncio.create_task(self.connect(flow));self.tasks.add(task);task.add_done_callback(self.tasks.discard)
        flow.send(data)
    async def connect(self,flow):
        try:await asyncio.get_running_loop().create_datagram_endpoint(lambda:flow,remote_addr=self.address,family=socket.AF_INET)
        except OSError:
            self.metrics['errors']+=1;flow.close();self.flows.pop(flow.client,None)
    def sweep(self):
        now=time.monotonic()
        for client,flow in list(self.flows.items()):
            if now-flow.last>IDLE_SECONDS:flow.close();del self.flows[client]
        self.metrics['sessions']=len(self.flows)
    def close(self):
        if self.transport:self.transport.close()
        for flow in self.flows.values():flow.close()
        for task in self.tasks:task.cancel()
        self.upload.close();self.download.close()


async def serve(config_path,stats_path):
    raw=pathlib.Path(config_path).read_bytes();digest=hashlib.sha256(raw).hexdigest();config=json.loads(raw);routes=validate(config['routes'])
    active=[]
    try:
        for item in routes:
            route=Route(item);active.append(route)
        await asyncio.gather(*(route.resolve() for route in active))
        for route in active:
            item=route.config
            await asyncio.get_running_loop().create_datagram_endpoint(lambda r=route:r,local_addr=(config.get('bind_address','0.0.0.0'),item['listen_port']),family=socket.AF_INET)
        stop=asyncio.Event();loop=asyncio.get_running_loop()
        for sig in (signal.SIGTERM,signal.SIGINT):loop.add_signal_handler(sig,stop.set)
        last_dns=time.monotonic()
        while not stop.is_set():
            for route in active:route.sweep()
            output={'ts':int(time.time()),'config_hash':digest,'routes':{r.config['id']:dict(r.metrics) for r in active}}
            path=pathlib.Path(stats_path);path.parent.mkdir(parents=True,exist_ok=True)
            temp=path.with_suffix('.tmp');temp.write_text(json.dumps(output));os.chmod(temp,0o600);os.replace(temp,path)
            if time.monotonic()-last_dns>=60:
                await asyncio.gather(*(r.resolve() for r in active));last_dns=time.monotonic()
            with contextlib.suppress(asyncio.TimeoutError):await asyncio.wait_for(stop.wait(),5)
    finally:
        for route in active:route.close()

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--config',required=True);parser.add_argument('--stats',default='/var/lib/wow-relay-udp/metrics.json');parser.add_argument('--check',action='store_true');args=parser.parse_args()
    if args.check:validate(json.loads(pathlib.Path(args.config).read_text())['routes']);print('UDP configuration is valid')
    else:asyncio.run(serve(args.config,args.stats))
