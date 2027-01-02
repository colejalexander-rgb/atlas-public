"""The NextDNS reader against a pretend NextDNS and a pretend Atlas on this computer. NET-02. No real service is contacted."""
import contextlib, io, json, os, sys, tempfile, threading, unittest, urllib.parse
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import nextdns_reporter as r, dns_reporter

KEY = "made-up-key-0123456789"
def rows(**n): return [dict(status=k,queries=v) for k,v in n.items()]

class Pretend(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def answer(self,code,body):
        data = body if isinstance(body,bytes) else json.dumps(body).encode()
        self.send_response(code)
        if code==302: self.send_header("Location","/elsewhere")
        self.send_header("Content-Length",str(len(data))); self.end_headers(); self.wfile.write(data)
    def do_GET(self):
        s = self.server; url = urllib.parse.urlsplit(self.path); query = dict(urllib.parse.parse_qsl(url.query))
        s.asked.append((url.path,query,self.headers["X-Api-Key"]))
        if s.code!=200: return self.answer(s.code,{"errors":[{"code":"authRequired"}]})
        if s.raw is not None: return self.answer(200,s.raw)
        if url.path=="/profiles": return self.answer(200,{"data":s.profiles})
        self.answer(200,{"data":s.day if query["from"]=="-1d" else s.month,"meta":{"pagination":{"cursor":None}}})
    def do_POST(self):
        s = self.server; s.told.append((self.path,self.headers["Authorization"],json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
        self.answer(s.atlas,{})

class Reader(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.dir = Path(d.name)
        for name,words in (("key",KEY),("token","made-up-token")): (self.dir/name).write_text(words+"\n"); os.chmod(self.dir/name,0o600)
        s = self.web = ThreadingHTTPServer(("127.0.0.1",0),Pretend)
        s.asked,s.told,s.code,s.atlas,s.raw = [],[],200,200,None
        s.profiles,s.day,s.month = [dict(id="zyx123",name="Home")],rows(default=800,blocked=150,allowed=40,relayed=10),rows(default=9000,blocked=1000)
        threading.Thread(target=s.serve_forever,daemon=True).start(); self.addCleanup(s.server_close); self.addCleanup(s.shutdown)
        self.base = "http://127.0.0.1:%d"%s.server_port
        for target,name,new in ((r,"API",self.base),(r,"now",lambda:datetime(2027,2,14,9,tzinfo=timezone.utc)),(dns_reporter,"WINDOWS",False)):
            p = patch.object(target,name,new); p.start(); self.addCleanup(p.stop)
    def run_it(self,*more):
        """(how it ended, what it printed)"""
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            try: r.main(["--key-file",str(self.dir/"key"),"--token-file",str(self.dir/"token"),"--base",self.base,*more]); end = None
            except SystemExit as e: end = e.code
        return end,out.getvalue()
    def log(self): return (self.dir/"log.txt").read_text()
    def test_the_counts_reach_atlas_and_nothing_else_does(self):
        self.assertEqual((None,""),self.run_it("--live"))
        (path,who,said), = self.web.told; said.pop("request_id")
        self.assertEqual(("/v1/dns/report","Bearer made-up-token"),(path,who))
        self.assertEqual(dict(resolver="nextdns",kind="nextdns",simulated=False,answering=True,api_ok=True,queries_total=1000,queries_blocked=150,queries_month=10000),said)
        self.assertEqual([("/profiles",{},KEY),("/profiles/zyx123/analytics/status",{"from":"-1d"},KEY),
            ("/profiles/zyx123/analytics/status",{"from":"2027-02-01T00:00:00Z"},KEY)],self.web.asked)
        self.assertIn("Told Atlas the counts",self.log())
    def test_print_sends_nothing_and_a_reading_is_a_sample_unless_live(self):
        end,out = self.run_it("--print"); said = json.loads(out)
        self.assertEqual((None,True,1000,[]),(end,said["simulated"],said["queries_total"],self.web.told)); self.assertFalse((self.dir/"log.txt").exists())
    def test_a_named_profile_is_used_and_several_need_a_name(self):
        self.run_it("--profile","xyz9"); self.assertEqual("/profiles/xyz9/analytics/status",self.web.asked[0][0]); self.assertEqual(2,len(self.web.asked))
        for found in ([],[dict(id="a1"),dict(id="b2")]):
            self.web.profiles = found; self.assertIn(f"has {len(found)} profiles",self.run_it()[0])
        self.web.profiles = [dict(id="../account")]; self.assertIn("cannot be read",self.run_it()[0]); self.assertEqual("/profiles",self.web.asked[-1][0])
        self.assertEqual(2,self.run_it("--profile","../account")[0])
        # NEXT-1: the hourly timer names none, so a file beside the key does.
        (self.dir/"profile").write_text("b2\n"); self.web.asked.clear(); self.run_it(); self.assertEqual("/profiles/b2/analytics/status",self.web.asked[0][0])
        (self.dir/"profile").write_text("../account"); self.web.asked.clear(); self.assertIn("does not hold one profile",self.run_it()[0]); self.assertEqual([],self.web.asked)
    def test_what_cannot_be_counted_is_missing_and_never_zero(self):
        for odd in ([],[7],[dict(status="blocked")],rows(default=5,blocked="many"),rows(default=-1),rows(default=True),[dict(status=None,queries=1)],rows(default=1)*2):
            self.assertEqual((None,None),r.counts(odd),odd)
        self.assertEqual((5,0),r.counts(rows(default=5)),"a day with lookups and nothing blocked is a real zero")
        self.web.day = []; self.assertIsNone(self.run_it()[0]); said = self.web.told[-1][2]
        self.assertEqual((True,None,None,10000),(said["api_ok"],said["queries_total"],said["queries_blocked"],said["queries_month"])); self.assertIn("keeps none yet",self.log())
    def test_a_failure_is_told_without_figures(self):
        for code,why in ((403,"does not accept the key"),(404,"does not know the profile"),(429,"slow down"),(500,"answered 500"),(302,"answered 302")):
            self.web.code = code; end,_ = self.run_it(); said = self.web.told[-1][2]
            self.assertIn(why,end); self.assertIn(why,self.log()); self.assertEqual((False,False),(said["answering"],said["api_ok"])); self.assertNotIn("queries_total",said)
        self.assertNotIn("/elsewhere",[a[0] for a in self.web.asked],"a redirect would carry the key along")
        self.web.code = 200
        for raw in (b"<html>",b"[]",b"{}",b'{"data":5}',b"["*100_000):
            self.web.raw = raw; self.assertIn("cannot be read",self.run_it()[0])
        with patch.object(r,"API","http://127.0.0.1:1"): self.assertIn("cannot be reached",self.run_it()[0])
    def test_the_key_shows_nowhere(self):
        seen = ""
        for code in (200,403,500):
            self.web.code = code
            for more in ((),("--print",)): seen += str(self.run_it(*more))
        self.assertNotIn(KEY,seen+self.log()+json.dumps(self.web.told)); self.assertNotIn("zyx123",json.dumps(self.web.told))
    def test_the_real_address_is_https_and_a_proxy_is_not_used(self):
        self.assertIn('API = "https://api.nextdns.io"',Path(r.__file__).read_text(encoding="utf-8"))
        with patch.dict(os.environ,{"http_proxy":"http://127.0.0.1:1","https_proxy":"http://127.0.0.1:1"}): self.assertIsNone(self.run_it()[0])
    def test_a_key_file_others_can_read_or_that_holds_no_key_is_refused(self):
        os.chmod(self.dir/"key",0o644); self.assertIn("Other users can read the key",self.run_it()[0]); os.chmod(self.dir/"key",0o600)
        for odd in ("","two words here","short"): (self.dir/"key").write_text(odd); self.assertIn("does not hold one key",self.run_it()[0])
        (self.dir/"key").unlink(); self.assertIn("Cannot read the key file",self.run_it()[0]); self.assertEqual([],self.web.asked+self.web.told)
    def test_a_key_given_in_place_of_a_file_is_not_repeated(self):
        for wrong in ("--key","--key-file"):
            with patch.object(r,"note") as noted: end,out = self.run_it(wrong,KEY)
            self.assertNotIn(KEY,str(end)+str(noted.mock_calls))
        self.assertEqual(2,self.run_it("--key",KEY)[0],"--key is no short form of --key-file")
    def test_a_refusal_by_atlas_says_what_to_do(self):
        for code,why in ((401,"no longer accepts"),(403,"switched off")):
            self.web.atlas = code; self.assertIn(why,self.run_it()[0]); self.assertIn(why,self.log())

if __name__=="__main__": unittest.main()
