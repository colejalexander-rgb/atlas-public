import os, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest import mock
import private

# Built from parts, so that this file passes the check it tests.
AT,DOT = "@","."
BAD = {
    "a Windows user folder": "saved in C:"+"\\Users\\"+"someone\\Desktop",
    "a link to a private chat": "https://claude.ai/code/"+"session_"+"01ABCDEFGHijkl",
    "an email address": "write to someone"+AT+"mail-host"+DOT+"com",
    "a private Google link": "https://docs.google"+DOT+"com/document/d/"+"1aB2"*8+"/edit",
    "a hardware address": ":".join(["3c","52","82","1f","aa","07"]),
    "a home network address": "router at 192.168"+DOT+"0"+DOT+"1",
    "a phone number": "call 313-"+"555-0142",
    "a Tailscale name": "https://atlas.tail1234"+DOT+"ts"+DOT+"net",
}
FINE = ("noreply@anthropic.com","a@example.com","sample@example.invalid","192.168.1.50","127.0.0.1","1.1.1.2","0.0.0.0","version 10.11.11",
        "atlas.example.ts.net","machine.tailnet.ts.net","aa:bb:cc:dd:ee:ff","https://docs.google.com/document/d/x/edit","2026-12-28","python@3.12")

class Private(unittest.TestCase):
    def test_each_shape_is_refused_for_its_own_reason(self):
        for why,line in BAD.items():
            with self.subTest(why): self.assertEqual(private.reasons(line),[why])
    def test_a_home_address_with_its_network_size_or_at_the_end_of_a_sentence(self):
        for tail in ("/24",".",":8053"): self.assertEqual(private.reasons(BAD["a home network address"]+tail),["a home network address"])
    def test_samples_pass(self):
        for line in FINE:
            with self.subTest(line): self.assertEqual(private.reasons(line),[])
    def test_a_private_word_is_found_whole_and_never_printed(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp,"a.md").write_text("one\nWorked at Fictional Works.\nfictionalworkshop\n",encoding="utf8")
            self.assertEqual(private.found(tmp,("fictional works",)),["a.md:2 holds a word from the private list"])
    def test_a_missing_list_stops_the_check(self):
        with mock.patch.dict(os.environ,ATLAS_PRIVATE_WORDS="/nonexistent/words"), self.assertRaises(OSError): private.private_words()
    def test_pictures_are_skipped_and_the_command_fails_on_a_find(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp,"p.png").write_bytes(b"\0"+BAD["an email address"].encode())
            self.assertEqual(private.found(tmp),[])
            folder = Path(tmp,"process"); folder.mkdir()
            for name in ("private.py","files.py","shapes.py"): (folder/name).write_bytes(Path(private.__file__).with_name(name).read_bytes())
            run = lambda: subprocess.run([sys.executable,"-B",str(folder/"private.py")],capture_output=True,text=True)
            self.assertEqual(run().returncode,0,run().stdout)
            Path(tmp,"note.md").write_text(BAD["a phone number"],encoding="utf8"); done = run()
            self.assertEqual((done.returncode,done.stdout),(1,"note.md:1 holds a phone number\n"))

if __name__=="__main__": unittest.main()
