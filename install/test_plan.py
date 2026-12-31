"""INSTALL-1 to INSTALL-3 for the plan itself: one reason per problem, nothing private, and unknown is never ready."""
import copy, json, subprocess, sys, unittest
from pathlib import Path
import plan as p

HERE = Path(__file__).resolve().parent
GOOD = json.loads((HERE/"sample-facts.json").read_text(encoding="utf-8"))

def changed(*steps):
    """The sample facts with (path, value) changes. A value of None removes that reading."""
    f = copy.deepcopy(GOOD)
    for path,value in steps:
        *up,last = path.split("."); here = f
        for k in up: here = here[k]
        here[last] = value
    return p.plan(f)
def stops(*steps): return changed(*steps)["stops"]

class Plan(unittest.TestCase):
    def test_the_sample_is_ready_and_ordered(self):
        found = p.plan(GOOD)
        self.assertEqual((found["ready"],found["first"],found["after"]),(True,None,"Follow HOST.md section 3."))
        self.assertEqual([c["id"] for c in found["checks"]][:6],["git","python","node","checkout","docker","compose"])
        self.assertEqual(len({c["id"] for c in found["checks"]}),len(found["checks"])); self.assertTrue(found["cannot_know"])
    def test_each_problem_alone_blocks_with_its_own_reason(self):
        none,seen = dict(present=False,version=None),{}
        for id,*steps in (("docker",("tools.docker",none)),("port",("listening.ports",[80,8876])),("space",("storage",[dict(letter="C",free_bytes=19*p.GB,health="Healthy"),GOOD["storage"][1]])),
            ("e_drive",("owner.e_drive","Undecided")),("e_drive",("collected.e_drive.disk_health","Unhealthy")),("e_drive",("collected.e_drive.disk_read_only",True)),("checkout",("checkout.dirty_entries",3)),
            ("backup_password",("owner.backup_password_saved",False)),("backup_folder",("backup",dict(status="missing"))),("backup_folder",("backup",dict(status="not_given"))),("python",("tools.python",dict(present=True,version="3.11.9"))),
            ("git",("tools.git",none)),("node",("tools.node",none)),("compose",("tools.compose",none)),("backup_age",("backup.newest_copy_hours",48.5)),
            ("backup_share",("share.only_backup_account",False)),("backup_share",("share.other_open_shares",2)),("volumes",("docker_volumes.names",["x","atlas-sandbox_state"]))):
            with self.subTest(steps):
                found = changed(*steps); self.assertEqual(found["stops"],[id]); self.assertFalse(found["ready"])
                c = next(c for c in found["checks"] if c["id"]==id); self.assertTrue(c["reason"] and c["next"]); self.assertEqual(seen.setdefault(c["reason"],id),id,"Two problems share one reason")
    def test_unknown_is_never_ready(self):
        for key in GOOD:
            if key in ("schema","role","errors","databases"): continue
            with self.subTest(key): self.assertTrue([c for c in changed((key,None))["checks"] if c["state"] in ("unknown","blocked")])
            # Who can open the share needs an administrator, and only matters for a Linux host. It is shown as unknown.
            if key!="share": self.assertFalse(changed((key,None))["ready"])
        self.assertFalse(p.plan({})["ready"])
        for junk in (True,-1,"many",[]): self.assertIn("checkout",stops(("checkout.dirty_entries",junk)))
        self.assertIn("backup_folder",stops(("backup.drive","E"),("owner.e_drive","NotUsed")))
        for drive in (None,"","\\",".","B",":","DE",3): self.assertEqual(stops(("backup.drive",drive)),["backup_folder"],drive)
        self.assertEqual(stops(("collected.e_drive",None),("owner.e_drive","NotUsed")),[])
    def test_nothing_private_is_repeated(self):
        def spoil(x): return {k:spoil(v) for k,v in x.items()} if isinstance(x,dict) else [spoil(v) for v in x]+["SECRET"] if isinstance(x,list) else "SECRET-"+x if isinstance(x,str) else x
        full = copy.deepcopy(GOOD); full["collected"].update(spoil(full["collected"])); full["share"]["accounts"] = ["SECRET\\x"]; full["checkout"]["branch"] = "SECRET"
        for facts in (full,spoil(GOOD),GOOD):
            text = json.dumps(p.plan(facts)); self.assertNotIn("SECRET",text); self.assertNotIn("example-app",text); self.assertNotIn("D:\\",text)
    def test_the_retired_controller_and_edited_projects_are_only_reported(self):
        said = {c["id"]:c for c in p.plan(GOOD)["checks"]}
        self.assertIn("do not reuse",said["controller"]["next"]); self.assertEqual(said["controller"]["state"],"note")
        self.assertIn("2 project folders found, 1 with unsaved Git changes",said["projects"]["reason"])
    def test_apps_missing_from_the_backup(self):
        self.assertEqual(p.coverage(dict(include=dict(homeassistant="/x")),["homeassistant","jellyfin"]),["jellyfin"])
        self.assertEqual(p.coverage({},["a"]),["a"])
    def test_command_exit_codes(self):
        def run(text): return subprocess.run([sys.executable,"-I","-B",str(HERE/"plan.py"),"-"],input=text,capture_output=True)
        self.assertEqual(run(b"\xef\xbb\xbf"+json.dumps(GOOD).encode()).returncode,0)
        self.assertEqual(run(json.dumps(dict(GOOD,tools={})).encode()).returncode,10)
        for bad in (b"",b"{",b"[]",b'{"schema":2}'):
            r = run(bad); self.assertEqual((r.returncode,r.stdout),(1,b"")); self.assertNotIn(b"Traceback",r.stderr)
    def test_the_readme_shows_the_real_sample_plan(self):
        self.assertEqual(json.loads((HERE/"sample-plan.json").read_text(encoding="utf-8")),changed(("tools.docker",dict(present=False,version=None)),("collected.docker",dict(status="not_run",containers=[])),
            ("tools.compose",dict(present=False,version=None)),("docker_volumes",dict(status="not_run")),("owner",dict(backup_password_saved=False,e_drive="Undecided")),("backup",dict(status="not_given")),("share",dict(status="missing"))))
        text = (HERE.parent/"docs/ai/setup/install.md").read_text(encoding="utf-8")
        for line in ("| 0 | ","| 10 | ","| 1 | ",'"stops": '+json.dumps(json.loads((HERE/"sample-plan.json").read_text(encoding="utf-8"))["stops"])): self.assertIn(line,text)

if __name__=="__main__": unittest.main()
