"""The network reader: made-up counts, never a real card or a real Atlas."""
import contextlib, gc, io, tempfile, threading, tracemalloc, unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch
import network_reader as n, reporter

HEAD = "Inter-|   Receive                                                |  Transmit\n face |bytes    packets errs drop fifo frame compressed multicast|bytes    packets errs drop fifo colls carrier compressed\n"
def row(name,received,sent): return f"{name:>6}: {received} 1 0 0 0 0 0 0 {sent} 1 0 0 0 0 0 0\n"

def computer(d):
    root = Path(d); (root/"proc/net").mkdir(parents=True)
    (root/"proc/uptime").write_text("1234.56 99.0\n")
    (root/"proc/net/dev").write_text(HEAD+row("lo",9,9)+row("enp3s0",1000,2000)+row("wlp2s0",30,40)+row("docker0",5,5)+row("veth1a",6,6)+row("tailscale0",7,7))
    for name,real in (("lo",0),("enp3s0",1),("wlp2s0",1),("docker0",0),("veth1a",0),("tailscale0",0)):
        (root/"sys/class/net"/name).mkdir(parents=True)
        if real: (root/"sys/class/net"/name/"device").mkdir()
    return root

class Takes(BaseHTTPRequestHandler):
    """A made-up Atlas that takes every reading."""
    def do_POST(self):
        self.rfile.read(int(self.headers["content-length"])); self.send_response(200); self.send_header("Content-Length","0"); self.end_headers()
    def log_message(self,*a): pass

class Reading(unittest.TestCase):
    def test_only_real_cards_are_sent(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(n.reading(computer(d)),dict(uptime_s=1234.56,cards=dict(enp3s0=[1000,2000],wlp2s0=[30,40])))
    def test_it_waits_and_goes_on_and_says_so_once(self):
        answers = [SystemExit("The reporter cannot reach Atlas")]*3+[reporter.Refused("Atlas refused the reading: 404"),None,None]
        waits,sent = [],[]
        def send(base,token,body,path):
            sent.append(path)
            if (a := answers.pop(0)): raise a
        with tempfile.TemporaryDirectory() as d, patch.object(reporter,"send",send), patch.object(n.time,"sleep",waits.append), \
                patch.object(n.time,"monotonic",return_value=0), contextlib.redirect_stdout(io.StringIO()) as out:
            n.run(computer(d),"http://127.0.0.1:8876","made-up",rounds=6)
        self.assertEqual(waits,[n.AWAY]*3+[n.REFUSED,n.EVERY,n.EVERY])
        self.assertEqual(out.getvalue().splitlines(),["The reporter cannot reach Atlas","Atlas refused the reading: 404","Sending again"])
        self.assertEqual(set(sent),{"/v1/live/network"})
    def test_a_busy_atlas_is_asked_again_at_once_and_a_dead_sign_in_ends_the_program(self):
        with tempfile.TemporaryDirectory() as d:
            root = computer(d)
            def answered(code):
                with patch.object(reporter,"send",side_effect=reporter.Refused(f"Atlas refused the reading: {code}")): return n.once(root,"http://127.0.0.1:8876","made-up")[1]
            self.assertEqual([answered(c) for c in (503,409,404)],[n.EVERY,n.REFUSED,n.REFUSED])
            for code in (401,403):
                with self.assertRaises(SystemExit) as ended: answered(code)
                self.assertTrue(ended.exception.code)      # not zero, so systemd starts it again, which reads the sign-in anew
    def test_many_sends_keep_no_memory(self):
        """It runs for months. With the cleaner off, as when Python is late with it, what each send left behind would add up."""
        server = HTTPServer(("127.0.0.1",0),Takes); threading.Thread(target=server.serve_forever,daemon=True).start()
        self.addCleanup(server.server_close); self.addCleanup(server.shutdown)
        with tempfile.TemporaryDirectory() as d:
            root,base = computer(d),f"http://127.0.0.1:{server.server_port}"
            def send(times):
                for _ in range(times): self.assertEqual(n.once(root,base,"made-up"),(None,n.EVERY))
            send(20)      # what is made once
            gc.collect(); gc.disable(); tracemalloc.start()
            try:
                send(200); kept = tracemalloc.get_traced_memory()[0]
            finally: tracemalloc.stop(); gc.enable()
        self.assertLess(kept,400_000,f"200 sends left {kept} bytes behind")
    def test_unreadable_is_not_sent_as_nothing(self):
        with tempfile.TemporaryDirectory() as d, patch.object(reporter,"send") as send:
            self.assertEqual(n.once(Path(d),"http://127.0.0.1:8876","made-up"),("The network cards cannot be read",n.AWAY))
        send.assert_not_called()
    def test_the_service_needs_no_administrator_and_talks_to_this_computer_only(self):
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
            n.main(["--units",d]); text = (Path(d)/"atlas-network-reader.service").read_text()
        for line in ("DynamicUser=yes","CapabilityBoundingSet=","IPAddressDeny=any","IPAddressAllow=localhost","LoadCredential=token:/etc/atlas-reporter/token"):
            self.assertIn(f"\n{line}\n",text)
        self.assertNotIn("PrivateNetwork",text)      # it would see its own network instead of the computer's

if __name__=="__main__": unittest.main()
