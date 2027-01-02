"""QUEUE-1 to QUEUE-4. One message becomes tickets, and one at a time writes. Every record is made up, the model and the tracker are stand-ins
and the repository is a throwaway one. With ATLAS_TRIAL_OUT set, the last test writes its boards there as one page."""
import ast, json, os, shutil, subprocess, sys, tempfile, unittest
from html import escape
from pathlib import Path
from unittest.mock import patch
from api_case import ApiCase
import core, intake

REPO = "made-up-project"
OUT = os.environ.get("ATLAS_TRIAL_OUT")      # read now, as each test starts with a clean environment
MESSAGE = "Going back loses my place, and I want the keyboard\nEvery time I open a recipe and go back, I lose my filters, my place and the one I picked. I also want to move through the list with the keyboard. zqprivate"
def issue(title,*checks): return dict(title=title,notice=f"{title}.",today="It is lost.",checks=list(checks) or ["It stays","It stays after a reload"],unchanged="The list and its order.",size="small")
ANSWER = dict(issues=[issue("Keep the filters"),issue("Keep the place"),issue("Keep the picked recipe"),issue("Move with the keyboard")],
    groups=[dict(title="Restore the list",issues=[1,2,3]),dict(title="Keyboard",issues=[4],after=[1])])

class Model:
    """The stand-in. It counts how often it is asked, which is what waiting must not do."""
    def __init__(self): self.calls = 0
    def ask(self,what): self.calls += 1; return json.dumps(what)
class Tracker:
    """A pretend issue list. It can keep a post and lose the answer."""
    def __init__(self,lose=None): self.posts,self.lose = [],lose
    def find(self,repo,line): return next((f"issue-{n}" for n,(r,_,b) in enumerate(self.posts,1) if r==repo and line in b.split("\n")),None)
    def post(self,repo,title,body):
        self.posts.append((repo,title,body))
        if len(self.posts)==self.lose: raise TimeoutError
        return f"issue-{len(self.posts)}"

class Case(ApiCase):
    def setUp(self):
        super().setUp(); d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.dir = Path(d.name)
        words = self.dir/"words"; words.write_text("zebracorp\n"); p = patch.dict(os.environ,ATLAS_PRIVATE_WORDS=str(words)); p.start(); self.addCleanup(p.stop)
        self.model = Model()
        for name,scope in (("ann","worker"),("ben","worker"),("rev","review")): self.scoped(name,scope)
        self.ok("owner","pool",revision=1,slots=3,heavy=3)      # room for two workers, so that only the ticket's place holds one back
        self.do(intake.trial_tables)
    def do(self,fn,*args,**more):
        with core.store() as c: return fn(c,*args,**more)
    def no(self,code,why,fn,*args,**more):
        with self.assertRaises(Exception) as e: self.do(fn,*args,**more)
        self.assertEqual(code,e.exception.status_code,e.exception.detail); self.assertIn(why,e.exception.detail)
    def board(self): return {r["ticket"]:r for r in self.do(intake.board,REPO)}
    def row(self,ticket): r = self.board()[ticket]; return r["phase"],r["activity"],r["why"]
    def split(self):
        top = self.do(intake.receive,REPO,MESSAGE); return (top,*self.do(intake.draft,top,self.model.ask(ANSWER)))
    def planned(self,ticket,files,base="0"*40,text="Keep it in the address."):
        s = self.do(intake.open_session,ticket,"recipes"); n = self.do(intake.write_plan,s,ticket,text,files,base); self.do(intake.approve_plan,ticket,n); self.do(intake.approve_build,ticket,n); return s

class Intake(Case):
    def test_the_message_is_kept_before_any_model(self):   # QUEUE-1
        top = self.do(intake.receive,REPO,MESSAGE); self.assertEqual(0,self.model.calls); self.assertEqual([(top,MESSAGE)],self.sql("SELECT ticket,message FROM intake"))
        self.assertEqual(("Planning","Queued","No plan yet"),self.row(top))
    def test_four_drafts_in_two_ordered_tickets(self):   # QUEUE-1
        top,one,two = self.split(); self.assertEqual(1,self.model.calls); self.assertEqual("Split",self.row(top)[0]); self.no(409,"only records",intake.open_session,top,"recipes")
        self.assertEqual([(two,one)],self.sql("SELECT ticket,needs FROM intake_after")); self.assertEqual([(one,3),(two,1)],self.sql("SELECT ticket,count(*) FROM intake_issues GROUP BY ticket"))
        self.no(409,"only records",intake.draft,top,json.dumps(ANSWER)); self.no(409,"drafted already",intake.draft,one,json.dumps(ANSWER))
        shown = self.do(intake.preview,top); self.assertEqual(4,len(shown["issues"])); self.assertNotIn("zqprivate",json.dumps(shown)); self.assertEqual(shown,self.do(intake.preview,top))
    def test_a_grouping_that_cannot_work_is_refused(self):
        top = self.do(intake.receive,REPO,MESSAGE)
        for why,groups in (("exactly one",[dict(title="a",issues=[1,2])]),("exactly one",[dict(title="a",issues=[1,2,3,4]),dict(title="b",issues=[4])]),("before it",[dict(title="a",issues=[1,2],after=[2]),dict(title="b",issues=[3,4],after=[1])])):
            self.no(422,why,intake.draft,top,json.dumps(dict(ANSWER,groups=groups)))
        self.assertEqual([],self.sql("SELECT 1 FROM intake_issues")); self.assertEqual([top],[x for x, in self.sql("SELECT ticket FROM intake")])
    def test_only_approved_text_is_published_and_a_retry_posts_nothing_twice(self):   # QUEUE-1
        top,one,two = self.split(); tracker = Tracker(lose=2)
        with self.assertRaises(Exception) as e: intake.publish(top,tracker)
        self.assertEqual(409,e.exception.status_code); self.assertEqual([],tracker.posts)
        mark = self.do(intake.preview,top)["mark"]; self.do(intake.approve_filing,top,mark); self.do(intake.change,one,3,issue("Keep the picked one"))
        with self.assertRaises(Exception): intake.publish(top,tracker)
        self.assertEqual([],tracker.posts); self.no(409,"changed",intake.approve_filing,top,mark); shown = self.do(intake.preview,top); self.do(intake.approve_filing,top,shown["mark"])
        self.assertEqual(dict(filed=[1],failed=[2]),intake.publish(top,tracker)); self.assertEqual(dict(filed=[2,3,4],failed=[]),intake.publish(top,tracker)); self.assertEqual(dict(filed=[],failed=[]),intake.publish(top,tracker))
        self.assertEqual([(REPO,i["title"],i["body"]) for i in shown["issues"]],tracker.posts)      # exactly what was shown, once each
        self.assertEqual([("issue-1",),("issue-2",),("issue-3",),("issue-4",)],self.sql("SELECT link FROM intake_issues ORDER BY number")); self.no(409,"it is published",intake.change,one,1,issue("x"))
    def test_a_private_word_is_never_shown_as_publishable(self):
        top,one,two = self.split(); self.do(intake.change,one,1,issue("Made for Zebracorp")); self.no(422,"private list",intake.preview,top); self.no(422,"private list",intake.approve_filing,top,"x")
        (self.dir/"words").unlink(); self.no(422,"ATLAS_PRIVATE_WORDS",intake.preview,top)

class Publishing(Case):
    def test_a_second_press_during_the_first_posts_nothing(self):
        top,one,_ = self.split(); self.do(intake.approve_filing,top,self.do(intake.preview,top)["mark"]); seen = []
        class Slow(Tracker):
            def post(inner,repo,title,body):
                if not seen:      # while the first post is on its way
                    seen.append(intake.publish(top,Tracker())); self.no(409,"may be out",intake.change,one,1,issue("x"))
                return super().post(repo,title,body)
        tracker = Slow(); self.assertEqual(dict(filed=[1,2,3,4],failed=[]),intake.publish(top,tracker)); self.assertEqual([dict(filed=[],failed=[1])],seen); self.assertEqual(4,len(tracker.posts))
    def test_a_change_between_two_posts_stops_the_rest(self):
        top,one,_ = self.split(); self.do(intake.approve_filing,top,self.do(intake.preview,top)["mark"])
        class Changing(Tracker):
            def post(inner,repo,title,body):
                if len(inner.posts)==0: self.do(intake.change,one,3,issue("Without the word"))
                return super().post(repo,title,body)
        tracker = Changing()
        with self.assertRaises(Exception) as e: intake.publish(top,tracker)
        self.assertEqual((409,1),(e.exception.status_code,len(tracker.posts)))
    def test_after_a_lost_answer_a_draft_is_changed_only_when_it_is_known_to_be_unposted(self):
        top,one,_ = self.split(); self.do(intake.approve_filing,top,self.do(intake.preview,top)["mark"]); tracker = Tracker(lose=1); self.assertEqual([1],intake.publish(top,tracker)["failed"])
        self.no(409,"may be out",intake.change,one,1,issue("x")); self.assertEqual("issue-1",intake.look(one,1,tracker)); self.no(409,"published",intake.change,one,1,issue("x"))
        class Down(Tracker):
            def post(inner,repo,title,body): raise TimeoutError
        self.assertEqual([2],intake.publish(top,Down())["failed"]); self.no(409,"may be out",intake.change,one,2,issue("x")); self.assertIsNone(intake.look(one,2,tracker)); self.do(intake.change,one,2,issue("x"))
    def test_a_slow_first_try_does_not_erase_what_a_second_one_saved(self):
        top,one,_ = self.split(); self.do(intake.approve_filing,top,self.do(intake.preview,top)["mark"]); second = Tracker()
        class Late(Tracker):
            def post(inner,repo,title,body): self.clock += intake.POSTING+1; intake.publish(top,second); raise TimeoutError
        self.assertEqual([1],intake.publish(top,Late())["failed"]); self.assertEqual(0,self.sql("SELECT count(*) FROM intake_issues WHERE link IS NULL OR posting IS NOT NULL")[0][0])
    def test_the_line_that_finds_a_post_cannot_be_written_or_guessed(self):
        top,one,_ = self.split(); self.no(422,"cannot hold",intake.change,one,1,issue("x","<!-- atlas-draft 0 -->","y"))
        lines = [i["body"].rsplit("\n",1)[1] for i in self.do(intake.preview,top)["issues"]]; self.assertEqual(4,len(set(lines))); self.assertRegex(lines[0],r"^<!-- atlas-draft [0-9a-f]{16} -->$")

class Planning(Case):
    def test_a_draft_that_would_not_fit_the_job_is_refused_after_the_plan(self):
        _,one,_ = self.split(); self.planned(one,[],text="x"*6000)
        for why,check in (("too long","y"*500),("",("password="+"hunter2hunter2"))):
            self.no(422,why,intake.change,one,1,issue("x",check,check,check,check,check))
        self.assertEqual(one,self.do(intake.next_up,REPO))
    def test_a_plan_that_cannot_become_a_job_is_refused_when_written(self):
        _,one,two = self.split(); a = self.do(intake.open_session,one,"recipes")
        for why,text in (("no visible text"," "),("too long","x"*8000),("",("password="+"hunter2hunter2"))): self.no(422,why,intake.write_plan,a,one,text,[],"0"*40)
        self.assertEqual(0,self.do(intake.one,one)["revision"])
    def test_a_changed_draft_takes_back_the_yes(self):
        _,one,_ = self.split(); self.planned(one,[]); self.assertEqual(one,self.do(intake.next_up,REPO)); self.do(intake.change,one,1,issue("Other")); self.assertIsNone(self.do(intake.next_up,REPO)); self.assertEqual("Approve plan 2",self.row(one)[2])
    def test_each_session_keeps_to_its_ticket(self):   # QUEUE-2
        _,one,two = self.split(); a,b = (self.do(intake.open_session,t,"recipes") for t in (one,two))
        self.do(intake.say,a,one,"Filters go in the address."); self.do(intake.say,b,two,"Arrows move the pick.")
        self.assertEqual((["Filters go in the address."],["Arrows move the pick."]),(self.do(intake.history,a),self.do(intake.history,b)))
        self.no(403,"another ticket",intake.say,a,two,"x"); self.no(403,"another ticket",intake.write_plan,a,two,"x",[],"0"*40)
        n = self.do(intake.write_plan,a,one,"Plan A",["list.js"],"0"*40); self.do(intake.write_plan,b,two,"Plan B",["keys.js"],"0"*40); self.do(intake.approve_plan,one,n)
        self.assertEqual("Say yes to building it",self.row(one)[2]); self.assertEqual("Approve plan 1",self.row(two)[2])
    def test_no_mode_starts_a_build(self):   # QUEUE-2
        _,one,two = self.split(); self.assertEqual([("together",)]*3,self.sql("SELECT mode FROM intake"))
        a = self.do(intake.open_session,one,"recipes")
        for mode in intake.MODES:
            with self.subTest(mode):
                self.do(intake.set_mode,one,mode); n = self.do(intake.write_plan,a,one,"P",[],"0"*40)
                self.assertEqual("Say yes to building it" if mode=="autonomous" else f"Approve plan {n}",self.row(one)[2]); self.assertIsNone(self.do(intake.next_up,REPO)); self.no(409,"Nobody said yes",intake.claim,one,"0"*40,[])
        self.assertEqual("together",self.do(intake.one,two)["mode"])
        self.do(intake.approve_build,one,n); self.assertEqual(one,self.do(intake.next_up,REPO))
        self.do(intake.set_mode,one,"together"); self.assertIsNone(self.do(intake.next_up,REPO)); self.no(409,"Nobody said yes",intake.claim,one,"0"*40,[])      # the plan needs its yes again
        self.no(409,"changed",intake.approve_build,one,n-1)
        m = self.do(intake.write_plan,a,one,"P2",[],"0"*40,question="On this device only?"); self.do(intake.set_mode,one,"autonomous")
        self.assertEqual(("Planning","Waiting for the owner","On this device only?"),self.row(one)); self.no(409,"Answer the question",intake.approve_plan,one,m); self.no(409,"not ready",intake.approve_build,one,m)

class Loaded(unittest.TestCase):
    """The trial stays a trial: nothing loads it, and it can reach no model."""
    def imports(self,path):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        return {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n,ast.Import) for a in n.names}|{x for n in ast.walk(tree) if isinstance(n,ast.ImportFrom) for x in ([n.module.split(".")[0]] if n.module else [a.name for a in n.names])}
    def test_nothing_loads_it(self):
        import app
        self.assertNotIn("intake",app.MODULES); here = Path(__file__).parent
        for p in here.glob("*.py"):
            if p.stem!="intake" and not p.name.startswith("test_"):
                self.assertNotIn("intake",self.imports(p),p.name); self.assertNotRegex(p.read_text(encoding="utf-8"),r"(import_module|__import__)\(\W*intake",p.name)
    def test_it_has_no_way_to_a_model(self):
        self.assertEqual({"hashlib","json","secrets","typing","pydantic","briefs","core","screen","tickets"},self.imports(Path(__file__).parent/"intake.py"))

@unittest.skipIf(sys.platform=="win32" or not shutil.which("git"),"needs git on Linux")
class Order(Case):
    """A throwaway Git repository, two workers, a reviewer and the real claim, result, review and acceptance of Atlas."""
    def setUp(self):
        super().setUp(); self.repo = self.dir/"repo"; self.repo.mkdir(); self.git("init","-q","-b","main")
        for name in ("list.js","keys.js"): (self.repo/name).write_text("start\n")
        self.git("add","."); self.git("commit","-qm","start"); self.boards = []
    def git(self,*args,at=None):
        env = dict(os.environ,GIT_AUTHOR_NAME="t",GIT_AUTHOR_EMAIL="t@example.invalid",GIT_COMMITTER_NAME="t",GIT_COMMITTER_EMAIL="t@example.invalid",GIT_CONFIG_GLOBAL=os.devnull,GIT_CONFIG_SYSTEM=os.devnull)
        return subprocess.run(["git",*args],cwd=at or self.repo,env=env,check=True,capture_output=True,text=True).stdout.strip()
    def head(self): return self.git("rev-parse","main")
    def changed(self,base): return self.git("diff","--name-only",base,"main").split()
    def branch(self): return self.git("rev-list","main").split()
    def claim(self,ticket): return self.do(intake.claim,ticket,self.head(),self.changed(self.do(intake.one,ticket)["base"]))
    def task(self,id): return next(t for t in self.get("owner","overview")["tasks"] if t["id"]==id)
    def take(self,who,job): return self.post(who,"workers/claim",task_id=job,revision=self.task(job)["revision"],adapter="isolated",brief=self.task(job)["brief"])
    def work(self,who,job,name,text,start=None):
        """The stand-in worker: its own worktree from where the branch stands, one commit, handed in."""
        r = self.take(who,job); self.assertEqual(200,r.status_code,r.text); lease = r.json()["lease_id"]; tree = self.dir/f"{job}-{lease[:6]}"
        given = self.get("owner",f"tasks/{job}/details")["details"].split("Start from commit ")[1][:40]; base = start or given; self.git("worktree","add","-q","--detach",str(tree),base); (tree/name).write_text(self.model.ask(text)); self.git("commit","-qam",job,at=tree); commit = self.git("rev-parse","HEAD",at=tree)
        diff = self.git("diff",base,commit)+"\n"; self.ok(who,"workers/finish",lease_id=lease,outcome="passed",evidence="stand-in",result=dict(base=base,commit=commit,diff=diff,log="ok",command="made-up test",exit_code=0))
        return commit
    def review(self,job,verdict):
        t = self.task(job); n,commit = self.sql("SELECT number,commit_id FROM attempts WHERE task=? ORDER BY number DESC LIMIT 1",job)[0]
        self.model.ask(verdict); self.ok("rev",f"tasks/{job}/review",revision=t["revision"],number=n,commit=commit,verdict=verdict,evidence="stand-in review")
    def merge(self,ticket,job,commit):
        self.ok("owner",f"tasks/{job}/accept",revision=self.task(job)["revision"]); self.git("merge","-q","--ff-only",commit); self.do(intake.merged,ticket,self.branch())
    def snap(self,words): self.boards.append((words,self.model.calls,list(self.board().values())))

    def test_two_workers_race_and_only_one_writes(self):   # QUEUE-3
        """Two tickets that do not depend on each other, two workers at once. One takes the place, and the other gets no job to write in."""
        from concurrent.futures import ThreadPoolExecutor
        _,one,_ = self.split(); other = self.do(intake.receive,REPO.upper(),"Print one recipe."); self.planned(one,["list.js"],self.head()); self.planned(other,["keys.js"],self.head())
        def race(who,ticket):
            try: job = self.claim(ticket)
            except Exception as e: return e.detail
            return self.work(who,job,"list.js",who)
        with ThreadPoolExecutor(2) as pool: a,b = pool.map(race,("ann","ben"),(one,other))
        held = [x for x in (a,b) if "holds" in x]; self.assertEqual(1,len(held),(a,b)); self.assertEqual(1,len(self.sql("SELECT 1 FROM tasks"))); self.assertEqual(1,len(self.sql("SELECT 1 FROM results")))

    def test_a_failed_review_holds_the_next_and_a_stale_plan_goes_back(self):   # QUEUE-3 and QUEUE-4
        top,one,two = self.split(); self.planned(one,["list.js"],self.head()); three = self.do(intake.receive,REPO,"Print one recipe on one page."); self.planned(three,["keys.js"],self.head()); b = self.planned(two,["list.js"],self.head())
        asked = self.model.calls; self.snap("Approved and waiting. No job exists yet"); self.assertEqual(one,self.do(intake.next_up,REPO)); self.assertEqual(("Planning","Blocked",f"Waits for T-{one}"),self.row(two))
        self.no(409,"Waiting for",intake.claim,two,self.head(),[]); job = self.claim(one); self.no(409,f"T-{one} holds",intake.claim,three,self.head(),[]); self.assertEqual(asked,self.model.calls)
        given = self.get("owner",f"tasks/{job}/details")["details"]; self.assertIn(self.head(),given); self.assertIn("Keep the place\n- It stays",given)
        self.assertEqual(("Implementing","Queued","Waits for a worker"),self.row(one)); self.no(409,"being built",intake.write_plan,self.do(intake.open_session,one,"recipes"),one,"x",[],"0"*40); self.no(409,"built already",intake.change,one,1,issue("x")); self.no(409,"has a plan",intake.draft,one,json.dumps(ANSWER))
        first = self.work("ann",job,"list.js","first try"); self.assertEqual("Waits for a review",self.row(one)[2]); self.assertEqual(409,self.take("ben",job).status_code)
        self.review(job,"changes"); asked = self.model.calls; self.snap("The first review asked for changes")
        self.assertEqual(f"Waits for T-{one}",self.row(two)[2]); self.no(409,"Only an accepted",intake.merged,one,[first]); self.assertEqual(asked,self.model.calls)
        self.assertEqual([one],[x for x, in self.sql("SELECT ticket FROM intake_place")]); self.clock += 60
        repaired = self.work("ann",job,"list.js","repaired"); self.review(job,"approved"); self.assertEqual("Accept the reviewed result",self.row(one)[2]); self.assertEqual("Blocked",self.row(two)[1])
        self.ok("owner",f"tasks/{job}/accept",revision=self.task(job)["revision"]); self.no(409,"does not hold",intake.merged,one,self.branch())      # accepted and not yet merged
        self.git("merge","-q","--ff-only",repaired); self.do(intake.merged,one,self.branch()); self.assertEqual(repaired,self.head()); self.assertEqual(two,self.do(intake.next_up,REPO))
        # The second plan was made before the first was merged, and the file it works in changed. It goes back to its owner before anything is written.
        self.assertIsNone(self.claim(two)); self.assertEqual(("Planning","Waiting for the owner"),self.row(two)[:2]); self.assertIn("list.js",self.row(two)[2]); self.assertEqual([],self.sql("SELECT 1 FROM intake_place"))
        job3 = self.claim(three); self.snap("The second plan is out of date, so another ticket goes first"); third = self.work("ben",job3,"keys.js","print"); self.review(job3,"approved"); self.merge(three,job3,third)
        n = self.do(intake.write_plan,b,two,"Arrows move the pick, which the list now keeps.",["list.js"],self.head()); self.assertEqual(f"Approve plan {n}",self.row(two)[2]); self.do(intake.approve_plan,two,n); self.do(intake.approve_build,two,n)
        job2 = self.claim(two); second = self.work("ben",job2,"list.js","keys"); self.assertEqual(third,self.sql("SELECT base FROM results WHERE task=?",job2)[0][0]); self.git("merge-base","--is-ancestor",repaired,second)      # it starts from the merged result
        self.review(job2,"approved"); self.snap("The second starts from the merged code"); self.merge(two,job2,second)
        # Delivery: held until the yes, and done only when the installed version holds the commit.
        self.assertEqual(("Releasing","Waiting for the owner"),self.row(one)[:2]); self.no(409,"held",intake.verify,one,[repaired]); self.snap("Merged, not released")
        self.do(intake.approve_release,one); self.assertFalse(self.do(intake.verify,one,[first])); self.assertEqual(("Releasing","Blocked"),self.row(one)[:2])
        self.assertTrue(self.do(intake.verify,one,self.branch())); self.assertEqual("Done",self.row(one)[0]); self.assertEqual("Releasing",self.row(two)[0]); self.snap("The first is seen in the installed version")
        if OUT: Path(OUT).write_text(page(self.boards),encoding="utf-8")

    def test_a_result_from_another_commit_cannot_lock_the_repository(self):
        _,one,_ = self.split(); old = self.head(); (self.repo/"keys.js").write_text("moved\n"); self.git("commit","-qam","someone else"); self.planned(one,["list.js"],self.head())
        job = self.claim(one); made = self.work("ann",job,"list.js","x",start=old); self.assertIn("another state",self.row(one)[2]); self.review(job,"approved")
        self.ok("owner",f"tasks/{job}/accept",revision=self.task(job)["revision"]); self.no(409,"another state",intake.merged,one,[made])
        self.do(intake.stop,one,self.branch()); self.assertEqual([],self.sql("SELECT 1 FROM intake_place")); self.assertEqual("Waiting for the owner",self.row(one)[1])

    def test_an_accepted_result_that_cannot_be_merged_is_stopped(self):
        _,one,_ = self.split(); self.planned(one,["list.js"],self.head()); job = self.claim(one); made = self.work("ann",job,"list.js","x")
        (self.repo/"list.js").write_text("someone else\n"); self.git("commit","-qam","else"); self.review(job,"approved"); self.ok("owner",f"tasks/{job}/accept",revision=self.task(job)["revision"])
        self.no(409,"does not hold",intake.merged,one,self.branch()); self.no(409,"Record it as merged",intake.stop,one,[made]); self.do(intake.stop,one,self.branch()); self.assertEqual([],self.sql("SELECT 1 FROM intake_place"))

    def test_a_job_that_cannot_go_on_is_shown_and_stopped(self):
        _,one,_ = self.split(); s = self.planned(one,["list.js"],self.head()); job = self.claim(one); self.no(409,"Cancel the job",intake.stop,one,[])
        for n in range(3): self.work("ann",job,"list.js",f"try {n}"); self.review(job,"changes"); self.clock += 600
        self.assertEqual("Waiting for the owner",self.row(one)[1]); self.assertIn("3 failures",self.row(one)[2])
        self.ok("owner",f"tasks/{job}/cancel",revision=self.task(job)["revision"]); self.assertIn("was cancelled",self.row(one)[2]); self.do(intake.stop,one,[]); self.assertEqual([],self.sql("SELECT 1 FROM intake_place"))
        n = self.do(intake.write_plan,s,one,"Again, smaller.",[],self.head()); self.do(intake.approve_plan,one,n); self.do(intake.approve_build,one,n); self.assertNotEqual(job,self.claim(one))

def page(boards):
    rows = lambda board:"".join("<tr>"+"".join(f"<td>{escape(str(x))}</td>" for x in (f"T-{r['ticket']} {r['title']}",r["phase"],r["agent"] or "–",r["activity"],r["why"]))+"</tr>" for r in board)
    return ("<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>Trial of one writer</title>"
        "<style>body{font:15px/1.4 system-ui;margin:24px;max-width:960px}table{border-collapse:collapse;width:100%;margin-bottom:24px}td,th{border-bottom:1px solid #8884;padding:6px 8px;text-align:left;vertical-align:top}h2{font-size:16px}:root{color-scheme:light dark}@media(max-width:600px){body{margin:16px}tr{display:block;border-bottom:1px solid #8884;padding:6px 0}td{display:block;border:0;padding:0}tr:first-child{display:none}td:first-child{font-weight:600}}</style>"
        "<h1>Trial with made-up data and a stand-in model</h1>"+"".join(f"<h2>{n}. {escape(words)} (model calls so far: {calls})</h2><table><tr><th>Ticket<th>Phase<th>Agent<th>Activity<th>Why</tr>{rows(board)}</table>" for n,(words,calls,board) in enumerate(boards,1)))

if __name__=="__main__": unittest.main()
