"""The check-in against a pretend outside service, Atlas and resolver on this machine. Nothing leaves it."""
import contextlib, io, json, os, socket, sys, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock
import checkin
from test_dns_reporter import resolver

SECRET = "3f0c-secret"
class Outside(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def do_GET(self):
        s = self.server
        if self.path=="/v1/health": code,body = s.health
        else:
            s.seen.append((self.path,dict(self.headers)))
            code,body = s.answers.pop(0) if s.answers else (200,"OK")
        self.send_response(code)
        if code==302: self.send_header("Location","/elsewhere")
        self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body.encode())

@unittest.skipIf(sys.platform=="win32","Linux host tool")
class CheckIn(unittest.TestCase):
    def setUp(self):
        self.web = ThreadingHTTPServer(("127.0.0.1",0),Outside); self.web.seen,self.web.answers = [],[]
        self.web.health = (200,json.dumps({"mode":"sandbox"}))
        threading.Thread(target=self.web.serve_forever,daemon=True).start()
        self.addCleanup(self.web.server_close); self.addCleanup(self.web.shutdown)
        self.base = "http://127.0.0.1:%d"%self.web.server_port
        s = socket.socket(socket.AF_INET,socket.SOCK_DGRAM); s.bind(("127.0.0.1",0)); self.addCleanup(s.close)
        threading.Thread(target=resolver,args=(s,0),daemon=True).start()
        self.dns = "127.0.0.1:%d"%s.getsockname()[1]
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.dir = Path(d.name)
        self.file = self.dir/"addresses"
        self.write("".join(f"{n}={self.base}/{SECRET}-{n}\n" for n in checkin.NAMES))
        nap = mock.patch("time.sleep"); nap.start(); self.addCleanup(nap.stop)
    def write(self,text): self.file.write_text(text); self.file.chmod(0o600)
    def run_it(self,*more,dns=None):
        out = io.StringIO()
        with contextlib.redirect_stdout(out): code = checkin.main(["--file",str(self.file),"--base",self.base,"--dns",dns or self.dns,*more])
        self.assertNotIn(SECRET,out.getvalue())
        return code,out.getvalue()
    def pinged(self): return [p.rsplit("-",1)[1] for p,_ in self.web.seen]

    def test_all_well_checks_in_three_times_and_sends_only_the_address(self):
        code,out = self.run_it()
        self.assertEqual((code,self.pinged()),(0,["server","atlas","dns"]))
        self.assertEqual({k.lower() for _,h in self.web.seen for k in h},{"accept-encoding","host","user-agent","connection"})
    def test_a_file_from_before_the_rename_still_works(self):
        self.assertEqual(checkin.addresses("relay=https://hc-ping.com/a"),{"atlas":"https://hc-ping.com/a"})
        with self.assertRaisesRegex(ValueError,"twice"): checkin.addresses("relay=https://hc-ping.com/a\natlas=https://hc-ping.com/b")

    def test_a_silent_part_is_held_back_and_the_rest_still_go(self):
        self.web.health = (502,"bad gateway")
        self.assertEqual((self.run_it()[0],self.pinged()),(0,["server","dns"]))
        self.web.seen.clear(); self.web.health = (200,"<html>Sign in</html>")
        dead = socket.socket(socket.AF_INET,socket.SOCK_DGRAM); dead.bind(("127.0.0.1",0)); port = dead.getsockname()[1]; dead.close()
        code,out = self.run_it(dns=f"127.0.0.1:{port}")
        self.assertEqual((code,self.pinged()),(0,["server"])); self.assertIn("dns: not answering",out)
    def test_an_unknown_address_fails_loudly_though_the_service_says_200(self):
        self.web.answers = [(200,"OK (not found)")]
        code,out = self.run_it()
        self.assertEqual((code,self.pinged()),(1,["server","atlas","dns"])); self.assertIn("server: the service does not know this address",out)
    def test_a_passing_fault_is_tried_again_and_a_lasting_one_fails(self):
        self.web.answers = [(500,"")]
        self.assertEqual((self.run_it()[0],self.pinged()),(0,["server","server","atlas","dns"]))
        self.web.seen.clear(); self.web.answers = [(500,"")]*3
        code,out = self.run_it()
        self.assertEqual(code,1); self.assertIn("refused it: 500",out)
    def test_a_redirect_is_not_followed(self):
        self.web.answers = [(302,"")]*3
        self.assertEqual(self.run_it()[0],1)
        self.assertNotIn("/elsewhere",[p for p,_ in self.web.seen])
    def test_looking_sends_nothing(self):
        code,out = self.run_it("--print")
        self.assertEqual((code,self.web.seen,out.count("answering")),(0,[],3))
    def test_only_the_checks_that_are_set_up_run(self):
        self.write(f"# comment\n\nserver = {self.base}/{SECRET}-server\n")
        self.assertEqual((self.run_it()[0],self.pinged()),(0,["server"]))
    def test_a_bad_file_is_refused_without_showing_the_address(self):
        good = f"https://hc-ping.com/{SECRET}"
        for bad in ("",f"router={good}",f"server=http://hc-ping.com/{SECRET}",f"server=https://me:pw@hc-ping.com/{SECRET}",f"server={SECRET}",f"server={good}#x",
                    f"server={good} extra",f"server={good}\nserver={good}2",f"server={good}\ndns={good}",f"server=https://[bad/{SECRET}"):
            self.write(bad)
            with self.assertRaises(SystemExit) as e: self.run_it()
            self.assertNotIn(SECRET,str(e.exception)); self.assertNotIn(str(e.exception),("","0"),bad)
        self.assertEqual(self.web.seen,[])
    def test_a_file_others_can_read_is_refused(self):
        self.file.chmod(0o644)
        with self.assertRaises(SystemExit) as e: self.run_it()
        self.assertIn("chmod 600",str(e.exception))
    def test_schedule_is_confined(self):
        code,_ = self.run_it("--units",str(self.dir/"units"),dns="192.0.2.10:53")
        text = "".join(p.read_text() for p in (self.dir/"units").iterdir())
        for need in ("DynamicUser=yes","ProtectSystem=strict","LoadCredential=addresses:/etc/atlas-checkin/addresses","OnUnitActiveSec=300","TimeoutStartSec=120"): self.assertIn(need,text.splitlines())
        self.assertIn("--dns 192.0.2.10:53 ",text)
        self.assertNotIn(SECRET,text)
        with self.assertRaises(SystemExit): checkin.main(["--units",str(self.dir),"--dns","a b"])
        for bad in ("192.0.2.10:99999","192.0.2.10:0","[::1]:53",":53"):
            with self.assertRaises(SystemExit,msg=bad): checkin.main(["--units",str(self.dir/"bad"),"--dns",bad])
        self.assertFalse((self.dir/"bad").exists())
    def test_a_part_that_breaks_does_not_stop_the_others(self):
        self.write("".join(f"{n}={self.base}/{SECRET}-{n}\n" for n in ("dns","atlas","server")))
        with mock.patch("dns_reporter.answers",side_effect=RuntimeError(SECRET)): code,out = self.run_it()
        self.assertEqual((code,self.pinged()),(1,["atlas","server"])); self.assertIn("dns: could not be checked, RuntimeError",out)
    def test_every_wait_has_an_end(self):
        """The longest run possible stays inside the unit's 120 seconds. A part that is silent sends no check-in."""
        def longest(work):
            waits = []
            def hang(opener,url,timeout): waits.append(timeout); raise TimeoutError
            with mock.patch("time.sleep",waits.append), mock.patch.object(checkin.urllib.request.OpenerDirector,"open",hang): work()
            return sum(waits)
        outside,atlas,dns = longest(lambda:checkin.checkin("https://192.0.2.1/x")),longest(lambda:checkin.atlas_answers(self.base)),3*3.5
        self.assertLess(max(3*outside,outside+atlas+dns,2*outside+atlas),110)

if __name__=="__main__": unittest.main()
