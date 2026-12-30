"""The DNS reporter against a pretend resolver and Pi-hole on this machine. No real service is contacted."""
import json, socket, tempfile, threading, unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock
import dns_reporter

class Pihole(BaseHTTPRequestHandler):
    summary = dict(queries=dict(total=200,blocked=30,percent_blocked=15.0),clients=dict(active=7,total=9),gravity=dict(domains_being_blocked=90000))
    def log_message(self,*a): pass
    def reply(self,code,body=None):
        data = b"" if body is None else json.dumps(body).encode()
        self.send_response(code); self.send_header("Content-Length",str(len(data))); self.end_headers(); self.wfile.write(data)
    def do_POST(self):
        sent = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if sent!={"password":"sample"}: return self.reply(401,{"error":{"key":"unauthorized"}})
        self.server.open += 1
        self.reply(200,{"session":{"valid":True,"sid":"sid-1"}})
    def do_GET(self):
        if self.headers["X-FTL-SID"]!="sid-1": return self.reply(401,{})
        self.reply(200,self.summary if self.path=="/api/stats/summary" else {"blocking":"enabled","timer":None})
    def do_DELETE(self):
        self.server.open -= 1; self.reply(204)

def resolver(sock,rcode):
    while True:
        try: q,who = sock.recvfrom(512)
        except OSError: return
        sock.sendto(q[:2]+bytes([0x81,0x80|rcode])+b"\x00\x01\x00\x01\x00\x00\x00\x00"+q[12:],who)

class Reporter(unittest.TestCase):
    def setUp(self):
        self.web = ThreadingHTTPServer(("127.0.0.1",0),Pihole); self.web.open = 0
        threading.Thread(target=self.web.serve_forever,daemon=True).start()
        self.addCleanup(self.web.server_close); self.addCleanup(self.web.shutdown)
        self.base = "http://127.0.0.1:%d"%self.web.server_port
    def udp(self,rcode=0):
        s = socket.socket(socket.AF_INET,socket.SOCK_DGRAM); s.bind(("127.0.0.1",0))
        threading.Thread(target=resolver,args=(s,rcode),daemon=True).start()
        self.addCleanup(s.close)
        return s.getsockname()[1]
    def test_figures_are_read_and_the_session_given_back(self):
        f = dns_reporter.figures(self.base,"sample")
        self.assertEqual((f["blocking"],f["timer"],f["queries_total"],f["queries_blocked"],f["domains_blocked"],f["clients_active"]),("enabled",None,200,30,90000,7))
        self.assertEqual(self.web.open,0)
    def test_missing_figures_are_missing(self):
        with mock.patch.object(Pihole,"summary",{"queries":{"total":"many"}}):
            f = dns_reporter.figures(self.base,"sample")
        self.assertEqual((f["queries_total"],f["queries_blocked"],f["domains_blocked"]),(None,None,None))
    def test_an_answer_an_error_and_silence(self):
        self.assertTrue(dns_reporter.answers("127.0.0.1",self.udp(),"example.com",timeout=1,tries=1))
        self.assertFalse(dns_reporter.answers("127.0.0.1",self.udp(rcode=2),"example.com",timeout=1,tries=1))
        silent = socket.socket(socket.AF_INET,socket.SOCK_DGRAM); silent.bind(("127.0.0.1",0)); self.addCleanup(silent.close)
        self.assertFalse(dns_reporter.answers("127.0.0.1",silent.getsockname()[1],"example.com",timeout=.2,tries=2))
    def test_a_wrong_password_still_reports_whether_dns_answers(self):
        a = mock.Mock(id="pihole",live=False,dns="127.0.0.1:%d"%self.udp(),pihole=self.base); a.name = "example.com"
        r = dns_reporter.reading(a,"wrong")
        self.assertEqual((r["answering"],r["api_ok"],r["blocking"],r["simulated"]),(True,False,"unknown",True))
        self.assertNotIn("queries_total",r)
    def test_schedule_files_keep_the_choices(self):
        with tempfile.TemporaryDirectory() as d, mock.patch("builtins.print"):
            dns_reporter.main(["--units",d,"--id","house","--dns","192.0.2.10:53","--live"])
            unit = (Path(d)/"atlas-dns.service").read_text()
            for part in ("--id house","--dns 192.0.2.10:53","--live","--password-file %d/password"): self.assertIn(part,unit)
        with self.assertRaises(SystemExit): dns_reporter.main(["--units","unused","--id","a b"])
    def test_the_password_never_travels_in_the_clear(self):
        self.assertTrue(dns_reporter.safe("https://pi.hole")); self.assertTrue(dns_reporter.safe("http://127.0.0.1:8053"))
        with self.assertRaises(SystemExit): dns_reporter.main(["--pihole","http://192.0.2.5","--print"])

if __name__=="__main__": unittest.main()
