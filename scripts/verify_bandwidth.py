#!/usr/bin/env python3
"""Run on a relay as root: verifies aggregate caps using isolated loopback HAProxy."""
import concurrent.futures, importlib.util, json, os, pathlib, socket, socketserver, subprocess, tempfile, threading, time

root=pathlib.Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('relay_control',root/'server.py');app=importlib.util.module_from_spec(spec);spec.loader.exec_module(app)
PAYLOAD=b'x'*(4*1024*1024)
class Origin(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.settimeout(45)
        mode=self.request.recv(1)
        if mode==b'D':self.request.sendall(PAYLOAD)
        elif mode==b'U':
            size=0
            while size<len(PAYLOAD):
                chunk=self.request.recv(min(131072,len(PAYLOAD)-size))
                if not chunk:break
                size+=len(chunk)
            self.request.sendall(str(size).encode()+b'\n')
class TCPServer(socketserver.ThreadingTCPServer):
    daemon_threads=True

with tempfile.TemporaryDirectory(prefix='wow-bandwidth-') as directory,TCPServer(('127.0.0.1',0),Origin) as origin:
    threading.Thread(target=origin.serve_forever,daemon=True).start()
    with socket.socket() as reserve:reserve.bind(('127.0.0.1',0));listen=reserve.getsockname()[1]
    route=dict(id='testbw',host_id='test',name='Test bandwidth',listen_port=listen,upstream='127.0.0.1',upstream_port=origin.server_address[1],sni='',enabled=1,upload_mbps=8,download_mbps=8)
    config=app.render([route]).replace(f'bind 0.0.0.0:{listen}',f'bind 127.0.0.1:{listen}').replace('/run/haproxy/control.sock',directory+'/stats.sock')
    path=pathlib.Path(directory)/'haproxy.cfg';path.write_text(config)
    subprocess.run(['/usr/sbin/haproxy','-c','-f',str(path)],check=True)
    log=pathlib.Path(directory)/'log'
    with log.open('w') as logfile:
        process=subprocess.Popen(['/usr/sbin/haproxy','-db','-f',str(path)],stdout=logfile,stderr=logfile)
        try:
            for _ in range(100):
                try:
                    with socket.create_connection(('127.0.0.1',listen),timeout=.2):break
                except OSError:
                    if process.poll() is not None:raise RuntimeError(log.read_text())
                    time.sleep(.05)
            def client(index,mode):
                # Distinct source IPs prove that the limit is not merely per-client.
                with socket.create_connection(('127.0.0.1',listen),timeout=45,source_address=('127.0.0.'+str(index+2),0)) as sock:
                    sock.settimeout(45);sock.sendall(mode)
                    if mode==b'U':sock.sendall(PAYLOAD);sock.shutdown(socket.SHUT_WR)
                    response=bytearray()
                    while True:
                        chunk=sock.recv(131072)
                        if not chunk:break
                        response.extend(chunk)
                    if mode==b'D':assert bytes(response)==PAYLOAD,('Download truncated',len(response))
                    else:assert int(response)==len(PAYLOAD),('Upload truncated',response)
            for mode in [b'D',b'U']:
                started=time.monotonic()
                with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:list(pool.map(lambda i:client(i,mode),range(4)))
                seconds=time.monotonic()-started;mbps=len(PAYLOAD)*4*8/seconds/1_000_000
                print(json.dumps(dict(direction='download' if mode==b'D' else 'upload',parallel_streams=4,distinct_source_ips=4,bytes=len(PAYLOAD)*4,seconds=round(seconds,2),aggregate_mbps=round(mbps,2),configured_mbps=8)),flush=True)
                assert 4<=mbps<=10.4,('Aggregate cap failed',mbps)
            print('PASS: all bytes delivered; aggregate cap applies across four clients in both directions.',flush=True)
        finally:
            process.terminate()
            try:process.wait(timeout=5)
            except subprocess.TimeoutExpired:process.kill();process.wait()
            origin.shutdown()
