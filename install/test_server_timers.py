"""The systemd files for the Linux server. Nothing here starts one on a real systemd."""
import io, re, shlex, shutil, subprocess, sys, tempfile, unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import server_timers as s

@unittest.skipIf(sys.platform=="win32","Linux host tool")
class Timers(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.to = Path(d.name)
        p = patch.object(s,"owner",lambda code:("someone","/home/someone")); p.start(); self.addCleanup(p.stop)
    def go(self,*names):
        with redirect_stdout(io.StringIO()) as out: self.assertEqual(0,s.main([str(self.to),*names]),out.getvalue())
    def text(self,name,end="service"): return (self.to/f"atlas-server-{name}.{end}").read_text()
    def test_each_runs_as_the_owner_and_only_the_updater_gets_docker(self):
        self.go()
        self.assertEqual(8,len(list(self.to.iterdir())))
        for name in s.JOBS:
            self.assertIn("User=someone\n",self.text(name)); self.assertIn("NoNewPrivileges=yes",self.text(name))
            self.assertEqual(name=="updater","SupplementaryGroups=docker" in self.text(name))
            self.assertIn(f"OnUnitActiveSec={s.JOBS[name][1]}\n",self.text(name,"timer"))
        self.assertNotIn("User=root",self.text("updater"))
    def test_every_program_takes_the_words_it_is_given(self):
        """A renamed option or file would otherwise be found only on the server."""
        self.go()
        for name in s.JOBS:
            command = shlex.split(re.search(r"(?m)^ExecStart=(.*)$",self.text(name))[1])
            program = Path(command[1]); self.assertTrue(program.is_file(),program)
            said = subprocess.run([sys.executable,str(program),"--help"],capture_output=True,text=True,timeout=60).stdout
            for word in command[2:]:
                if word.startswith("--"): self.assertIn(word,said,name)
    def test_only_the_named_ones_are_written_and_a_wrong_name_writes_nothing(self):
        self.go("checkin"); self.assertEqual(["atlas-server-checkin.service","atlas-server-checkin.timer"],sorted(p.name for p in self.to.iterdir()))
        self.assertIn("--day 0 24",self.text("checkin"))
        with self.assertRaises(SystemExit),patch("sys.stderr",io.StringIO()): s.main([str(self.to),"other"])
    def test_a_name_that_systemd_would_read_as_more_is_refused(self):
        with patch.object(s,"owner",lambda code:("someone","/home/some one")),redirect_stdout(io.StringIO()):
            self.assertEqual(1,s.main([str(self.to/"u")]))
        self.assertFalse((self.to/"u").exists())
    @unittest.skipUnless(shutil.which("systemd-analyze"),"systemd is not installed")
    def test_systemd_reads_the_files(self):
        with patch.object(s,"owner",lambda code:("root","/root")): self.go()
        done = subprocess.run(["systemd-analyze","verify",*map(str,sorted(self.to.iterdir()))],capture_output=True,text=True,timeout=60)
        self.assertNotRegex(done.stderr,r"atlas-server-\S+:\d+:")

if __name__=="__main__": unittest.main()
