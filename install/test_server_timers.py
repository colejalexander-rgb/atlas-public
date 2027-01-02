"""The systemd files for the Linux server. Nothing here starts one on a real systemd."""
import io, re, shlex, shutil, subprocess, sys, tempfile, unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import server_timers as s
REAL,OPEN = s.others_can_change,s.open_settings

@unittest.skipIf(sys.platform=="win32","Linux host tool")
class Timers(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.to = Path(d.name)
        homes = {"someone":"/home/someone","atlas-updater":"/var/lib/atlas-updater","root":"/root"}
        for name,fake in (("person",lambda n:(n,homes[n]) if n in homes else s.fail(n)),("others_can_change",lambda code:False),("open_settings",lambda code:False)):
            p = patch.object(s,name,fake,create=True); p.start(); self.addCleanup(p.stop)
    def go(self,*names,code=0,user="someone"):
        with redirect_stdout(io.StringIO()) as out: self.assertEqual(code,s.main([str(self.to/"u"),*names,"--user",user]),out.getvalue())
        return out.getvalue()
    def text(self,name,end="service"): return (self.to/f"u/atlas-server-{name}.{end}").read_text()
    def test_only_the_updater_has_docker_and_it_has_an_account_of_its_own(self):
        self.go()
        self.assertEqual(10,len(list((self.to/"u").iterdir())))
        for name in s.JOBS:
            self.assertIn("NoNewPrivileges=yes",self.text(name)); self.assertIn(f"OnUnitActiveSec={s.JOBS[name][1]}\n",self.text(name,"timer"))
            self.assertIn("User=atlas-updater\n" if name=="updater" else "User=someone\n",self.text(name))
            self.assertEqual(name=="updater","SupplementaryGroups=docker" in self.text(name))
        self.assertIn("--backup /var/lib/atlas-updater/AtlasUpdater/backups",self.text("updater"))
        self.assertIn("--live --key-file /home/someone/AtlasNextDNS/key --token-file /home/someone/AtlasNextDNS/token",self.text("nextdns"))      # NEXT-8
    def test_no_updater_from_a_folder_that_others_can_change_and_nothing_is_written(self):
        with patch.object(s,"others_can_change",lambda code:True): self.assertIn("alone can change",self.go(code=1))
        self.assertFalse((self.to/"u").exists())
    def test_no_timer_while_other_accounts_can_open_the_settings_file(self):
        code = self.to/"code"; (code/"atlas").mkdir(parents=True); env = code/"atlas/.env"
        with patch.object(s,"open_settings",OPEN):
            for mode in (0o644,0o640,0o604):
                env.write_text("ATLAS_OWNER_TOKEN=made-up\n"); env.chmod(mode)
                for name in s.JOBS:
                    with self.assertRaisesRegex(ValueError,"chmod 600"): s.write(self.to/"u",[name],"someone",code)
            self.assertFalse((self.to/"u").exists())
            env.chmod(0o600); s.write(self.to/"u",["checkin"],"someone",code); env.unlink(); s.write(self.to/"u",["checkin"],"someone",code)
    def test_one_writable_file_anywhere_in_the_folder_is_enough_to_refuse(self):
        d = self.to/"code"; (d/"linux").mkdir(parents=True); d.chmod(0o755); (d/"linux").chmod(0o755)
        f = d/"linux/changes_reader.py"; f.write_text("x"); f.chmod(0o644); (d/"link").symlink_to("linux")
        check = lambda:REAL(d,d.stat().st_uid)
        self.assertFalse(check()); f.chmod(0o666); self.assertTrue(check())
        f.chmod(0o644); self.assertTrue(REAL(d,d.stat().st_uid+1))
    def test_the_others_never_run_as_root_or_as_the_updater(self):
        for user in ("root","atlas-updater"): self.go("checkin",code=1,user=user)
        self.assertFalse((self.to/"u").exists())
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
        self.go("checkin"); self.assertEqual(["atlas-server-checkin.service","atlas-server-checkin.timer"],sorted(p.name for p in (self.to/"u").iterdir()))
        self.assertIn("--day 0 24",self.text("checkin"))
        with self.assertRaises(SystemExit),patch("sys.stderr",io.StringIO()): s.main([str(self.to),"other"])
    @unittest.skipUnless(shutil.which("systemd-analyze"),"systemd is not installed")
    def test_systemd_reads_the_files(self):
        with patch.object(s,"person",lambda n:("daemon","/usr/sbin")): self.go()
        done = subprocess.run(["systemd-analyze","verify",*map(str,sorted((self.to/"u").iterdir()))],capture_output=True,text=True,timeout=60)
        self.assertNotRegex(done.stderr,r"atlas-server-\S+:\d+:")

if __name__=="__main__": unittest.main()
