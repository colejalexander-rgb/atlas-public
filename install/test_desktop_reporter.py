"""The desktop's reporter with made-up answers in place of Windows. Nothing here has run on Windows."""
import ctypes, json, os, subprocess, sys, tempfile, unittest, uuid
from collections import namedtuple
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
here = Path(__file__).resolve().parent
sys.path.insert(0,str(here))
import desktop_backup, desktop_reporter as r

Use = namedtuple("Use","total used free")
def done(code=0,out=b""): return subprocess.CompletedProcess([],code,out,b"")
RUNNING = {"docker":done(),"sc.exe":done(0,b"SERVICE_NAME: Tailscale\r\n        STATE              : 4  RUNNING\r\n"),
           "tasklist.exe":done(0,b"GoogleDriveFS.exe     4242 Console   1    99,000 K\r\n")}

class Machine:
    """A made-up Windows, a made-up backup folder and a clock that only moves when told."""
    def fake(self,folder,clock):
        self.folder,self.now = Path(folder),clock
        self.to = self.folder/"SecretBackupFolder"; self.to.mkdir()
        self.said,self.up,self.times,self.drives = dict(RUNNING),3*24*3600,[(100,200,100),(400,800,400)],{"C:\\":Use(1000,400,600),"D:\\":Use(1000,700,300)}
        def command(*args):
            name = args[0].replace("\\","/").rsplit("/",1)[-1]
            found = self.said["docker" if "docker" in name else name]
            if isinstance(found,BaseException): raise found
            return found
        def usage(drive):
            if drive not in self.drives: raise OSError("not ready")
            return self.drives[drive]
        readings = iter(())
        def system_times():
            nonlocal readings
            found = next(readings,None)
            if found is None: readings = iter(self.times); found = next(readings)
            return found
        for target,name,new in ((r,"command",command),(r,"system_times",system_times),(r,"memory_status",lambda:(16_000,4_000)),(r,"tick_count",lambda:self.up*1000+999),
                (r.shutil,"disk_usage",usage),(r.time,"sleep",lambda s:None),(desktop_backup,"now",lambda:datetime.fromtimestamp(self.now(),timezone.utc))):
            p = patch.object(target,name,new); p.start(); self.addCleanup(p.stop)
    def ago(self,**span): return datetime.fromtimestamp(self.now(),timezone.utc)-timedelta(**span)
    def copy(self,**age):
        name = f"atlas-{self.ago(**age):%Y%m%d-%H%M%S}"
        for end in (".db",".json"): (self.to/(name+end)).write_text("made up")
    def line(self,action,ok=True,**more):
        age = {k:more.pop(k) for k in ("days","hours") if k in more}
        with open(self.to/"log.jsonl","a",encoding="utf-8") as f: f.write(json.dumps(dict(at=f"{self.ago(**age):%Y-%m-%d %H:%M} UTC",action=action,ok=ok,**more))+"\n")
    def arguments(self): return ["--backup",str(self.to),"--drive","C:\\","--drive","D:\\","--token-file",str(self.folder/"token")]
    def args(self,*more): return r.options([*self.arguments(),*more])

class Reader(Machine,unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        self.time = datetime(2026,12,30,9,tzinfo=timezone.utc).timestamp()
        self.fake(d.name,lambda:self.time)
    def reading(self,young_for=None,*more): return r.reading(self.args(*more),young_for)
    def test_the_figures_come_from_windows_and_the_fullest_drive(self):
        got = self.reading(); p = got["payload"]
        # 900 ticks passed, 300 of them idle.
        self.assertEqual((66.7,75.0,70.0,3*24*3600),(p["cpu_pct"],p["memory_pct"],p["disk_pct"],p["uptime_s"]))
        self.assertEqual([("docker","running"),("tailscale","running"),("google-drive","running")],[(s["name"],s["state"]) for s in p["services"]])
        self.assertEqual(("desktop","host",15,True,"up"),(got["id"],got["kind"],got["max_age_minutes"],got["simulated"],p["condition"]))
        self.assertFalse(self.reading(None,"--live")["simulated"]); self.assertNotIn("temp_c",p)
        self.assertEqual(64,ctypes.sizeof(r.Memory),"the size Windows expects")
    def test_the_encrypted_copy_is_told_only_when_asked_for(self):
        self.assertNotIn("encrypted-copy",[s["name"] for s in self.reading()["payload"]["services"]])
        state = lambda *more: [s["state"] for s in self.reading(*more or (None,),"--offsite",str(self.folder))["payload"]["services"] if s["name"]=="encrypted-copy"]
        self.assertEqual(["unhealthy"],state()); self.assertEqual([],state(60),"right after a start it may still be on its way")
        (self.folder/"log.jsonl").write_text(json.dumps(dict(at="x",action="run",ok=True,made=self.ago(hours=40).isoformat()))+"\n"); self.assertEqual(["running"],state())
        (self.folder/"log.jsonl").write_text('{"action":"run","ok":true}\n'); self.assertEqual(["unhealthy"],state(),"a line without its date is no reason to leave it out")
        self.time += 9*3600; self.assertEqual(["unhealthy"],state())
    def test_what_cannot_be_read_is_missing_and_never_zero(self):
        def no(*a): raise OSError("no")
        with patch.object(r,"system_times",no), patch.object(r,"memory_status",no), patch.object(r,"tick_count",no):
            p = self.reading()["payload"]
        self.assertEqual((None,None,None),(p["cpu_pct"],p["memory_pct"],p["uptime_s"]))
        with patch.object(r,"system_times",lambda:(1,2,3)): self.assertIsNone(self.reading()["payload"]["cpu_pct"])      # no time passed
        self.assertIsNone(r.disk([])); self.assertIsNone(r.disk(["E:\\"]))
        self.assertIsNone(r.disk(["C:\\","E:\\"]),"E: may be the full one, so 40 % must not close its alarm")
        self.drives["C:\\"] = Use(1000,950,50); self.assertEqual(95.0,r.disk(["C:\\","E:\\"]))
    def test_services(self):
        states = lambda young=False: {s["name"]:s["state"] for s in r.services(young)}
        self.said.update({"docker":done(1),"sc.exe":done(0,b"STATE : 1  STOPPED"),"tasklist.exe":done(0,b"INFO: No tasks are running which match the specified criteria.\r\n")})
        self.assertEqual({"docker":"stopped","tailscale":"stopped","google-drive":"stopped"},states())
        self.assertEqual({},states(True),"just after a start they may still be starting")
        self.said.update({"docker":subprocess.TimeoutExpired("docker",20),"sc.exe":done(1060),"tasklist.exe":done(1)})
        self.assertEqual({"tailscale":"stopped"},states(),"a Docker that is slow to answer is not called stopped")
        self.said.update({"docker":FileNotFoundError(),"sc.exe":done(5),"tasklist.exe":subprocess.TimeoutExpired("tasklist",20)})
        self.assertEqual({},states())
        self.said = dict(RUNNING,docker=done(1)); self.assertEqual({"tailscale":"running","google-drive":"running"},states(True))
    def test_every_command_has_a_time_limit_and_opens_no_window(self):
        seen = []
        with patch.object(subprocess,"run",lambda args,**kw:seen.append(kw)), patch.object(subprocess,"CREATE_NO_WINDOW",0x08000000,create=True):
            REAL("x")
        self.assertEqual((r.WAIT,0x08000000,subprocess.DEVNULL),(seen[0]["timeout"],seen[0]["creationflags"],seen[0]["stdin"]))
    def test_a_start_is_taken_from_windows_or_from_a_long_pause(self):
        self.up = 100; self.said["docker"] = done(1)
        self.assertNotIn("docker",[s["name"] for s in self.reading()["payload"]["services"]])
        self.up = 3*24*3600      # Fast Startup: Windows counts on through the night
        for young_for,there in ((None,True),(60,False),(r.SETTLE,True)):
            self.assertEqual(there,"docker" in [s["name"] for s in self.reading(young_for)["payload"]["services"]],young_for)
        state = self.folder/"seen.json"; now = self.time
        def run(at):
            age,keep = r.seen(state,at); state.write_text(json.dumps(keep)); return age
        self.assertIsNone(run(now)); self.assertIsNone(run(now+300),"nothing is known before the first long pause")
        self.assertEqual(0,run(now+9*3600)); self.assertEqual(300,run(now+9*3600+300)); self.assertEqual(900,run(now+9*3600+900))
        self.assertEqual(0,run(now+9*3600+900+r.GAP+1)); self.assertEqual(0,run(now),"a clock set back starts again")
        state.write_text("{half"); self.assertIsNone(run(now))
    def test_the_backup_part(self):
        read = lambda: r.backup(self.to)
        self.assertEqual(("error",None,False,None),tuple(read()[k] for k in ("result","completed_at","restore_verified","restore_at")),"no finished copy")
        (self.to/"atlas-20261230-080000.db").write_text("unfinished"); self.assertIsNone(read()["completed_at"])
        self.copy(hours=29); self.line("run",hours=29); self.line("run",False,hours=1,error="Docker refused: SecretWords")
        got = read(); self.assertEqual(("success",self.ago(hours=29).isoformat(),48),(got["result"],got["completed_at"],got["target_hours"]),"starting Docker is no alarm")
        self.time += 2*3600; self.assertEqual("error",read()["result"],"the last run failed and the copy is over 30 hours old")
        self.line("run"); self.assertEqual("success",read()["result"],"an old copy with a good last run is for Atlas to call stale")
    def test_the_restore_test_is_the_last_drill_that_matched(self):
        self.copy(hours=1); self.line("run",hours=1)
        self.line("drill",days=40,matches=True); self.line("drill",days=8,matches=True); self.line("drill",False,days=1,error="The restored counts differ: jobs")
        self.line("status",hours=1); self.line("restore",hours=1,restored=True)
        with open(self.to/"log.jsonl","ab") as f: f.write(b'[1]\n"text"\n{"action":"drill","ok":true,"matches":true,"at":"never"}\n\xff\xfe\n{"at":"2026-12-30 0')
        got = r.backup(self.to)
        self.assertEqual((True,f"{self.ago(days=8):%Y-%m-%dT%H:%M}:00+00:00"),(got["restore_verified"],got["restore_at"]))
    def test_a_missing_folder_is_no_copy_and_one_that_cannot_be_read_is_missing(self):
        self.assertEqual("error",r.backup(self.folder/"not-there")["result"])
        with patch.object(desktop_backup,"copies",lambda f:(_ for _ in ()).throw(PermissionError())):
            self.assertIsNone(self.reading()["payload"]["backup"])
        self.assertIsNone(r.reading(r.options([]))["payload"]["backup"])
    def test_a_file_held_for_a_moment_is_read_again(self):
        self.copy(hours=1); real,calls = desktop_backup.copies,[]
        def held(folder):
            calls.append(1)
            if len(calls)==1: raise PermissionError()
            return real(folder)
        with patch.object(desktop_backup,"copies",held): self.assertEqual("success",self.reading()["payload"]["backup"]["result"])
    def test_no_name_folder_or_error_text_is_sent(self):
        self.copy(hours=1); self.line("run",False,hours=1,error="SecretWords in X:\\made-up-person")
        sent = json.dumps(self.reading(None,"--live"))
        for private in ("SecretBackupFolder","SecretWords","made-up-person",self.folder.name,"atlas-2026","C:\\\\"): self.assertNotIn(private,sent)

REAL = r.command
if __name__=="__main__": unittest.main()
