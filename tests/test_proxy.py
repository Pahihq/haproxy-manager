import ipaddress
import struct
import unittest
from unittest.mock import MagicMock, patch
import agent
from config_rules import render, route_data


def route(**kw):
    return dict(id='ge2', name='Node B', listen_port=443, upstream='ge.example.com',
                upstream_port=8443, sni='ge.example.com', **kw)


class ProxyTests(unittest.TestCase):
    def test_proxy_header_before_tls_ipv4_and_ipv6(self):
        for source, dest, family in [('10.0.0.4', '192.0.2.30', 0x11), ('2001:db8::1', '2001:db8::2', 0x21)]:
            with self.subTest(source=source):
                sock=MagicMock();sock.getsockname.return_value=(source,12345);sock.getpeername.return_value=(dest,8443)
                context=MagicMock();context.wrap_socket.return_value.__enter__.return_value.version.return_value='TLSv1.3'
                def wrap(actual, **kw):
                    sock.sendall.assert_called_once()
                    header=sock.sendall.call_args.args[0]
                    address=ipaddress.ip_address(source).packed+ipaddress.ip_address(dest).packed+struct.pack('!HH',12345,8443)
                    self.assertEqual(header,b'\r\n\r\n\x00\r\nQUIT\n'+struct.pack('!BBH',0x21,family,len(address))+address)
                    self.assertEqual(kw['server_hostname'],'ge.example.com')
                    return MagicMock(__enter__=MagicMock(return_value=MagicMock(version=lambda:'TLSv1.3')))
                context.wrap_socket.side_effect=wrap
                with patch.object(agent.socket,'getaddrinfo',return_value=[(None,None,None,None,(dest,8443))]),patch.object(agent.socket,'create_connection') as connect,patch.object(agent.ssl,'create_default_context',return_value=context):
                    connect.return_value.__enter__.return_value=sock
                    result=agent.main({'action':'probe','routes':[route(proxy_protocol=True)]})[0]
                self.assertTrue(result['ok']);self.assertEqual(result['proxy_protocol'],'v2');self.assertEqual(result['tls'],'TLSv1.3')

    def test_plain_probe_does_not_send_header(self):
        sock=MagicMock()
        with patch.object(agent.socket,'getaddrinfo',return_value=[]),patch.object(agent.socket,'create_connection') as connect,patch.object(agent.ssl,'create_default_context'):
            connect.return_value.__enter__.return_value=sock
            self.assertTrue(agent.main({'action':'probe','routes':[route()]})[0]['ok'])
        sock.sendall.assert_not_called()

    def test_render_and_protocol_validation(self):
        self.assertIn('send-proxy-v2',render([route(proxy_protocol=True)]))
        self.assertNotIn('send-proxy',render([route()]))
        for invalid in ['true','false',2,None]:
            with self.assertRaises(ValueError):route_data(route(proxy_protocol=invalid))
        with self.assertRaises(ValueError):route_data(route(protocol='udp',proxy_protocol=True))

    def test_tls_failure_is_reported(self):
        with patch.object(agent.socket,'getaddrinfo',return_value=[]),patch.object(agent.socket,'create_connection') as connect,patch.object(agent.ssl,'create_default_context') as context:
            sock=connect.return_value.__enter__.return_value
            sock.getsockname.return_value=('10.0.0.4',12345);sock.getpeername.return_value=('192.0.2.30',8443)
            context.return_value.wrap_socket.side_effect=agent.ssl.SSLError('bad certificate')
            result=agent.main({'action':'probe','routes':[route(proxy_protocol=True)]})[0]
        self.assertFalse(result['ok']);self.assertIn('bad certificate',result['error'])
