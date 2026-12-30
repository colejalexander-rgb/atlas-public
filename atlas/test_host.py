"""Only an exact, single, well-formed Host header is served."""
import http.client, os, socket, subprocess, sys, tempfile, time, unittest
from isolation import isolate

HOST='atlas.example.ts.net'

class Host(unittest.TestCase):
    """Runs a real server, because the framework hides malformed headers from its test client."""
    def setUp(self):
        isolate(self)
        d=tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        with socket.socket() as s:
            s.bind(('127.0.0.1',0)); self.port=s.getsockname()[1]
        env={**os.environ,'ATLAS_DB':d.name+'/x.db','ATLAS_TS_HOST':HOST}
        p=subprocess.Popen([sys.executable,'-m','uvicorn','app:app','--port',str(self.port),'--log-level','critical'],env=env)
        self.addCleanup(p.wait); self.addCleanup(p.terminate)
        for _ in range(100):
            try: socket.create_connection(('127.0.0.1',self.port)).close(); return
            except OSError: time.sleep(.05)
        self.fail('Server did not start')
    def ask(self,*hosts,proto=None):
        with socket.create_connection(('127.0.0.1',self.port)) as s:
            lines=['GET /v1/health HTTP/1.1',*('Host: '+h for h in hosts),'Connection: close']
            if proto: lines.append('X-Forwarded-Proto: '+proto)
            s.sendall('\r\n'.join(lines+['','']).encode())
            r=http.client.HTTPResponse(s); r.begin(); return r.status
    def test_hosts(self):
        for host in ('localhost','127.0.0.1',f'127.0.0.1:{self.port}','LOCALHOST'):
            with self.subTest(host=host): self.assertEqual(self.ask(host),200)
        for host in (HOST,HOST.upper(),HOST+':443'):
            with self.subTest(host=host): self.assertEqual(self.ask(host,proto='https'),200)
        for host in ('','a b@c','<user@evil.com>','x@'+HOST,'localhost@evil.com','localhost:','localhost:abc','testserver','other.example.ts.net',HOST+'.evil.com'):
            for proto in (None,'https'):
                with self.subTest(host=host,proto=proto): self.assertEqual(self.ask(host,proto=proto),400)
        self.assertEqual(self.ask(HOST),400)
        self.assertEqual(self.ask(HOST,'localhost',proto='https'),400)
        self.assertEqual(self.ask(proto='https'),400)
        # A forwarded request cannot claim to be local.
        self.assertEqual(self.ask('localhost',proto='https'),400)
