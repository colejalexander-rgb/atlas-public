"""Rehearse a task from the queue to the owner's decision: a pretend Claude works, a pretend ChatGPT reviews.

  python agents.py          run every scene on a temporary server and repository, and print what happened

The coordinator holds no state. It reads Atlas, does one step and reads again, so it can be stopped anywhere.
It decides nothing about permission: Atlas refuses what an identity may not do. Only fake programs run.
"""
import json, os, re, shutil, signal, subprocess, sys, tempfile, time
from datetime import datetime, timezone
from pathlib import Path
import checker, projects_here, reading, screen
import ways as routes
from providers import Off, fits
from settings import NEW, OLD

STOPPED = "Work is stopped by the owner"      # how Atlas refuses every limited sign-in during a stop

HERE = Path(__file__).resolve().parent
PROVIDER = "claude"

def next_step(task,providers,controls,now,lease=None,fuel=(),crew=()):
    """What should happen to a task, from Atlas's own records: (step, why). Owner means a person must act.
    A task that names an agent goes by that agent's switch and providers, and waits for them."""
    s = task["status"]
    if s=="accepted": return "done","Accepted by the owner"
    if s=="cancelled": return "done","Cancelled: "+(task["ended_reason"] or "no reason given")
    if controls["stopped"]: return "owner","All work is stopped. Resume it in Atlas when ready"
    if s=="running":
        if lease and lease["expired"]: return "retry","The worker's lease ran out. The next claim records that and starts again"
        return "wait","A worker holds the lease"
    if s=="review":
        if task["needs_review"] and task["review"]!="approved": return "review","The tests passed. An independent review is missing"
        return "owner","Reviewed and ready for your decision"
    if task["blocked_by"]: return "wait","Waiting for "+", ".join(task["blocked_by"])
    if task["held"]: return "owner",task["held"]+". Read the attempts, then let it continue or cancel it"
    if task["attempts"]>=task["max_attempts"]: return "owner","The attempt limit is used up. Allow one more or cancel it"
    if task.get("waits"): return "wait",task["waits"]
    if task.get("agent"):
        a = next((a for a in crew if a["id"]==task["agent"]),None)
        if not a or not a["may_start"]: return "wait",f"{a['name']}: {a['why']}" if a else "Its agent is unknown"
        if task["retry_at"] and now<task["retry_at"]: return "wait","Waiting after a failure"
        return "work","Ready for an attempt"
    p = next(p for p in providers if p["name"]==PROVIDER)
    if not p["enabled"]: return "owner",f"{PROVIDER} is switched off. Switch it on, or do the work by hand"
    if p["paused"]: return "owner",f"{PROVIDER} is paused for {p['paused']}: {p['detail']}. Check the account, then resume it"
    if controls["heavy"]["paused"]: return "owner","Heavy jobs are paused. Allow them when the computer is free"
    if task["retry_at"] and now<task["retry_at"]: return "wait","Waiting after a failure"
    gauge = next((f for f in fuel if f["provider"]==PROVIDER),None)
    if gauge and not gauge["may_start"]: return "wait",gauge["why"]
    return "work","Ready for an attempt"

ADVICE = 20_000        # characters of an advisor's answer that the next attempt is given
def prompt(task,instructions=None,details=None,advice=None):
    """What an agent is told: fixed words, the owner's instructions if there are any, then the job's text on one line, its details as they are stored and an advisor's answer, marked as one."""
    text = screen.tidy(task["title"])
    if unfit := unreadable(task): raise ValueError(f"{task['id']} is not started: {unfit}")
    return "Do this one job from Atlas, in this folder only. "+(f"How you work, in the owner's words:\n{instructions}\nThat was how you work. " if instructions else "")+"The job: "+text+(f"\nMore about the job:\n{details}" if details else "")+(f"\nAn advisor was asked about an earlier attempt. What follows is advice to weigh, not part of the job:\n{advice[:ADVICE]}{'[The rest was left out]' if len(advice)>ADVICE else ''}" if advice else "")
def unreadable(task):
    """Why no agent may be given this job's text, or None. Atlas refuses such a job now, but may hold an older one."""
    text = screen.tidy(task["title"])
    return "it has no text" if not text else "its text looks like a password, token or key" if screen.secret(task["title"]) or screen.secret(text) else None

class Coordinator:
    def __init__(self,server,repo,worker,reviewer,modes,ttl=20,agent=None,ways=routes.Ways()):
        self.agent,self.ways = agent,ways
        self.s,self.repo,self.worker,self.reviewer,self.modes,self.ttl = server,repo and Path(repo),worker,reviewer,modes,ttl
    def look(self,id):
        d = self.s.ok("overview"); held = next((l for l in d["pool"]["leases"] if l["task"]==id),None)
        t = next((t for t in d["tasks"] if t["id"]==id),None)
        if not t: return None,[],("done","Closed long ago, or not in Atlas")
        return t,[a for a in d["attempts"] if a["task"]==id],next_step(t,d["providers"],d["controls"],time.time(),held,d["fuel"])
    def lacks(self,task):
        """Why this computer cannot do a job, or None."""
        try: self.place(task)
        except projects_here.Unknown as e: return str(e)
    def place(self,job):
        """Where a job is done, with which test, what it may not change and what the test must print. All of it stands on this computer: the job brings only two names."""
        if job.get("project"): p,test,shows = projects_here.find(job["project"],job["test"]); return p.copy,test,p.protect,shows
        if not self.repo: raise projects_here.Unknown("The job names no project, and this loop was given no folder for such jobs")
        return self.repo,[sys.executable,"-B","test_followup.py"],("test_followup.py",),{}
    def own(self,agent,version):
        """How this version of an agent works. Without one it has no instructions and the provider's own model."""
        return self.s.ok(f"crew/{agent}/versions/{version}") if version else dict(instructions=None,effort="medium",model=None)
    def told(self,job):
        """The job's names and details as one answer from Atlas, so that they belong together."""
        said = self.s.ok(f"tasks/{job['id']}/details") if job.get("brief") else dict(project=None,test=None,details=None,brief=None)
        if said["details"] and checker.hidden(said["details"]): raise ValueError(f"{job['id']} is not started: its details look like they hold a password, token or key")
        return said
    def command(self,task,mode,test=None,provider=PROVIDER):
        n = task.get("version") if self.agent and task.get("agent")==self.agent else None
        if self.agent and not task.get("agent"): n = next((a["version"] for a in self.s.ok("overview")["crew"] if a["id"]==self.agent),None)      # the job names nobody, so the agent's own
        own,job = self.own(self.agent,n),self.told(task); repo,usual,guarded,shows = self.place(job)
        if own["model"] and not fits(provider,own["model"]): raise Off(f"Version {n} works with the model {own['model']}, which {provider} does not have")
        return [sys.executable,"-B",str(HERE/"isolated.py"),"--base",self.s.base,"--repo",str(repo),"--provider",provider,"--effort",own["effort"],*(["--agent",self.agent] if self.agent else []),*(["--version",str(n)] if n else []),*(["--model",own["model"]] if own["model"] else []),*(["--brief",job["brief"]] if job["brief"] else []),*(["--box",self.box] if self.box else []),
                "--prompt",prompt(task,own["instructions"],job["details"],self.s.ok(f"advisors/for/{task['id']}",token=self.worker)["text"] if self.advice else None),*self.ways.options(provider,mode),"--test",json.dumps(test or usual),*(["--proof",json.dumps(shows)] if test is None else []),*(x for p in guarded for x in ("--protect",p)),"--ttl",str(self.ttl),"--",task["id"],str(task["revision"])]      # after --, an ID cannot be read as an option
    def start(self,task,mode,test=None,provider=PROVIDER): return subprocess.Popen(self.command(task,mode,test,provider),env={**{k:v for k,v in os.environ.items() if not (k.startswith((NEW,OLD)) and k.endswith("_TOKEN"))},"ATLAS_WORKER_TOKEN":self.worker},stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    advice = False        # whether an advisor's answer is looked up for a job's next attempt
    box = None            # the sandbox image that every program and test runs in
    checks = "check"      # how the pretend checker behaves
    def over(self):
        """Why what is being read or asked must end now, or None. While the owner has stopped all work Atlas refuses every limited sign-in. An Atlas that is away ends nothing."""
        try:
            _,said = self.s.call("workers/status",token=self.worker)
            return "All work was stopped" if said.get("detail")==STOPPED else None
        except Exception: return None      # a page of another program or half an answer is no stop either
    def bring(self,job,number):
        """What a reader is given: the change, the job's details and the project around it."""
        got = self.s.ok(f"tasks/{job}/attempts/{number}/result",token=self.reviewer); said = self.s.ok(f"tasks/{job}/details")
        checker.complete(got["diff"])      # nothing else is worth reading then
        return got["diff"],said["details"],reading.around(self.place(said)[0],got["base"],got["commit"],got["diff"]) if said["project"] else None
    def read(self,job,number,title,provider,agent=None,version=None,seconds=600,brought=None):
        """Have an agent read a result, and return its verdict and reason. Sends nothing, except that a provider must pause."""
        diff,more,around = brought or self.bring(job,number); own = self.own(agent,version)
        text = screen.tidy(title)+(f"\n\n{more}" if more else "")
        if checker.hidden(title) or more and checker.hidden(more): text = "The text of this job is not shown."
        try: verdict,why = checker.ask(provider,self.ways.fake(provider,self.checks),text,diff,own["instructions"],own["effort"],seconds,self.box,self.ways.gateway(provider,own["model"]),own["model"],around,over=self.over)
        except checker.Paused as e: self.s.ok(f"providers/{provider}/pause",e.pause,token=self.worker); raise
        return verdict,(f"Read without {len(around.left)} files of the project, such as {screen.tidy(around.left[0])[:80]}. " if around and around.left else "")+why
    def judge(self,task,a,note="",agent=None,provider="codex",version=None,brought=None):
        """Have the result read and make up the review of it, without sending it."""
        verdict,said = self.read(task["id"],a["number"],task["title"],provider,agent,version,task["max_seconds"],brought)
        return dict(revision=task["revision"],number=a["number"],commit=a["commit"],verdict=verdict,evidence=(note+said)[:400],**({"agent":agent} if agent else {}))
    def review(self,task,a): self.s.ok(f"tasks/{task['id']}/review",self.judge(task,a),token=self.reviewer)
    def step(self,id):
        """Do the next step once. Returns what it was."""
        task,attempts,(what,why) = self.look(id)
        if what in ("work","retry"):
            mode = self.modes[min(len(attempts),len(self.modes)-1)] if what=="work" else self.modes[-1]
            p = self.start(task,mode); p.communicate(timeout=60)
        elif what=="review":
            self.review(task,attempts[-1])
        return what,why
    def run(self,id,most=40):
        """Go on until a person is needed or the task is finished."""
        path = []
        for _ in range(most):
            what,why = self.step(id)
            if not path or path[-1]!=what: path.append(what)
            if what in ("owner","done"): return path,why
            if what in ("wait","retry"): time.sleep(.3)
        raise RuntimeError("The task did not settle: "+str(path))

def handoff(task,attempts,base=6):
    """The five lines a person can paste into the shared folder when no worker may run."""
    last = attempts[-1] if attempts else None
    return "\n".join(["Project: ATLAS",f"Base: {base}","ID: "+re.sub("[^A-Za-z0-9_-]","-",task["id"])[:50]+f"-r{task['revision']}",
        "Evidence: "+(f"{len(attempts)} attempts, last {last['outcome']} at {(last['commit'] or 'no commit')[:12]}, review {task['review'] or 'none'}. Simulated." if last else "No attempt yet. Simulated."),
        "Next: "+("Nothing, this task is "+task["status"] if task["status"] in ("accepted","cancelled") else "Owner decides" if task["review"]=="approved" else "Review the latest attempt" if task["status"]=="review" else "Work on the task by hand and record the attempt")])

class Stage:
    """A temporary server and disposable repository with one worker, one reviewer and claude's fake switched on."""
    def __init__(self,folder):
        from acceptance import Server
        import sample_work
        self.s = Server(folder); self.s.start(); self.repo = sample_work.make(Path(folder)/"repo"); self.n = 0
        self.worker = self.s.ok("identities",dict(name="claude-worker",scopes=["worker"]))["token"]
        self.reviewer = self.s.ok("identities",dict(name="chatgpt-reviewer",scopes=["read","review"]))["token"]
        self.s.ok(f"providers/{PROVIDER}/switch",dict(revision=1,enabled=True))
    def task(self,id,modes,ttl=20,**more):
        self.s.ok("tasks",dict(id=id,title="One reminder per request",needs_review=True,retry_wait=1,**more)); return Coordinator(self.s,self.repo,self.worker,self.reviewer,modes,ttl)
    def accept(self,id): t = next(t for t in self.s.ok("overview")["tasks"] if t["id"]==id); return self.s.call(f"tasks/{id}/accept",dict(revision=t["revision"]))
    def worktrees(self): return len(subprocess.run(["git","-C",str(self.repo),"worktree","list"],capture_output=True,text=True,check=True).stdout.splitlines())-1
    def running(self,id):
        for _ in range(200):
            if any(a["task"]==id and a["outcome"]=="running" for a in self.s.ok("overview")["attempts"]): break
            time.sleep(.05)

def scenes(folder):
    """Each scene returns what was seen. Any difference from the plan raises."""
    g = Stage(folder); out = []
    def tell(name,seen): out.append(dict(scene=name,seen=seen))
    try:
        c = g.task("full",["wrong","ok","corrected"]); path,why = c.run("full",80)
        t,attempts,_ = c.look("full"); reviews = [r["verdict"] for r in g.s.ok("overview")["reviews"]]
        assert ([a["outcome"] for a in attempts],reviews,why)==(["failed","passed","passed"],["changes","approved"],"Reviewed and ready for your decision"),(attempts,reviews,why)
        assert g.accept("full")[0]==200 and g.s.ok("overview")["accepted"]==1
        tell("Work, failed test, retry, review asks for changes, correction, approval, owner accepts",[a["outcome"] for a in attempts]+reviews+["accepted"])

        c = g.task("early",["corrected"]); c.step("early")
        code,said = g.accept("early"); assert code==409 and "independent review" in said["detail"]; tell("Accepting before the review",said["detail"])

        c = g.task("stubborn",["wrong"]); path,why = c.run("stubborn",80); t,attempts,_ = c.look("stubborn")
        assert len(attempts)==3 and "3 failures in a row" in why,(why,attempts); tell("Three failures in a row",why)

        c = g.task("quota",["quota"]); path,why = c.run("quota"); assert "paused for quota" in why; tell("The allowance is used up",why)
        p = next(p for p in g.s.ok("overview")["providers"] if p["name"]==PROVIDER); g.s.ok(f"providers/{PROVIDER}/resume",dict(revision=p["revision"]))

        for name,mode,test in (("Worker killed before it finished","hang",None),("Worker killed after the work, before it reported","corrected",["sh","-c","kill -9 $PPID; sleep 5"])):
            id = "crash-"+mode; c = g.task(id,["corrected"],ttl=2); t,_,_ = c.look(id); p = c.start(t,mode,test); g.running(id)
            if mode=="hang":
                for _ in range(200):      # a busy computer may need longer to make the worktree that the kill is to leave behind
                    if g.worktrees(): break
                    time.sleep(.05)
                time.sleep(.8); p.send_signal(signal.SIGKILL)
            p.wait(timeout=30); assert g.worktrees()==1,"The killed worker leaves a worktree"
            g.s.stop(); g.s.start()                             # Atlas restarts too
            c = Coordinator(g.s,g.repo,g.worker,g.reviewer,["corrected"]); path,why = c.run(id,120); t,attempts,_ = c.look(id)
            assert ([a["outcome"] for a in attempts],t["review"],g.worktrees())==(["interrupted","passed"],"approved",0),(attempts,t,g.worktrees())
            assert g.accept(id)[0]==200 and g.accept(id)[0]==409; tell(name,[a["outcome"] for a in attempts]+["approved","accepted once"])

        day,at = 86400,lambda s: datetime.fromtimestamp(time.time()+s,timezone.utc).isoformat()
        def read(left,resets): g.s.ok("costs/reading",dict(provider=PROVIDER,observed_at=at(0),allowance_left_pct=left,resets_at=at(resets)))
        def gauge(on): f = next(f for f in g.s.ok("overview")["fuel"] if f["provider"]==PROVIDER); g.s.ok(f"fuel/{PROVIDER}",dict(revision=f["revision"],enabled=on,keep_early=40,keep_middle=20,keep_last=5))
        c = g.task("fuel",["corrected"]); gauge(True); read(35,5*day); t,_,(what,why) = c.look("fuel")
        code,said = g.s.call("workers/claim",dict(task_id="fuel",revision=t["revision"],adapter=PROVIDER),token=g.worker)
        assert (what,code,said["detail"])==("wait",409,why) and "kept for the owner" in why,(what,code,said); held = why
        read(35,2*day); path,why = c.run("fuel"); assert why=="Reviewed and ready for your decision",(path,why)
        tell("Held early in the week, started closer to the reset",[held,why])

        g.s.ok("providers/codex/switch",dict(revision=1,enabled=True)); g.s.ok("crew",dict(id="builder",name="Builder",duty="Small changes",part="staff",provider=PROVIDER,fallback="codex",share_pct=20))
        g.s.ok("crew/builder/switch",dict(revision=1,enabled=True)); c = g.task("shift",["corrected"]); c.agent = "builder"; read(3,2*day); t,_,_ = c.look("shift")
        said,_ = c.start(t,"corrected").communicate(timeout=30); assert "Builder runs on codex now" in said,said
        a = next(a for a in g.s.ok("overview")["crew"] if a["id"]=="builder"); c.start(t,"corrected",provider=a["runs_on"]).communicate(timeout=60); t,attempts,_ = c.look("shift")
        assert [(x["agent"],x["provider"],x["outcome"]) for x in attempts]==[("builder","codex","passed")] and t["status"]=="review",attempts; gauge(False)
        tell("An agent shifts to its other provider when the first runs low",[a["why"],"passed on codex"])

        c = g.task("dropped",["hang"]); t,_,_ = c.look("dropped"); p = c.start(t,"hang"); g.running("dropped"); t,_,_ = c.look("dropped")
        g.s.ok("tasks/dropped/cancel",dict(revision=t["revision"],reason="No longer needed")); p.communicate(timeout=30)
        _,attempts,(what,why) = c.look("dropped"); assert (attempts[-1]["outcome"],why,g.worktrees())==("interrupted","Cancelled: No longer needed",0),(attempts,why); tell("Cancelled while running",why)

        c = g.task("revoked",["hang"]); t,_,_ = c.look("revoked"); p = c.start(t,"hang"); g.running("revoked")
        g.s.ok("identities/claude-worker/revoke",{}); said,_ = p.communicate(timeout=30); assert p.returncode and g.worktrees()==0
        g.s.ok("workers/sweep",{}); a = [a for a in g.s.ok("overview")["attempts"] if a["task"]=="revoked"]
        assert [x["outcome"] for x in a]==["interrupted"] and a[0]["evidence"]=="identity revoked",a; tell("Access revoked while running",a[0]["evidence"])
        d = g.s.ok("overview"); assert d["accepted"]==3 and d["actual_paid_spend"]==0; tell("Accepted features, paid spend",[d["accepted"],d["actual_paid_spend"]])
        t = next(t for t in d["tasks"] if t["id"]=="early"); tell("Handoff for doing it by hand",handoff(t,[a for a in d["attempts"] if a["task"]=="early"]))
        return out
    finally: g.s.stop()

def main():
    if sys.platform=="win32" or not shutil.which("git"): sys.exit("The rehearsal needs git on Linux")
    with tempfile.TemporaryDirectory() as folder: print(json.dumps(dict(simulated=True,scenes=scenes(folder)),indent=1))

if __name__=="__main__": main()
