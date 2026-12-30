import contextlib, io, tempfile, threading, unittest
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from watch import EMPTY, main, probe, step

NOW = "2026-12-28T12:00:00+00:00"
def run(results,planned=None):
    state,lines = EMPTY,[]
    for ok in results:
        state,line = step(state,ok,NOW,planned)
        if line: lines.append(line)
    return state["state"],lines

class Watch(unittest.TestCase):
    def test_told_once_and_recovery_once(self):
        state,lines = run([True]+[False]*10+[True]*5)
        self.assertEqual((state,len(lines)),("up",2))
    def test_a_blip_or_a_flap_is_not_an_outage(self):
        self.assertEqual(run([True,False,False,True,False,False,True]),("up",[]))
        state,lines = run([False,False,False,True,False,True,False])
        self.assertEqual((state,len(lines)),("down",1))
    def test_planned_silence_is_not_reported(self):
        later = datetime(2026,12,29,tzinfo=timezone.utc)
        self.assertEqual(run([True]+[False]*9,later),("up",[]))
        self.assertEqual(len(run([False]*3,datetime(2026,12,28,tzinfo=timezone.utc))[1]),1)
    def test_only_atlass_own_answer_counts(self):
        class Answer(BaseHTTPRequestHandler):
            body,code = b'{"mode":"simulation"}',200
            def do_GET(self):
                self.send_response(self.code); self.end_headers(); self.wfile.write(self.body)
            def log_message(self,*a): pass
        server = ThreadingHTTPServer(("127.0.0.1",0),Answer)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        self.addCleanup(server.server_close); self.addCleanup(server.shutdown)
        url = f"http://127.0.0.1:{server.server_port}"
        self.assertTrue(probe(url))
        for body,code in ((b"<html>sign in</html>",200),(b"[]",200),(b'{"mode":1}',502),(b"",302)):
            Answer.body,Answer.code = body,code
            self.assertFalse(probe(url),(body,code))
        with self.assertRaises(SystemExit): probe("http://example.invalid")
    def test_command_keeps_state_and_survives_a_damaged_file(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"w.json"; path.write_text("{not json")
            args = ["--base","https://x.invalid","--state",str(path)]
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                codes = [main(args,reach=lambda base:False) for _ in range(4)]
            self.assertEqual((codes,len(out.getvalue().splitlines())),([0,0,1,1],1))

if __name__=="__main__": unittest.main()
