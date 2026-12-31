"""The desktop's check-in against a pretend outside service on this machine. Nothing leaves it. Nothing here has run on Windows."""
import contextlib, io, sys, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import desktop_checkin as d

SECRET = "3f0c-secret"
class Outside(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def do_GET(self):
        self.server.seen.append((self.path,{k.lower() for k in self.headers}))
        code,body = self.server.answers.pop(0) if self.server.answers else (200,"OK")
        self.send_response(code); self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body.encode())

class CheckIn(unittest.TestCase):
    def setUp(self):
        self.web = ThreadingHTTPServer(("127.0.0.1",0),Outside); self.web.seen,self.web.answers = [],[]
        threading.Thread(target=self.web.serve_forever,daemon=True).start()
        self.addCleanup(self.web.server_close); self.addCleanup(self.web.shutdown)
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.file = Path(t.name)/"address"
        self.url = f"http://127.0.0.1:{self.web.server_port}/{SECRET}"; self.write(f"server={self.url}\n")
        # Who may read a file on Windows has tests of its own.
        for p in (patch("time.sleep"),patch.object(d.dns_reporter,"WINDOWS",False)): p.start(); self.addCleanup(p.stop)
    def write(self,text): self.file.write_text(text); self.file.chmod(0o600)
    def run_it(self,hour,*more):
        """(exit text or None, what was asked of the service). The address is in nothing it prints or logs."""
        out,self.web.seen[:] = io.StringIO(),[]
        with patch.object(d,"hour",lambda:hour), contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            try: d.main(["--file",str(self.file),*more]); code = None
            except SystemExit as e: code = str(e.code)
        self.out = out.getvalue(); log = self.file.with_name("log.txt"); self.log = log.read_text(encoding="utf-8") if log.exists() else ""
        self.assertNotIn(SECRET,self.out+self.log+str(code))
        return code,[path.replace("/"+SECRET,"") or "well" for path,_ in self.web.seen]
    def test_by_day_silence_is_a_fault_and_by_night_it_is_not(self):
        for hour in (8,12,19): self.assertEqual((None,["well","/start"]),self.run_it(hour),hour)
        for hour in (20,23,0,7): self.assertEqual((None,["well"]),self.run_it(hour),hour)
        self.assertEqual((None,["well","/start"]),self.run_it(1,"--day","18","2"))
        for hour in (2,17): self.assertEqual((None,["well"]),self.run_it(hour,"--day","18","2"),hour)
        self.assertEqual((None,["well","/start"]),self.run_it(23,"--day","0","24"))
    def test_only_the_request_is_sent(self):
        self.run_it(12); self.assertEqual({"accept-encoding","host","user-agent","connection"},set().union(*(h for _,h in self.web.seen)))
    def test_print_sends_and_writes_nothing(self):
        self.assertEqual((None,[]),self.run_it(12,"--print")); self.assertIn("by day",self.out); self.assertEqual("",self.log)
    def test_a_refusal_is_logged_and_nothing_is_started_after_it(self):
        self.web.answers = [(200,"OK (not found)")]
        code,asked = self.run_it(12)
        self.assertIn("does not know this address",code); self.assertEqual(["well"],asked); self.assertIn("Failed: Not checked in",self.log)
        self.web.answers = [(200,"OK"),(200,"OK (rate limited)")]
        code,_ = self.run_it(12); self.assertIn("did not accept it",code); self.assertIn("Checked in, but",code)
        self.web.answers = [(500,"")]; self.assertEqual((None,["well","well","/start"]),self.run_it(12),"a passing fault is tried again")
    def test_a_wrong_file_is_refused_without_showing_it(self):
        for bad in ("",self.url,f"atlas={self.url}",f"server={self.url}\natlas={self.url}2",f"server={self.url}/",f"server={self.url}/start",
                    f"server={self.url}/fail",f"server={self.url}?create=1",f"server=http://hc-ping.com/{SECRET}"):
            self.write(bad); code,asked = self.run_it(12); self.assertEqual([],asked,bad); self.assertNotIn(code,(None,"0",""),bad)
        self.file.unlink(); self.assertIn("Cannot read the address file",self.run_it(12)[0])
    @unittest.skipIf(sys.platform=="win32","file modes")
    def test_a_file_others_can_read_is_refused(self):
        self.file.chmod(0o644); self.assertIn("Other users can read the address",self.run_it(12)[0]); self.assertEqual([],self.web.seen)
    def test_hours_that_make_no_sense_are_refused(self):
        for bad in (("8","8"),("8","25"),("-1","20")): 
            code,asked = self.run_it(12,"--day",*bad); self.assertIn("two different hours",code); self.assertEqual([],asked); self.assertIn("two different hours",self.log)

if __name__=="__main__": unittest.main()
