"""The real PowerShell command, run against a pretend Windows desktop. Not a check on Windows itself."""
import json, os, re, shutil, subprocess, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT,COLLECTOR = HERE/"Start-AtlasPlan.ps1",HERE.parent/"host-readiness/Collect-AtlasHostReadiness.ps1"
PWSH = shutil.which("pwsh") or shutil.which("powershell")
GIT = """#!/bin/sh
case "$*" in
 *rev-parse*) echo 83f6c2ff30600000000000000000000000000000;; *show-current*) echo SECRET-branch;; *--version*) echo 'git version 2.53.0.windows.1';;
 *status*) [ -n "$DIRTY" ] && echo ' M SECRET-file'; exit 0;;
esac
"""
DOCKER = """#!/bin/sh
[ -n "$ENGINE_OFF" ] && [ "$1" != --version ] && [ "$1" != compose ] && { echo 'SECRET-error' >&2; exit 1; }
case "$*" in
 --version) echo 'Docker version 29.1.0, build abc';; 'compose version --short') echo 5.0.1;; 'context show') echo desktop-linux;;
 'context inspect'*) echo 'npipe:////./pipe/dockerDesktopLinuxEngine';; 'ps '*) printf 'a%.0s' $(seq 64); echo;;
 inspect*'(index .Config.Labels `com.docker.compose.project`)'*) case "$*" in *'"'*) exit 64;; esac; [ -n "$NO_INSPECT" ] && exit 1
  echo '["/SECRET-container","SECRET-image","running",null,"SECRET-project","atlas","no",{"8000/tcp":null},2]';;
 inspect*) echo 'template parsing error' >&2; exit 64;; 'volume ls'*) echo SECRET-volume; [ -n "$OLD_ATLAS" ] && echo atlas-review_state; exit 0;;
esac
"""

class Source(unittest.TestCase):
    """INSTALL-1 for reviewers without PowerShell."""
    def test_nothing_in_it_changes_the_computer(self):
        code = "\n".join(l for l in SCRIPT.read_text(encoding="ascii").splitlines() if not l.lstrip().startswith("#"))
        verbs = {v for v,_ in re.findall(r"\b([A-Z][a-z]+)-([A-Z][A-Za-z]+)\b",code)}
        self.assertEqual(verbs-{"Get","Test","Join","Split","Select","Where","Sort","New","Write","Convert","Try","Run","Find","Read","Collect","Start"},{"ForEach"}&verbs)
        self.assertEqual(set(re.findall(r"\bNew-\w+ [\w.]+",code)),{"New-Object System.Collections.ArrayList","New-Object IO.FileStream"})
        self.assertEqual(set(re.findall(r"\bWrite-\w+",code)),{"Write-Error"})
        self.assertNotRegex(code,r"(?i)Invoke-|Start-Process|RunAs|Set-|Remove-|\brm\b|\bdel\b|install'|pull|\bup\b'|down'|prune")
        self.assertIn("[IO.FileMode]::CreateNew",code)

@unittest.skipUnless(PWSH and os.name=="posix","PowerShell is not installed, so the command itself did not run")
class Command(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.dir = Path(d.name)
        project = self.dir/"D/SECRET-projects"
        for p in (self.dir/"C",self.dir/"E",self.dir/"bin",project/"Finance/.git",project/"Controller",project/"data",self.dir/"D/SECRET-backup/atlas/snapshots"): p.mkdir(parents=True)
        (project/"SECRET.db").write_text("x"); (project/"data/SECRET.sqlite").write_text("x"); (project/"data/SECRET.sqlite-wal").write_text("x")
        (project/".env").write_text("TOKEN=SECRET-token"); (self.dir/"D/SECRET-backup/atlas/config").write_text("x"); (self.dir/"D/SECRET-backup/atlas/snapshots/a").write_text("x")
        for name,text in (("git.exe",GIT),("docker.exe",DOCKER),("node.exe","#!/bin/sh\necho v24.1.0\n"),("python.exe",f'#!/bin/sh\nexec {shutil.which("python3")} "$@"\n')):
            f = self.dir/"bin"/name; f.write_text(text); f.chmod(0o755)
    def files(self): return {p.relative_to(self.dir).as_posix():(p.read_bytes(),p.stat().st_mtime_ns) for p in self.dir.rglob("*") if p.is_file() and "home" not in p.parts[:len(self.dir.parts)+1]}
    def run_plan(self,change="",code=None,report=None,**env):
        before = self.files(); home = self.dir/"home"; home.mkdir(exist_ok=True)
        r = subprocess.run([PWSH,"-NoProfile","-File",str(HERE/"pretend-windows.ps1"),"-Root",str(self.dir),"-Script",str(SCRIPT),"-Change",change,*(["-Report",str(report)] if report else [])],
            capture_output=True,text=True,timeout=100,env={"PATH":f"{self.dir/'bin'}:{os.environ['PATH']}","HOME":str(home),"POWERSHELL_TELEMETRY_OPTOUT":"1","NO_COLOR":"1",**env})
        if code is not None: self.assertEqual(r.returncode,code,r.stdout+r.stderr)
        self.assertNotIn("SECRET",r.stdout+r.stderr); self.assertNotIn(str(self.dir),r.stdout)
        if not report: self.assertEqual(self.files(),before,"The inventory changed a file")
        return r
    def test_a_ready_computer_and_a_private_report(self):
        report = self.dir/"C/report.json"
        found = json.loads(self.run_plan(code=0,report=report).stdout)
        self.assertEqual((found["ready"],found["stops"]),(True,[]))
        said = {c["id"]:c["reason"] for c in found["checks"]}
        self.assertIn("3 project folders found, 0 with unsaved Git changes, 2 without",said["projects"])
        self.assertIn("2 databases found near the top of those folders, 1 still",said["databases"])
        self.assertIn("The newest copy is 0 hours old",said["backup_age"]); self.assertIn("Tailscale is running",said["remote_access"])
        got = json.loads(report.read_text(encoding="utf-8"))["collected"]
        self.assertEqual({k:got["docker"]["containers"][0][k] for k in ("name","state","health","project","mount_count")},dict(name="/SECRET-container",state="running",health="not_configured",project="SECRET-project",mount_count=2))
        self.assertEqual((got["e_drive"]["health"],got["e_drive"]["disk_health"],got["errors"]),("Healthy","Healthy",[]))
        self.assertNotIn("SECRET-token",report.read_text(encoding="utf-8"))
        self.assertIn("already exists",self.run_plan(code=1,report=report).stderr)
    def test_a_report_inside_a_checkout_is_refused(self):
        where = self.dir/"C/repo/deep"; where.mkdir(parents=True); (self.dir/"C/repo/.git").mkdir()
        self.assertIn("outside any Git checkout",self.run_plan(code=1,report=where/"r.json").stderr); self.assertFalse((where/"r.json").exists())
    def test_each_problem_alone_blocks(self):
        for change,id,env in (("port","port",{}),("space","space",{}),("password","backup_password",{}),("backup","backup_folder",{}),("share","backup_share",{}),
                              ("e_drive","e_drive",{}),("e_read_only","e_drive",{}),("","checkout",{"DIRTY":"1"}),("","docker",{"ENGINE_OFF":"1"}),("","volumes",{"OLD_ATLAS":"1"})):
            with self.subTest(change or env):
                found = json.loads(self.run_plan(change,10,**env).stdout)
                self.assertIn(id,found["stops"]); self.assertLessEqual(set(found["stops"]),{id,"checkout_space"} if id=="space" else {id} if id!="docker" else {"docker","volumes"})
    def test_a_refused_folder_or_container_hides_nothing_else(self):
        (self.dir/"D/SECRET-refused").mkdir()
        found = json.loads(self.run_plan("refused",10).stdout); self.assertEqual(found["stops"],["backup_folder"])
        said = {c["id"]:c for c in found["checks"]}
        self.assertIn("3 project folders found",said["projects"]["reason"]); self.assertIn("administrator window",said["backup_folder"]["next"])
        found = json.loads(self.run_plan(code=0,NO_INSPECT="1").stdout)
        self.assertIn("1 readings failed",next(c["reason"] for c in found["checks"] if c["id"]=="unread"))
    def test_the_backup_drive_is_where_the_folder_really_is(self):
        for name in ("SECRET-backup","D-SECRET"): (self.dir/"E"/name).mkdir()
        (self.dir/"D/SECRET-link").symlink_to(self.dir/"E/SECRET-backup")
        for change in ("relative_e","dot_e","named_d_on_e","link_to_e"):
            with self.subTest(change):
                found = json.loads(self.run_plan(change,10).stdout); self.assertEqual(found["stops"],["backup_folder"])
                self.assertEqual(next(c["state"] for c in found["checks"] if c["id"]=="backup_folder"),"unknown" if change=="link_to_e" else "blocked")
        for change in ("relative_d","dot_d"):
            with self.subTest(change): self.assertEqual(json.loads(self.run_plan(change,0).stdout)["stops"],[])
    def test_without_docker_or_python(self):
        (self.dir/"bin/docker.exe").unlink()
        slim = self.dir/"slim"; slim.mkdir()
        for tool in ("sh","seq"): (slim/tool).symlink_to(shutil.which(tool))
        path = f"{self.dir/'bin'}:{slim}"
        found = json.loads(self.run_plan(code=10,PATH=path).stdout)
        self.assertEqual(found["first"],"docker"); self.assertLessEqual({"docker","compose","volumes"},set(found["stops"]))
        (self.dir/"bin/python.exe").write_text("#!/bin/sh\necho 'Python was not found; SECRET' >&2; exit 49\n")
        found = json.loads(self.run_plan(code=10,PATH=path).stdout)
        self.assertEqual((found["ready"],found["checks"][0]["id"]),(False,"python"))
    def test_both_scripts_parse_and_the_collector_has_no_errors(self):
        for f in (SCRIPT,COLLECTOR):
            r = subprocess.run([PWSH,"-NoProfile","-Command",f"$t=$null;$e=$null;[void][Management.Automation.Language.Parser]::ParseFile('{f}',[ref]$t,[ref]$e);$e.Count"],capture_output=True,text=True,timeout=60)
            self.assertEqual(r.stdout.strip(),"0")

if __name__=="__main__": unittest.main()
