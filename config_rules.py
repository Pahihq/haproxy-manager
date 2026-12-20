"""Pure, shared validation and deterministic configuration generation. No I/O."""
import re

def valid_host(s):
    s=str(s).strip()
    if len(s)>253 or not re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?',s):raise ValueError('Некорректный IP или домен')
    if '..' in s:raise ValueError('Некорректный домен')
    return s

def port(v):
    n=int(v)
    if not 1<=n<=65535:raise ValueError('Порт должен быть от 1 до 65535')
    return n

def label(v):
    s=str(v).strip()
    if not s or len(s)>100:raise ValueError('Название: от 1 до 100 символов')
    return s

def bandwidth(value):
    # Decimal Mbit/s; HAProxy's filters take bytes per one-second period.
    if isinstance(value,bool) or not re.fullmatch(r'[0-9]+',str(value)):
        raise ValueError('Лимит скорости: целое число от 0 до 100000 Мбит/с')
    n=int(value)
    if not 0<=n<=100000:raise ValueError('Лимит скорости: от 0 до 100000 Мбит/с; 0 — без ограничения')
    return n

def route_data(p):
    sni=str(p.get('sni','')).strip().lower()
    if sni:valid_host(sni)
    protocol=str(p.get('protocol','tcp')).lower()
    if protocol not in ('tcp','udp','websocket'):raise ValueError('Выберите TCP, UDP или WebSocket')
    if protocol=='udp':sni=''
    proxy=p.get('proxy_protocol',0)
    if not isinstance(proxy,(bool,int)) or proxy not in (0,1):raise ValueError('PROXY v2: ожидается переключатель')
    if proxy and protocol=='udp':raise ValueError('PROXY v2 поддерживается только для TCP и WebSocket')
    return dict(protocol=protocol,name=label(p['name']),listen_port=port(p['listen_port']),upstream=valid_host(p['upstream']),upstream_port=port(p['upstream_port']),sni=sni,enabled=int(bool(p.get('enabled',True))),upload_mbps=bandwidth(p.get('upload_mbps',0)),download_mbps=bandwidth(p.get('download_mbps',0)),proxy_protocol=int(proxy))

def render(routes):
    if len(routes)>256:raise ValueError('Не более 256 направлений на одном релейном сервере')
    normalized=[];ids=set()
    for route in routes:
        rid=str(route.get('id',''))
        if rid in ids:raise ValueError('Повторяющийся идентификатор направления')
        ids.add(rid);normalized.append(dict(route_data(route),id=rid))
    routes=normalized
    udp_ports=set()
    for route in routes:
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,64}',str(route['id'])):raise ValueError('Некорректный идентификатор направления')
        route_data(route)
        if route.get('protocol','tcp')=='udp' and route['enabled']:
            if route['listen_port'] in udp_ports:raise ValueError('Один UDP-порт может вести только на одну ноду')
            udp_ports.add(route['listen_port'])
            if len(udp_ports)>128:raise ValueError('Не более 128 UDP-направлений на сервере')
    routes=[r for r in routes if r.get('protocol','tcp')!='udp']
    text='''# Managed by WOW Relay Control. Edit routes in the panel.
global
    log /dev/log local0
    user haproxy
    group haproxy
    daemon
    maxconn 8192
    stats socket /run/haproxy/control.sock mode 600 level admin

defaults
    log global
    mode tcp
    option tcplog
    option dontlognull
    timeout connect 10s
    timeout client 1h
    timeout server 1h

resolvers system_dns
    parse-resolv-conf
    timeout resolve 1s
    timeout retry 1s
    hold valid 30s

'''
    groups={}
    for r in routes:
        if r['enabled']:groups.setdefault(r['listen_port'],[]).append(r)
    for listen,rows in sorted(groups.items()):
        if len(rows)>1 and any(not r['sni'] for r in rows):raise ValueError(f'Для нескольких направлений на порту {listen} нужен уникальный SNI у каждого')
        if len({r['sni'] for r in rows})!=len(rows):raise ValueError(f'Повторяющийся SNI на порту {listen}')
        text+=f'frontend port_{listen}\n    bind 0.0.0.0:{listen}\n'
        if len(rows)==1:text+=f"    default_backend route_{rows[0]['id']}\n\n"
        else:
            text+='    tcp-request inspect-delay 5s\n    tcp-request content accept if { req.ssl_hello_type 1 }\n'
            for r in rows:text+=f"    use_backend route_{r['id']} if {{ req.ssl_sni -i {r['sni']} }}\n"
            text+='\n'
        for r in rows:
            text+=f"backend route_{r['id']}\n"
            upload=bandwidth(r.get('upload_mbps',0));download=bandwidth(r.get('download_mbps',0))
            if upload or download:
                # A constant key puts EVERY client/connection of this route in ONE bucket.
                text+='    stick-table type integer size 1 expire 1h store bytes_in_rate(1s),bytes_out_rate(1s)\n'
                if upload:text+=f"    filter bwlim-in route_upload limit {upload*125000} key int(1) min-size 2896\n"
                if download:text+=f"    filter bwlim-out route_download limit {download*125000} key int(1) min-size 2896\n"
                if upload:text+='    tcp-request content set-bandwidth-limit route_upload\n'
                if download:text+='    tcp-response content set-bandwidth-limit route_download\n'
            proxy=" send-proxy-v2" if r["proxy_protocol"] else ""
            text+=f"    server origin {r['upstream']}:{r['upstream_port']} check inter 10s fall 3 rise 2 resolvers system_dns resolve-prefer ipv4 init-addr last,libc,none{proxy}\n\n"
    if not groups:text+='frontend disabled_control\n    bind 127.0.0.1:19443\n    tcp-request connection reject\n'
    return text
