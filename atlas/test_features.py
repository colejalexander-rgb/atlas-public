"""DASH-01. The development history: shown truthfully, removable, and kept apart from everything else."""
import json, os, sqlite3, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from api_case import ApiCase
import storage, features, recovery

HERE = Path(__file__).resolve().parent

class View(ApiCase):
    """DASH-2 and DASH-3."""
    def setUp(self):
        super().setUp(); self.scoped("phone","read"); self.scoped("robot","worker"); self.ok("owner","features/sample")
        self.f = self.get("phone","features")["features"][0]
    def test_shows_what_was_agreed_and_what_is_proven(self):
        f = self.f
        for key in ("title","request","scope","exclusions","spec","baseline","branch","pr","author","commit","rollback_plan","demo","handoff","next"): self.assertTrue(f[key],key)
        self.assertEqual((f["version"],f["stage"],len(f["criteria"])),(1,"in progress",5))
        c = {x["id"]:x for x in f["criteria"]}
        self.assertTrue(c["JOB-2"]["counts"] and c["JOB-2"]["result"]["actual"]!=c["JOB-2"]["expected"]); self.assertEqual((c["JOB-4"]["result"],c["JOB-4"]["counts"]),(None,False))
        self.assertEqual({b["name"]:b["who"] for b in f["blockers"]},{"independent review":"reviewer","JOB-4":"implementer","JOB-5":"implementer","owner decision":"owner"})
        self.assertEqual((f["owner"],f["deployment"],f["rollback"]),(None,None,None)); self.assertIn("deployment",f["release_blockers"])
    def test_keeps_failed_attempts_and_unknown_cost(self):
        self.assertEqual([a["outcome"] for a in self.f["attempts"]],["failed","passed"])
        u = self.f["usage"]; self.assertEqual((u["simulated_attempts"],u["fresh_tokens"],u["estimate_cents"],u["observed_cost_cents"]),(2,None,None,None))
    def test_only_a_reader_sees_it_and_only_the_owner_adds_the_sample(self):
        self.get("robot","features",403); self.assertEqual(self.http.get("/v1/features").status_code,401)
        self.refused(403,"phone","features/sample"); self.refused(409,"owner","features/sample")
    def test_the_sample_matches_the_frozen_spec(self):
        spec = HERE.parent/"process/specs/JOB-02.md"
        if not spec.is_file(): self.skipTest("The spec is not part of the image")
        sys.path.insert(0,str(HERE.parent/"process")); import check
        base,_,ids = check.SPECS["process/specs/JOB-02.md"]
        self.assertEqual((self.f["baseline"],{c["id"] for c in self.f["criteria"]}),(base,ids))
    def test_a_private_doc_is_refused_however_its_address_is_written(self):
        for host in ("docs.google.com","docs.google.com:443","docs.google.com.","docs.google.com.:443","DOCS.Google.com:443","drive.google.com:443","sheets.google.com","drive.usercontent.google.com","doc-0-x.googleusercontent.com",
                     "docs.google.com:","docs.google.com\\x","docs%2egoogle.com","docs\u3002google.com","\uff44ocs.google.com","docs.google.com:443:443"):
            self.assertFalse(features.evidence(f"https://{host}/document/d/x/edit"),host)
    def test_evidence_that_can_count(self):
        for ok in ("SPEC.md","process/specs/JOB-02.md","https://github.com/colejalexander-rgb/Atlas/pull/21","https://github.com:443/a/b","https://notdocs.google.com.example.org/x"): self.assertTrue(features.evidence(ok),ok)
        for bad in ("","trust me","../outside","/etc/hosts","a/../b","http://example.com/x","https://docs.google.com/document/d/x/edit","https://user:pw@example.com/x","https://example.com/x?token=1","https://example.com","javascript:alert(1)",None,["SPEC.md"]): self.assertFalse(features.evidence(bad),bad)

A,B = "a"*40,"b"*40
class Steps(ApiCase):
    """DASH-4 and DASH-5, through the API only."""
    def setUp(self):
        super().setUp()
        for name,*scopes in (("claude","read","task"),("chatgpt","read","review"),("phone","read")): self.scoped(name,*scopes)
        self.agreed = dict(title="Follow-ups",request="Issue 17",scope="Split the list",exclusions="Live data",spec="process/specs/JOB-02.md",baseline="ebaecbf3a576",
            criteria=features.JOB02["criteria"],tasks=["t"],rollback_plan="Revert")
        self.ok("owner","features",id="F",revision=1,**self.agreed)
    def f(self,who="phone"): return next(f for f in self.get(who,"features")["features"] if f["id"]=="F")
    def do(self,who,step,code=200,**body):
        r = self.post(who,"features/F/"+step,**{"revision":self.f()["revision"],**({} if step in ("agree","deviation") else dict(commit=A)),**body})
        self.assertEqual(r.status_code,code,r.text); return r.json()
    def check(self,k,**over): return self.do("claude","check",**{**dict(criterion=k,status="pass",actual="as expected",evidence="SPEC.md",environment="simulation"),**over})
    def supply(self,commit=A):
        self.do("claude","commit",commit=commit)
        for k in self.agreed["criteria"]: self.check(k,commit=commit)
        self.do("claude","demo",evidence="atlas/smoke_features.py",commit=commit); self.do("claude","handoff",note="Claude-Handoff-12",commit=commit)
    def finish(self,commit=A):
        self.do("chatgpt","review",approved=True,evidence="SPEC.md",commit=commit); self.do("owner","decide",decision="accepted",source="demo",commit=commit)
    def blocked(self,name):
        said = self.do("claude","complete",409)["detail"]; self.assertIn("Not complete",said); self.assertIn(name,[b["name"] for b in self.f()["blockers"]]); return said

    def test_from_blocked_to_complete(self):
        self.do("claude","commit"); self.assertEqual(self.f()["stage"],"in progress"); said = self.blocked("JOB-1")
        for text in ("JOB-5 has no result yet","No independent review yet","The owner has not accepted this commit","No handoff is recorded"): self.assertIn(text,said)
        for k in self.agreed["criteria"]: self.check(k)
        self.do("claude","demo",evidence="SPEC.md"); self.do("claude","handoff",note="Claude-Handoff-12"); self.assertEqual(self.f()["stage"],"waiting for review")
        self.assertIn("No independent review yet",self.do("owner","decide",409,decision="accepted",source="demo")["detail"])
        self.do("chatgpt","review",approved=True,evidence="SPEC.md"); self.assertEqual(self.f()["stage"],"waiting for the owner"); self.blocked("owner decision")
        self.do("owner","decide",decision="accepted",source="demo"); self.assertEqual(self.f()["stage"],"accepted")
        self.do("claude","complete"); f = self.f(); self.assertEqual((f["stage"],f["blockers"],f["deployment"]),("complete",[],None)); self.assertIn("deployment",f["release_blockers"])
        self.do("claude","complete",409)
    def test_a_new_commit_reopens_everything_and_keeps_the_history(self):
        self.supply(); self.finish(); self.do("claude","complete"); before = self.f()["history"]
        self.do("claude","commit",commit=B); f = self.f()
        self.assertEqual((f["stage"],{b["name"] for b in f["blockers"]}),("reopened",{*self.agreed["criteria"],"independent review","owner decision"})); self.assertEqual(f["history"][:len(before)],before)
        self.do("claude","complete",409,commit=B); self.do("claude","complete",409,commit=A); self.supply_again(B); self.finish(B); self.assertEqual(self.f()["stage"],"accepted")
    def test_going_back_to_an_earlier_commit_revives_nothing(self):
        self.supply(); self.do("claude","deviation",reason="One width was not checked",evidence="SPEC.md"); self.do("owner","settle",number=1); self.finish(); self.do("claude","complete")
        gaps = {*self.agreed["criteria"],"independent review","owner decision","unresolved deviations"}; before = self.f()["history"]
        self.do("claude","commit",commit=B); self.do("claude","commit",commit=A); f = self.f()
        self.assertEqual((f["stage"],f["commit"],{b["name"] for b in f["blockers"]},f["owner"]["counts"]),("reopened",A,gaps,False)); self.assertEqual(f["history"][:len(before)],before)
        self.assertFalse(any(c["counts"] for c in f["criteria"])); said = self.blocked("owner decision")
        for text in ("JOB-1 has a result from before this commit was recorded again","The review was made before this commit was recorded again"): self.assertIn(text,said)
        self.do("owner","decide",409,decision="accepted",source="x")
        # Each one must be given again, and an old one never fills in for it.
        self.supply_again(A); self.assertEqual({b["name"] for b in self.f()["blockers"]},gaps-set(self.agreed["criteria"])); self.do("owner","settle",number=1)
        self.do("chatgpt","review",approved=True,evidence="SPEC.md"); self.blocked("owner decision")
        self.do("owner","decide",decision="accepted",source="demo"); self.assertEqual(self.f()["stage"],"accepted"); self.do("claude","complete"); self.assertEqual(self.f()["stage"],"complete")
    def supply_again(self,commit):
        for k in self.agreed["criteria"]: self.check(k,commit=commit)
    def test_each_gap_alone_blocks_completion(self):
        self.supply(); self.finish()
        for over in (dict(status="failed"),dict(status="skipped")):
            self.check("JOB-3",**over); self.blocked("JOB-3"); self.do("owner","decide",409,decision="accepted",source="x"); self.check("JOB-3")
        self.do("claude","deviation",reason="One width was not checked",evidence="SPEC.md"); self.blocked("unresolved deviations")
        self.do("claude","settle",403,number=1); self.do("owner","settle",404,number=2); self.do("owner","settle",number=1)
        self.do("chatgpt","review",approved=False,evidence="SPEC.md"); self.assertIn("asked for changes",self.blocked("independent review")); self.do("chatgpt","review",approved=True,evidence="SPEC.md")
        self.do("owner","decide",decision="rejected",source="demo"); self.blocked("owner decision"); self.do("owner","decide",decision="accepted",source="demo"); self.do("claude","complete")
    def test_changed_criteria_start_the_evidence_again(self):
        self.supply(); self.finish(); new = dict(self.agreed,criteria={"JOB-1":"Something else","JOB-9":"New"})
        self.do("claude","agree",403,reason="x",**new); self.do("owner","agree",422,**new); self.do("owner","agree",reason="Cole asked",**new); f = self.f()
        self.assertEqual((f["version"],{b["name"] for b in f["blockers"]}),(2,{"JOB-1","JOB-9","independent review","owner decision"})); self.do("claude","check",409,criterion="JOB-2",status="pass",actual="x",evidence="SPEC.md",environment="simulation")
    def test_the_credential_decides_who_acts(self):
        self.supply()
        for who,code in (("claude",403),("phone",403),("owner",403)): self.do(who,"review",code,approved=True,evidence="SPEC.md")
        self.do("chatgpt","check",403,criterion="JOB-1",status="pass",actual="x",evidence="SPEC.md",environment="simulation"); self.do("chatgpt","decide",403,decision="accepted",source="x")
        self.do("claude","review",422,approved=True,evidence="SPEC.md",by="chatgpt"); self.finish()
        f = self.f(); self.assertEqual((f["author"],f["review"]["by"]),("claude","chatgpt"))
        # An old identity that once held both jobs is still told apart by what it did.
        self.sql("UPDATE identities SET scope='read,review,task' WHERE name='claude'"); self.assertIn("cannot review",self.do("claude","review",403,approved=True,evidence="SPEC.md")["detail"])
    def test_stale_repeated_and_private_input(self):
        rev = self.f()["revision"]; body = dict(revision=rev,commit=A)
        first = self.post("claude","features/F/commit",rid="same",**body); self.assertEqual(first.json(),self.post("claude","features/F/commit",rid="same",**body).json())
        self.assertIn("changed",self.refused(409,"claude","features/F/commit",revision=rev,commit=B)); self.assertEqual(len(self.f()["history"]),2)
        good = dict(criterion="JOB-1",status="pass",actual="x",evidence="SPEC.md",environment="simulation")
        for bad in (dict(evidence="trust me"),dict(evidence="https://docs.google.com/document/d/x/edit"),dict(evidence="https://docs.google.com:443/document/d/x/edit"),dict(actual="token=abcdef1234567"),dict(evidence="https://script.google.com/d/x/edit"),dict(commit="aaaaaaaaaaaa")): self.do("claude","check",422,**{**good,**bad})
        self.do("claude","check",409,**{**good,"commit":B}); self.assertIn("simulation",self.do("claude","check",409,**{**good,"environment":"live"})["detail"]); self.refused(404,"claude","features/none/commit",revision=1,commit=A)
        self.refused(422,"owner","features",id="G",revision=1,**{**self.agreed,"criteria":{"Zq3vLx8-Kp0TnR5_yWb7JdG2sHc9MfQ4uXe1AoN6iVk":"A made-up token as a name"}})
        self.refused(403,"claude","features",id="G",revision=1,**self.agreed); self.refused(409,"owner","features",id="F",revision=1,**self.agreed)
    def test_stopping_work_stops_steps(self):
        self.ok("owner","controls/stop"); self.refused(403,"claude","features/F/commit",revision=1,commit=A)
    def test_same_answer_as_the_command_line(self):
        """Every state on the way gives the same blockers as process/check.py for the same record."""
        folder = HERE.parent/"process"
        if not (folder/"check.py").is_file(): self.skipTest("process is not part of the image")
        sys.path.insert(0,str(folder)); import check
        steps = [lambda: self.do("claude","commit"),*[lambda k=k: self.check(k,evidence="process/check.py") for k in self.agreed["criteria"]],lambda: self.check("JOB-2",status="failed",evidence="process/check.py"),lambda: self.check("JOB-2",evidence="process/check.py"),lambda: self.do("claude","demo",evidence="process/check.py"),
            lambda: self.do("claude","deviation",reason="x",evidence="process/check.py"),lambda: self.do("claude","handoff",note="N"),lambda: self.do("chatgpt","review",approved=False,evidence="process/check.py"),lambda: self.do("chatgpt","review",approved=True,evidence="process/check.py"),
            lambda: self.do("owner","settle",number=1),lambda: self.do("owner","decide",decision="accepted",source="x"),lambda: self.do("claude","complete"),lambda: self.do("claude","commit",commit=B),lambda: self.do("claude","commit"),lambda: self.do("claude","commit",commit=B)]
        seen = set()
        for work in steps:
            work()
            with storage.db(False) as c: r = features.record(features.events(c,"F"))
            for release in (False,True): self.assertEqual(features.judge(r,release),check.blockers(r,r["commit"],release))
            seen.add(tuple(features.judge(r)))
        self.assertIn((),seen); self.assertGreater(len(seen),9)
        # The one difference: only the command line has a checkout, so only it notices that a named file is missing.
        self.check("JOB-1",commit=B); self.check("JOB-1",commit=B,evidence="no/such/file.py")
        with storage.db(False) as c: r = features.record(features.events(c,"F"))
        self.assertNotIn("JOB-1",features.judge(r)); self.assertIn("JOB-1",check.blockers(r,B))

class Walkthrough(ApiCase):
    """ORB-12. The made-up feature goes through the same rules as a real one."""
    def feature(self): return next(f for f in self.get("owner","features")["features"] if f["id"]=="recipe-filters")
    def tasks(self): return {t["id"]:t for t in self.get("owner","overview")["tasks"]}
    def press(self,step="approve",code=200): r = self.post("owner","features/walkthrough",step=step); self.assertEqual(r.status_code,code,r.text); return r.json()
    def test_from_the_plan_to_a_decision_and_back(self):
        self.scoped("phone","read"); self.refused(403,"phone","features/walkthrough",step="start"); self.assertEqual(self.press("start")["did"],"start"); f = self.feature(); self.assertTrue(f["simulated"])
        self.assertEqual([(x["id"],x["counts"]) for x in f["criteria"]],[("RF-1",True),("RF-2",True),("RF-3",False)]); t = self.tasks(); self.assertEqual({k:v["status"] for k,v in t.items() if k.startswith("recipe")},{"recipe-plan":"accepted","recipe-names":"accepted","recipe-list":"failed","recipe-photos":"running"})
        self.assertTrue(all(i["current"] for x in t.values() for i in x["inputs"])); self.assertEqual(len(t["recipe-list"]["inputs"]),2)
        self.assertEqual([e["about"] for e in f["history"] if e.get("status")=="failed"],["RF-3"]); self.assertEqual(next(e["actual"] for e in f["history"] if e.get("status")=="failed"),"An empty page without a word")
        self.press("approve",409); self.press("correct"); f = self.feature(); self.assertEqual((f["stage"],[b["name"] for b in f["blockers"]]),("waiting for review",["independent review","owner decision"])); self.press(); self.assertEqual(self.feature()["stage"],"waiting for the owner"); self.press(code=409)
        self.ok("owner","features/recipe-filters/decide",revision=f["revision"]+1,commit=f["commit"],decision="accepted",source="Test"); f = self.feature(); self.assertEqual((f["stage"],f["deployment"],f["outdated"]),("accepted",None,[])); self.press(code=409)
        # An accepted result it rests on is opened again: nothing after it is current, and nothing is completed on it.
        self.ok("owner","tasks/recipe-plan/reopen",revision=self.tasks()["recipe-plan"]["revision"]); f = self.feature(); self.assertEqual((f["stage"],f["outdated"]),("reopened",["recipe-list"])); self.assertIn("opened again",f["next"])
        self.refused(409,"owner","features/recipe-filters/complete",revision=f["revision"],commit=f["commit"]); self.press(code=409)
        # A new try does not bring the old proof back, whether it runs, fails or passes. Only a new commit starts again.
        for id in ("recipe-plan","recipe-names"): self.redo(id); self.ok("owner",f"tasks/{id}/accept",revision=self.tasks()[id]["revision"])
        self.assertEqual(self.feature()["outdated"],["recipe-list"]); self.ok("owner","tasks/recipe-list/limits",revision=self.tasks()["recipe-list"]["revision"],max_attempts=9)
        for outcome in ("failed","passed"): self.redo("recipe-list",outcome); f = self.feature(); self.assertEqual((f["stage"],f["outdated"]),("reopened",["recipe-list"]),outcome); self.refused(409,"owner","features/recipe-filters/complete",revision=f["revision"],commit=f["commit"])
        self.scoped("maker","task"); self.ok("maker","features/recipe-filters/commit",revision=f["revision"],commit="c3"*20); f = self.feature(); self.assertEqual((f["outdated"],[x["counts"] for x in f["criteria"]]),([],[False]*3))
    def redo(self,id,outcome="passed"): self.clock += 3600; self.ok("owner",f"tasks/{id}/attempt",revision=self.tasks()[id]["revision"],provider="claude",outcome=outcome,evidence="Made again",command="sample")
    def test_the_job_that_made_the_commit_is_opened_again(self):
        """Its own reopening counts, not only that of an input, and a branch of its own does not."""
        self.press("start"); self.press("correct"); self.press("approve"); self.ok("owner","tasks/recipe-list/accept",revision=self.tasks()["recipe-list"]["revision"]); self.assertEqual(self.feature()["outdated"],[])
        self.ok("owner","tasks/recipe-photos/cancel",revision=self.tasks()["recipe-photos"]["revision"]); self.assertEqual((self.feature()["outdated"],self.feature()["stage"]),([],"waiting for the owner"))
        self.ok("owner","tasks/recipe-list/reopen",revision=self.tasks()["recipe-list"]["revision"]); f = self.feature(); self.assertEqual((f["outdated"],f["stage"]),(["recipe-list"],"in progress")); self.refused(409,"owner","features/recipe-filters/decide",revision=f["revision"],commit=f["commit"],decision="accepted",source="Test")
    def test_the_running_job_ends_by_itself(self):
        self.press("start"); self.clock += 901; self.assertTrue(self.get("owner","overview")["pool"]["leases"][0]["expired"])
    def test_an_installed_copy_has_none(self):
        with patch.dict(os.environ,ATLAS_PRACTICE="off"): self.press(code=409)
        self.assertEqual(self.get("owner","features")["features"],[])

class Standing(ApiCase):
    """Whether the proof and approvals of a commit still stand, by what became of the jobs behind it."""
    def setUp(self):
        super().setUp(); self.scoped("claude","task"); self.scoped("chatgpt","review")
        for id in ("a","b"): self.ok("owner","tasks",id=id,title=id)
    def f(self): return self.get("owner","features")["features"][0]
    def do(self,who,step,**body): f = self.f(); return self.ok(who,"features/F/"+step,**{"revision":f["revision"],"commit":f["commit"],**body})
    def job(self,id,step,**body): return self.ok("owner",f"tasks/{id}/{step}",revision=next(t for t in self.get("owner","overview")["tasks"] if t["id"]==id)["revision"],**body)
    def tried(self,id,commit=None,outcome="passed"): self.clock += 3600; self.job(id,"attempt",provider="claude",outcome=outcome,evidence="Tried",command="sample",**(dict(commit=commit) if commit else {}))
    def accepted(self,commit,tasks=("a",),first=None,late=False):
        """A feature the owner accepted for this commit, whose jobs are accepted too."""
        self.ok("owner","features",id="F",revision=1,title="F",request="r",scope="s",exclusions="e",spec="process/specs/X.md",baseline="0"*40,criteria={"C":"c"},tasks=list(tasks),rollback_plan="Revert")
        if first: self.do("claude","commit",commit=first)
        self.clock += 1; self.do("claude","commit",commit=commit); self.do("claude","check",criterion="C",status="pass",actual="ok",evidence="SPEC.md",environment="simulation"); self.do("claude","demo",evidence="SPEC.md"); self.do("claude","handoff",note="H"); self.do("chatgpt","review",approved=True,evidence="SPEC.md")
        if late: self.tried("a")      # the job passes only after the commit was recorded
        for t in tasks: self.job(t,"accept")
        self.do("owner","decide",decision="accepted",source="Test"); self.stands(True)
    def stands(self,yes,which=("a",)):
        f = self.f(); self.assertEqual((f["stage"],f["outdated"]),("accepted",[]) if yes else ("reopened",list(which)))
        if not yes: self.refused(409,"claude","features/F/complete",revision=f["revision"],commit=f["commit"])
    def test_a_failed_try_on_the_same_commit_does_not_bring_it_back_and_a_passed_one_does(self):
        self.tried("a",A); self.accepted(A); self.job("a","reopen"); self.stands(False); self.tried("a",A,"failed"); self.stands(False); self.tried("a",A); self.stands(True)
    def test_a_short_commit_names_its_maker(self): self.tried("a",A[:12]); self.accepted(A); self.job("a","reopen"); self.tried("a","d"*12); self.stands(False)
    def test_without_a_maker_a_later_pass_is_no_proof(self): self.tried("a"); self.accepted(A); self.job("a","reopen"); self.stands(False); self.tried("a"); self.stands(False); self.do("claude","commit",commit=B); self.assertEqual(self.f()["outdated"],[])
    def test_a_retry_never_vouches_for_itself(self):
        self.accepted(A,first=B,late=True); self.job("a","reopen"); self.stands(False); self.tried("a"); self.stands(False); self.job("a","accept"); self.stands(False); self.job("a","reopen"); self.tried("a",A); self.stands(True)
    def test_taking_the_result_back_for_good_counts(self): self.tried("a",A); self.accepted(A); self.job("a","reopen"); self.job("a","cancel"); self.stands(False); self.do("claude","commit",commit=B); self.assertEqual(self.f()["outdated"],[])
    def test_the_maker_of_an_earlier_commit_counts_and_a_side_branch_does_not(self):
        self.tried("a",B); self.tried("b",A); self.accepted(A,("a","b"),first=B); self.job("a","reopen"); self.stands(False); self.tried("a"); self.stands(False); self.do("claude","commit",commit="c"*40); self.assertEqual(self.f()["outdated"],[],"a new commit settles it, also when the try named none")
    def test_a_side_branch_leaves_it_alone(self): self.tried("a",A); self.tried("b"); self.accepted(A,("a","b")); self.job("b","reopen"); self.stands(True)

class Schema(ApiCase):
    """DASH-1, on a database written by PR 1."""
    def setUp(self):
        super().setUp(); from old_database import SQL
        with sqlite3.connect(self.path) as c: c.executescript(SQL)
        c.close(); self.before = self.dump(); storage._initialized = None
    def dump(self,path=None):
        c = sqlite3.connect(path or self.path)
        try: return {t:c.execute(f"SELECT * FROM {t} ORDER BY 1").fetchall() for t, in c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        finally: c.close()
    def tool(self,*args): return subprocess.run([sys.executable,"-W","ignore",str(HERE/"features.py"),*map(str,args)],capture_output=True,text=True)
    def test_upgrade_restart_and_removal_lose_nothing(self):
        old = Path(self.path+".before"); old.write_bytes(Path(self.path).read_bytes())
        self.assertEqual([(a["task"],a["number"]) for a in self.get("owner","overview")["attempts"]],[("done",1),("done",2),("leased",1)])
        self.ok("owner","features/sample"); storage._initialized = None; seen = self.get("owner","features"); self.assertEqual(len(seen["features"][0]["history"]),7)
        with_it = self.dump(); saved = Path(self.path+".json")
        r = self.tool("remove",self.path,saved); self.assertEqual(r.returncode,0,r.stderr); self.assertEqual(len(json.loads(saved.read_text())["events"]),7)
        after = self.dump(); self.assertEqual(set(with_it)-set(after),{"features","feature_events"})
        for t in set(after)-{"schema_parts"}: self.assertEqual(after[t],with_it[t],t)
        for t,rows in self.before.items():
            now = [tuple(x)[:len(rows[0])] for x in after[t]] if rows else after[t]
            if t in ("identities","tasks","attempts","project_history","request_log"): self.assertLessEqual(set(rows),set(now),t)
        self.assertEqual(self.dump(old),self.before,"The copy made before the upgrade is as it was")
        os.environ["ATLAS_DB"] = str(old); storage._initialized = None; self.assertEqual(self.get("owner","overview")["accepted"],1)
    def test_removal_never_replaces_a_file(self):
        self.ok("owner","features/sample"); saved = Path(self.path+".json"); saved.write_text("keep")
        before = self.dump(); r = self.tool("remove",self.path,saved); self.assertNotEqual(r.returncode,0); self.assertEqual((saved.read_text(),self.dump()),("keep",before))
        self.assertNotEqual(self.tool("remove",self.path+".missing",self.path+".b").returncode,0); self.assertFalse(Path(self.path+".missing").exists())
    def test_a_running_server_says_so_after_removal(self):
        self.ok("owner","features/sample"); r = self.tool("remove",self.path,self.path+".json"); self.assertEqual(r.returncode,0,r.stderr)
        self.assertIn("Restart",self.get("owner","features",409)["detail"]); self.get("owner","overview")
    def test_another_version_is_refused_and_the_rest_works(self):
        self.get("owner","features")
        with sqlite3.connect(self.path) as c: c.execute("UPDATE schema_parts SET version=2 WHERE name='features'")
        c.close(); self.assertIn("another version",self.get("owner","features",409)["detail"]); self.get("owner","overview")
    def test_a_recovery_copy_keeps_the_history(self):
        self.ok("owner","features/sample"); recovery.check(self.path,self.path+".copy"); self.assertEqual(self.dump(self.path+".copy")["feature_events"],self.dump()["feature_events"])

if __name__=="__main__": unittest.main()
