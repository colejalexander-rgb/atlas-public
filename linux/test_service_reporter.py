"""The service reporter against pretend apps and a pretend Atlas on this machine. No real app is contacted."""
import contextlib, io, json, os, socket, ssl, sys, tempfile, threading, time, unittest, urllib.error
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock
import service_reporter as sr

class App(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def answer(self,code,**headers):
        self.send_response(code)
        for k,v in headers.items(): self.send_header(k,v)
        self.send_header("Content-Length","0"); self.end_headers()
    def do_GET(self):
        self.server.seen.append((self.command,self.path,dict(self.headers)))
        path = self.path.strip("/")
        if path=="slow": self.server.stop.wait(5); return
        if path=="drip":   # headers that never end
            with contextlib.suppress(OSError):
                self.wfile.write(b"HTTP/1.1 200 OK\r\n")
                while not self.server.stop.wait(.1): self.wfile.write(b"X-More: 1\r\n")
            return
        if path=="broken": self.wfile.write(b"nonsense\r\n\r\n"); return
        if path=="counted": return self.answer(200,**{"Atlas-Opens":"12","Atlas-Errors":"3"})
        if path=="counted-500": return self.answer(500,**{"Atlas-Opens":"12","Atlas-Errors":"4"})
        if path=="odd": return self.answer(200,**{"Atlas-Opens":"-1","Atlas-Errors":"9"*13})
        if path=="moved": return self.answer(302,Location="/followed")
        if path=="once":
            n = sum(p=="/once" for _,p,_ in self.server.seen); return self.answer(500 if n==1 else 200)
        self.answer(int(path or 200))
class Atlas(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def do_POST(self):
        sent = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.seen.append((self.path,self.headers["Authorization"],sent))
        self.send_response(self.server.codes.get(sent["service"],200)); self.send_header("Content-Length","0"); self.end_headers()

@unittest.skipIf(sys.platform=="win32","Linux host tool")
class Reporter(unittest.TestCase):
    def serve(self,handler):
        s = ThreadingHTTPServer(("127.0.0.1",0),handler); s.daemon_threads = True; s.seen = []; s.codes = {}; s.stop = threading.Event()
        threading.Thread(target=s.serve_forever,daemon=True).start()
        self.addCleanup(s.server_close); self.addCleanup(s.shutdown); self.addCleanup(s.stop.set)
        return s,"http://127.0.0.1:%d"%s.server_port
    def setUp(self):
        self.app,self.url = self.serve(App); self.atlas,self.base = self.serve(Atlas)
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.dir = Path(d.name)
        self.pause = sr.check.__defaults__[0]
        patch = mock.patch.object(sr.check,"__defaults__",(0,None)); patch.start(); self.addCleanup(patch.stop)
    def file(self,name,text):
        p = self.dir/name; p.write_text(text); os.chmod(p,0o600); return str(p)
    def run_it(self,services,*more):
        """Runs the program as the schedule does. Gives what it printed and its error."""
        out,text = io.StringIO(),services if isinstance(services,str) else json.dumps(services)
        try:
            with contextlib.redirect_stdout(out): sr.main(["--file",self.file("services.json",text),"--token-file",self.file("token","sample-token\n"),"--base",self.base,*more])
        except SystemExit as e: return out.getvalue(),str(e)
        return out.getvalue(),None
    def sent(self): return {s["service"]:s for _,_,s in self.atlas.seen}

    def test_each_answer_has_its_state(self):
        for path,state,reason in (("200","running",None),("204","running",None),("moved","running",None),("401","running",None),("403","running",None),
                ("404","unhealthy","It answered with error 404"),("500","unhealthy","It answered with error 500"),("503","unhealthy","It answered with error 503"),
                ("broken","unhealthy","Its answer was broken")):
            with self.subTest(path): self.assertEqual(sr.ask(f"{self.url}/{path}"),(state,reason))
        self.assertEqual(sr.ask(self.url+"/slow",timeout=.3),("unhealthy","It gave no answer in 0.3 seconds"))
        with socket.socket() as s: s.bind(("127.0.0.1",0)); port = s.getsockname()[1]
        self.assertEqual(sr.ask(f"http://127.0.0.1:{port}/")[0],"stopped")
        self.assertEqual(sr.ask(self.url.replace("http:","https:"))[0],"unhealthy")
    def test_a_machine_that_cannot_be_reached_is_unknown(self):
        for why in (socket.gaierror(-2,"no such name"),OSError(113,"No route to host"),TimeoutError()):
            with self.subTest(why), mock.patch("socket.create_connection",side_effect=why):
                self.assertEqual(sr.ask("http://192.0.2.1/"),("unknown","Its machine could not be reached"))
    def test_a_slow_lookup_is_unknown_and_not_a_broken_app(self):
        stop = threading.Event(); self.addCleanup(stop.set); real = socket.getaddrinfo
        def lookup(host,*a,**k): return stop.wait(9) if host=="slow.invalid" else real(host,*a,**k)
        with mock.patch.object(sr,"WAIT",1), mock.patch("socket.getaddrinfo",lookup):
            self.assertEqual(self.run_it({"named":"http://slow.invalid/","good":self.url+"/200"})[1],None)
        self.assertEqual((self.sent()["named"]["state"],self.sent()["good"]["state"]),("unknown","running"))
    def test_https_that_hangs_or_is_not_trusted(self):
        with socket.create_server(("127.0.0.1",0)) as s:   # accepts and never says a word
            self.assertEqual(sr.ask("https://127.0.0.1:%d/"%s.getsockname()[1],timeout=.3),("unhealthy","It gave no answer in 0.3 seconds"))
        with mock.patch("ssl.SSLContext.wrap_socket",side_effect=ssl.SSLCertVerificationError()):
            self.assertEqual(sr.ask(self.url.replace("http:","https:")),("unhealthy","Its certificate is not trusted"))
    def test_fifty_apps_share_one_set_of_certificates(self):
        with mock.patch("ssl.create_default_context",side_effect=AssertionError), mock.patch("urllib.request.build_opener",side_effect=AssertionError):
            self.assertEqual({s for _,s,*_ in sr.readings({f"a{n}":self.url+"/200" for n in range(50)})},{"running"})
    def test_one_bad_answer_is_asked_again(self):
        self.assertEqual(sr.check(self.url+"/once"),("running",None)); self.assertEqual(len(self.app.seen),2)
        self.assertEqual(sr.check(self.url+"/500")[0],"unhealthy"); self.assertEqual(len(self.app.seen),4)
        sr.check(self.url+"/200"); self.assertEqual(len(self.app.seen),5)

    def test_an_app_that_hangs_holds_up_nobody(self):
        start = time.monotonic()
        with mock.patch.object(sr,"WAIT",1): self.assertIsNone(self.run_it({"hangs":self.url+"/drip","good":self.url+"/200"})[1])
        self.assertLess(time.monotonic()-start,4)
        # The hanging one is still there and must not keep the program from ending.
        self.assertTrue([t for t in threading.enumerate() if "one" in t.name]); self.assertTrue(all(t.daemon for t in threading.enumerate() if "one" in t.name))
        self.assertEqual([s["service"] for _,_,s in self.atlas.seen],["good","hangs"])
        self.assertEqual((self.sent()["hangs"]["state"],self.sent()["hangs"]["reason"]),("unhealthy","It did not finish its answer in time"))
    def test_a_refused_reading_stops_no_other(self):
        self.atlas.codes = dict(gone=404)
        error = self.run_it({"gone":self.url+"/200","good":self.url+"/200"})[1]
        self.assertEqual(error,"gone: Atlas refused the reading: 404"); self.assertEqual(set(self.sent()),{"gone","good"})
    def test_a_atlas_that_cannot_be_reached_is_said_once(self):
        with mock.patch.object(self,"base","http://127.0.0.1:1"), mock.patch("time.sleep"):
            self.assertEqual(self.run_it({x:self.url+"/200" for x in "abc"})[1],"The reporter cannot reach Atlas")
    def test_a_refusal_is_still_said_when_atlas_then_goes_away(self):
        with mock.patch.object(sr.reporter,"send",side_effect=[sr.reporter.Refused("Atlas refused the reading: 404"),SystemExit("The reporter cannot reach Atlas")]) as send:
            error = self.run_it({x:self.url+"/200" for x in "abc"})[1]
        self.assertRegex(error,"^[abc]: Atlas refused the reading: 404\nThe reporter cannot reach Atlas$"); self.assertEqual(send.call_count,2)
    def test_the_whole_check_fits_the_minute(self):
        # Two tries of 5 seconds and the pause between them end before the wait does.
        self.assertLess(5+self.pause+5,sr.WAIT)
        # The last send may start at WAIT+SEND, and one send is two tries of 8 seconds with one between them.
        self.assertLess(sr.WAIT+sr.SEND+17,60); self.assertIn("TimeoutStartSec=60",sr.SERVICE)
        with mock.patch.object(sr,"SEND",-sr.WAIT-1):
            self.assertIn("no time left",self.run_it({"a":self.url+"/200"})[1]); self.assertEqual(self.atlas.seen,[])

    def test_it_only_reads_and_says_only_the_state(self):
        with mock.patch.dict(os.environ,http_proxy="http://127.0.0.1:1",HTTP_PROXY="http://127.0.0.1:1",no_proxy="",NO_PROXY=""):
            self.assertIsNone(self.run_it({"good":self.url+"/moved","bad":self.url+"/500"})[1])
        self.assertEqual({(m,p) for m,p,_ in self.app.seen},{("GET","/moved"),("GET","/500")})
        for _,_,headers in self.app.seen: self.assertFalse({"Authorization","Cookie"}&set(headers)); self.assertNotIn("sample-token",str(headers))
        self.assertEqual({(p,t) for p,t,_ in self.atlas.seen},{("/v1/services/report","Bearer sample-token")})
        self.assertEqual(set(self.sent()["good"]),{"request_id","service","simulated","observed_at","state"})
        self.assertEqual(set(self.sent()["bad"]),{"request_id","service","simulated","observed_at","state","reason"})
        self.assertNotIn(self.url.split("//")[1],str(self.atlas.seen)); self.assertNotEqual(*(s["request_id"] for s in self.sent().values()))
    def test_the_apps_own_totals_go_with_the_reading(self):
        self.assertIsNone(self.run_it({x:f"{self.url}/{x}" for x in ("counted","counted-500","odd","200")})[1])
        told = {id:{k:v for k,v in s.items() if k.endswith("_total")} for id,s in self.sent().items()}
        self.assertEqual(told,{"counted":dict(opens_total=12,errors_total=3),"counted-500":dict(opens_total=12,errors_total=4),"odd":{},"200":{}})
        self.assertEqual(sorted(p for _,p,_ in self.app.seen),["/200","/counted","/counted-500","/counted-500","/odd"])   # no extra request
        self.assertIn("counted: running. Opens so far: 12. Errors so far: 3",self.run_it({"counted":self.url+"/counted"},"--print")[0])
    def test_totals_that_make_no_sense_are_left_out(self):
        for value in ("","-1","1.5","1e3"," 5 x","\u0661","9"*13,"1"*400): self.assertEqual(sr.totals({"Atlas-Opens":value}),{},value)
        self.assertEqual(sr.totals({"Atlas-Opens":"0","Atlas-Errors":str(10**12)}),dict(opens_total=0,errors_total=10**12))
    def test_real_only_when_asked(self):
        self.run_it({"a":self.url+"/200"}); self.assertIs(self.sent()["a"]["simulated"],True)
        self.run_it({"a":self.url+"/200"},"--live"); self.assertIs(self.sent()["a"]["simulated"],False)
    def test_the_token_never_travels_in_the_clear(self):
        with mock.patch.object(self,"base","http://192.0.2.5:8876"): self.assertIn("must use https",self.run_it({"a":self.url+"/200"})[1])
        with mock.patch.object(self,"base",self.base+"/x y"): self.assertIn("not allowed",self.run_it({"a":self.url})[1])
        self.assertEqual(self.atlas.seen,[])
    def test_print_sends_nothing(self):
        out,error = self.run_it({"good":self.url+"/200","bad":self.url+"/500"},"--print")
        self.assertEqual((sorted(out.splitlines()),error),(["bad: unhealthy. It answered with error 500","good: running"],None)); self.assertEqual(self.atlas.seen,[])

    def test_a_mistake_in_the_file_is_explained_without_the_address(self):
        for bad,says in (("not json","is not valid"),("[]","must name 1 to 50"),("{}","must name 1 to 50"),('{"a":"http://hidden/","a":"http://hidden/"}',"each ID once"),
                ({f"a{n}":"http://hidden/" for n in range(51)},"must name 1 to 50"),({"My App":"http://hidden/"},"Service 1 in the file"),({"a":5},"a: use a full"),
                ({"a":"hidden:80"},"a: use a full"),({"a":"file:///hidden"},"a: use a full"),({"a":"http://hidden:port/"},"a: use a full"),({"a":"http://[hidden/"},"a: use a full"),
                ({"a":"http://hidden/x y"},"a: use a full"),({"a":"http://hidden/\n"},"a: use a full"),({"a":"http://me:hidden@host/"},"a: leave the sign-in out")):
            with self.subTest(bad):
                error = self.run_it(bad)[1]; self.assertIn(says,error); self.assertNotIn("hidden",error)
        self.assertEqual((self.app.seen,self.atlas.seen),([],[]))
    def test_the_schedule_is_written_and_not_installed(self):
        with mock.patch("subprocess.run",side_effect=AssertionError):
            self.assertIn("Nothing is scheduled yet",self.run_it("not even read","--units",str(self.dir/"units"),"--live")[0])
        unit = (self.dir/"units/atlas-services.service").read_text()
        for part in (f"--base {self.base} --live","--file %d/services","--token-file %d/token","DynamicUser=yes"): self.assertIn(part,unit)
        self.assertTrue((self.dir/"units/atlas-services.timer").exists())

if __name__=="__main__": unittest.main()
