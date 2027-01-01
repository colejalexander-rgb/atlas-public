"""Keep the agents working: take the next job from Atlas, give it to its agent, and wait when nothing should run.

  python loop.py --base URL --box atlas-box      needs ATLAS_LOOP_TOKEN (read), ATLAS_WORKER_TOKEN and ATLAS_REVIEWER_TOKEN

ATLAS_PROJECTS names the projects of this computer (projects_here.py). --repo names a folder for jobs that name no project.

It uses no AI and holds nothing it cannot lose, so it can be killed at any moment and started again. A check it had begun is
then free again after the time limit of its task. It decides nothing about
permission: Atlas checks every claim and review itself. Every program and test runs in a sandbox (box.py), so nothing
inside needs approval. Only the pretend AI runs, unless the person at this
computer asks for a real one with --real (ways.py). Then nothing starts without the allowance gauge.
"""
import argparse, contextlib, signal, subprocess, sys, time, uuid
import agents, asking, isolated, projects_here, ways
from acceptance import Server
from box import Box
from providers import Off
from settings import setting

PILE = 3      # items waiting for the owner or a check before new jobs stop
IDLE = 60     # the longest wait between two looks, in seconds
SKIP = 300    # seconds a step that failed is left alone, so the others get their turn
AGAIN = 2     # seconds before another look, when another worker or version came in between the look and the claim
SEND = 30     # seconds before a verdict that did not arrive is sent again
GIVE = 20     # how often an advisor's answer is brought before it is given up
STOPPED = agents.STOPPED

def name(o): return f"opinion {o['seq']}",0      # as (task, revision) names a job. No task has a space in its ID
FULL = ("slots are in use","lease is already active","No slot is free"," is writing to "," now, not by ","start one a minute","return one at a time")      # refusals that pass by themselves
def pick(d,mine_now,now,checker="checker",skip={},again=(),checks=True,lacks=lambda t:None,only=()):
    """The one step to do next, from Atlas's own records: (what, task, agent, why). Wait means do nothing.
    mine_now is what Atlas says this loop's own worker holds. Other loops may hold other jobs at the same time.
    skip says which tasks just failed at which revision, and why. Those in again failed earlier and go last. lacks says what this computer is missing for a job, or None. only: the providers this loop was started for, when it runs real programs."""
    if d["controls"]["stopped"]: return "wait",None,None,"All work is stopped"
    pool = d["pool"]; live = [l for l in pool["leases"] if not l["expired"]]; held = {l["task"]:l for l in pool["leases"]}
    full = len(live)>=pool["slots"] or sum(l["heavy"] for l in live)>=pool["heavy"]
    if mine_now and any(not l["expired"] for l in mine_now["leases"]) or live and full and pool["slots"]==1: return "wait",None,None,"A job is running"
    crew = {a["id"]:a for a in d["crew"]}
    other = lambda a:only and (a["runs_on"] or a["provider"]) not in only and f"{a['name']} works on {a['runs_on'] or a['provider']}, and this loop runs {' and '.join(only)} alone"
    mine = [t for t in d["tasks"] if t["agent"]]
    steps = {t["id"]:agents.next_step(t,d["providers"],d["controls"],now,held.get(t["id"]),d["fuel"],d["crew"]) for t in mine}
    latest = {a["task"]:a for a in d["attempts"]}
    waits = []
    for t in mine:
        what,stuck = steps[t["id"]][0],None
        if what in ("work","retry") and t["agent"]==checker and t["needs_review"]: steps[t["id"]] = "wait",f"{t['id']} is not started: the checker cannot check itself. Give the job to another agent"
        elif what=="review" and latest[t["id"]]["agent"]==checker: stuck = "the checker did it itself"
        elif what=="review" and not latest[t["id"]]["has_result"]: stuck = "it was recorded by hand, so the checker has nothing to read"
        elif what=="review" and latest[t["id"]].get("cut"): stuck = "its change is too long to be read in one piece"
        elif what in ("work","retry") and (unfit := agents.unreadable(t)): steps[t["id"]] = "owner",unfit; waits.append(f"{t['id']} is not started: {unfit}. Cancel it and write it again")
        elif what in ("work","retry") and (no := other(crew[t["agent"]]) or lacks(t)): steps[t["id"]] = "wait",f"{t['id']} waits: {no}"
        if stuck: steps[t["id"]] = "owner",stuck; waits.append(f"{t['id']} needs a review from another reviewer, or cancel it: {stuck}")
    failed = {id:why for (id,revision),why in skip.items() if any(t["id"]==id and t["revision"]==revision for t in mine)}
    late = lambda t:(t["id"],t["revision"]) in again
    unread = sorted((t for t in mine if steps[t["id"]][0]=="review"),key=late)
    waits += [f"{id} failed and is tried again later: {why}" for id,why in failed.items()]
    if unread and checks:
        a,able = crew.get(checker),[t for t in unread if t["id"] not in failed]
        if a and (no := other(a)): waits.append(no)
        elif a and a["may_start"] and able: return "review",able[0],a,"A finished job needs its check"
        elif not a or not a["may_start"]: waits.append("The checker cannot start: "+(a["why"] if a else "no such agent"))
    pile = len(unread)+sum(what=="owner" for what,_ in steps.values())
    todo = [t for t in mine if steps[t["id"]][0] in ("work","retry") and t["id"] not in failed]
    todo.sort(key=lambda t:(late(t),crew[t["agent"]]["part"]!="staff",t["id"] not in latest,t["priority"]))   # a stable sort, so the oldest goes first
    if full and todo: waits.append("Every slot for a job like this is in use"); todo = []
    for t in todo:
        if (busy := next((l for l in live if isolated.clash(t["output"],l["output"])),None)): waits.append(f"{t['id']} waits: {busy['task']} is writing to {busy['output']}"); continue
        if t["id"] in latest or pile<PILE: return steps[t["id"]][0],t,crew[t["agent"]],"Next job"
    for o in d["opinions"] if checks else ():
        a = crew[o["agent"]]
        if (said := skip.get(name(o))): waits.append(f"The opinion of {a['name']} failed and is tried again later: {said}")
        elif (no := other(a)): waits.append(f"The opinion of {a['name']} waits: {no}")
        elif a["may_start"]: return "opinion",o,a,"A version is tried on a checked result"
        else: waits.append(f"The opinion of {a['name']} waits: {a['why']}")
    if pile: waits.append(f"{pile} item{'s'[:pile>1]} wait{'s'[pile>1:]} for you or a check"+(", so no new job starts" if todo else ""))
    waits += sorted({why for what,why in steps.values() if what=="wait"})
    return "wait",None,None,". ".join(waits) or "Nothing to do"

class Atlas(Server):
    """An Atlas that is already running, reached with one scoped token."""
    def __init__(self,base,token): self.base,self.token = base,token
    def call(self,path,body=None,token=None,rid=None): return super().call(path,body,token or self.token,rid or uuid.uuid4().hex)
    n = 0

class Loop:
    def __init__(self,server,repo,worker,reviewer,modes=("ok","corrected"),checker="checker",ttl=20,say=lambda text:None,checks=True,box=None,way=ways.Ways(),advice=False,wishes=None):
        self.c,self.checker,self.modes,self.say = agents.Coordinator(server,repo,worker,reviewer,list(modes),ttl,ways=way),checker,modes,say
        self.c.box = box
        self.checks,self.hold = checks,uuid.uuid4().hex      # hold: what Atlas knows this loop by, so that no other checks the same result meanwhile
        self.now,self.failed = None,{}      # the step under way, and the ones that failed: {(task, revision): (until, why)}
        self.kept = {}                      # verdicts that Atlas has not taken yet: {(task, revision): (not before, review, what to say)}
        self.owed,self.due,self.count = [],0,""      # what Atlas has not taken yet of the answer of an advisor, a draft or a Product Owner: (path, body, request), not before when, and what to say
        self.told = None                    # what Atlas knows of the jobs that this computer cannot do: {task: why}
        self.wishes = advice if wishes is None else wishes      # whether it asks about the jobs it does. Only the sign-in that did a job may
        self.advice,self.c.advice,self.asked,self.rest = advice,self.wishes,{},{}      # whether this loop brings questions to Fable, drafts what the owner asked for and runs Product Owners, and the causes it has seen to: {cause: not again before}. rest: no draft or no Product Owner before this: {kind: when}
        self.secret = [t for t in (getattr(server,"token",None),worker,reviewer) if t]
    def turn(self):
        """Do one step. Returns what it was and why."""
        c = self.c
        d,w = c.s.ok("overview"),c.s.ok("workers/status",token=c.worker)
        self.now,clock = None,time.monotonic()
        self.failed = {k:v for k,v in self.failed.items() if any((t["id"],t["revision"])==k for t in d["tasks"]) or k in map(name,d["opinions"])}
        self.kept = {k:v for k,v in self.kept.items() if any((t["id"],t["revision"])==k for t in d["tasks"])}
        for key,(due,_,_) in self.kept.items():      # its work is done and paid for, so it goes first
            if due<=clock and not d["controls"]["stopped"]: self.now = key; return self.send(key)
        if self.advice and self.owed and self.due<=clock and not d["controls"]["stopped"]: return self.hand()
        if not d["controls"]["stopped"] and (no := c.ways.holds(d.get("fuel",()))): return "wait",no
        if self.wishes and not d["controls"]["stopped"]: self.wish(d)
        if self.advice and not d["controls"]["stopped"]:
            if not self.owed and (said := self.advise() or self.draft() or self.look()): return said
        lacks = {t["id"]:no for t in d["tasks"] if t["agent"] and t["status"] in ("ready","failed","running") and (no := c.lacks(t))}; self.tell(d["tasks"],lacks)
        what,task,agent,why = pick(d,w if w["active"] else None,time.time(),self.checker,{k:v[1] for k,v in self.failed.items() if v[0]>clock},self.failed,self.checks,lambda t:lacks.get(t["id"]),c.ways.real)
        if what=="wait": return what,why
        if what=="opinion":
            self.now = name(task); brought = c.bring(task["task"],task["number"]) if task.get("project") else None
            c.s.ok(f"opinions/{task['seq']}/begin",dict(provider=agent["runs_on"],hold=self.hold,**self.model(agent["id"],task["version"])),token=c.reviewer)
            verdict,said = c.read(task["task"],task["number"],task["title"],agent["runs_on"],agent["id"],task["version"],task["max_seconds"],brought)
            c.s.ok(f"opinions/{task['seq']}/say",dict(verdict=verdict,evidence=said[:400],hold=self.hold),token=c.reviewer)
            return what,f"{agent['name']} on {agent['runs_on']}: version {task['version']} on {task['task']}, {verdict}"
        self.now = task["id"],task["revision"]
        attempts = [a for a in d["attempts"] if a["task"]==task["id"]]
        if what=="review":
            brought = c.bring(task["id"],attempts[-1]["number"]) if task.get("project") else None      # a computer without the project may not use up a check
            c.s.ok(f"tasks/{task['id']}/check",dict(revision=task["revision"],number=attempts[-1]["number"],agent=agent["id"],provider=agent["runs_on"],hold=self.hold,**({"version":agent["version"]} if agent["version"] else {}),**self.model(agent["id"],agent["version"])),token=c.reviewer)
            review = c.judge(task,attempts[-1],"Same provider as the work. " if attempts[-1]["provider"]==agent["runs_on"] else "",agent["id"],agent["runs_on"],agent["version"],brought)
            self.kept[self.now] = 0,{**review,"hold":self.hold},f"{agent['name']} on {agent['runs_on']}: {task['id']}, {review['verdict']}"
            return self.send(self.now)
        mode = self.modes[min(sum(a["outcome"] not in ("paused","interrupted","running") for a in attempts),len(self.modes)-1)]
        c.agent = agent["id"]
        # Claiming a job whose worker died ends the old run, even when the agent may not start and is refused.
        p = c.start(task,mode,provider=agent["runs_on"] or agent["provider"])
        try: said,_ = p.communicate()
        except BaseException as e:      # the loop is told to end. A sandbox ends with its worker
            if isinstance(e,KeyboardInterrupt):      # Ctrl-C reached the worker too, which now cleans up
                with contextlib.suppress(subprocess.TimeoutExpired): p.wait(10)
            if p.poll() is None: p.terminate()
            try: p.wait(10)
            except subprocess.TimeoutExpired: p.kill(); p.wait()
            raise
        if p.returncode: raise RuntimeError(said.strip()[-300:] or "The worker stopped")
        return what,f"{agent['name']} on {agent['runs_on']}: {task['id']}"
    def wish(self,d):
        """Ask an advisor where a job failed again and again, or where its agent asked for one. Atlas looks for the cause itself and keeps each once."""
        last = {a["task"]:a for a in d["attempts"]}
        for t in d["tasks"]:
            if t["status"] not in ("failed","review") or not t["agent"] or not (a := last.get(t["id"])): continue
            line = next((x.strip().removeprefix(isolated.WISH).strip() for x in a["evidence"].split("\n") if x.strip().startswith(isolated.WISH)),None)
            kind = "line" if line else "failures" if t["held"] and t["failures"] else None; cause = t["id"],a["number"],kind
            if not kind or self.asked.get(cause,0)>time.monotonic(): continue
            tries = [x for x in d["attempts"] if x["task"]==t["id"]][-3:]
            question = (line or "This job failed again and again. What is the likely reason, and what should be tried next?")+f"\n\nThe job: {t['title']}\n"+"\n".join(f"Attempt {x['number']}, {x['outcome']}: {x['evidence']}" for x in tries)
            try: code,got = self.c.s.call("advisors/ask",dict(advisor="fable",question=question,kind=kind,task=t["id"]),token=self.c.worker)
            except OSError: code,got = 503,{}
            self.asked[cause] = float("inf") if code in (200,422) or code==403 and got.get("detail")!=STOPPED else time.monotonic()+SKIP      # 403: another loop did this job, so it asks. 422: this text may never leave. Any other no can pass: the advisor is off, or too many wait
    def advise(self):
        """Bring the next question to Fable, if one may go now."""
        c = self.c; q = c.s.ok("advisors/next",token=c.worker)
        if not q["question"]: return None
        try: fake,way = c.ways.fake("claude","advise"),c.ways.gateway("claude",q["model"])
        except Off: return None      # this computer cannot ask, and nothing was counted
        self.now = f"question {q['question']}",0
        held = c.s.ok(f"advisors/{q['question']}/begin",{"real":True} if c.ways.truly else {},token=c.worker); text = c.s.ok(f"advisors/{q['question']}/sent?claim={held['claim']}",token=c.worker)
        return self.answer(f"advisors/{q['question']}/give",held["claim"],f"Question {q['question']} for {held['model']}",asking.ask(fake,text["about"],text["text"],held["model"],c.box,way,None,c.over))
    def look(self):
        """Bring the next Product Owner what changed in its area, if one may run now (OWNER-01)."""
        if time.monotonic()<self.rest.get("owner",0): return None
        c = self.c; o = c.s.ok("owners/next",token=c.worker)
        if not o["agent"]: return None
        try: fake,way = c.ways.fake("claude","owner"),c.ways.gateway("claude",o["model"])
        except Off: return None
        self.now = f"owner {o['agent']}",0
        return self.bring("owner",f"owners/{o['agent']}/begin",lambda held:(f"owners/runs/{held['run']}",f"{o['agent']}, run {held['run']}"),fake,way)
    def draft(self):
        """Bring the draft of an application that the owner asked for, if one may go now (JOB-24)."""
        if time.monotonic()<self.rest.get("draft",0): return None
        c = self.c; d = c.s.ok("job-search/drafts/next",token=c.worker)
        if not d["draft"]: return None
        try: fake,way = c.ways.fake("claude","draft"),c.ways.gateway("claude",d["model"])
        except Off: return None
        self.now = f"draft {d['draft']}",0; path = f"job-search/drafts/runs/{d['draft']}"
        return self.bring("draft",path+"/begin",lambda held:(path,f"Draft {d['draft']}"),fake,way,"unsent")
    def bring(self,kind,begin,named,fake,way,early="failed"):
        """Begin a run, ask with the text that Atlas hands out for it, and bring the answer. named: from what began, its path and what to call it."""
        c,rid = self.c,uuid.uuid4().hex; body = dict(provider="claude",**({"real":True} if c.ways.truly else {}))
        def call(path,*a,**k):
            try: return c.s.call(path,*a,token=c.worker,**k)
            except (OSError,ValueError) as e: return 503,dict(detail=str(e) or type(e).__name__)      # ValueError: half an answer, or a page of another program
        rest = lambda:self.rest.update({kind:time.monotonic()+SKIP})      # left alone for a while, so that the other steps get their turn
        code,held = call(begin,body,rid=rid)
        if code>=500: code,held = call(begin,body,rid=rid)      # the same request, so one that did arrive is not begun twice
        if code!=200: rest(); raise RuntimeError(f"{code}: {held.get('detail')}")
        path,name = named(held)
        def sent(): return call(f"{path}/sent?claim={held['claim']}")
        def still(): code,said = sent(); return None if code==200 else str(said.get("detail") or "Atlas did not say yes")      # a yes taken back while the program got ready
        code,text = sent()
        if code!=200: got = dict(outcome="unsent",text=str(text.get("detail"))[:300])      # so that the run is not held against it
        else: got = asking.ask(fake,text["about"],text["text"],held["model"],c.box,way,held["effort"],c.over,still,early)
        if got["outcome"]=="unsent": rest()
        return self.answer(path+"/give",held["claim"],name,got)
    def answer(self,path,claim,name,got):
        """Keep what came back until Atlas has it."""
        stop = got.pop("pause",None); self.count = f"{name}: {got['outcome']}"
        self.owed = [(p,body,uuid.uuid4().hex) for p,body in (("providers/claude/pause",stop),(path,dict(claim=claim,**got))) if body]
        return self.hand(GIVE)
    def hand(self,tries=1):
        """Give Atlas what a question came to. It is kept while Atlas is stopped, busy or away, always as the same request, as the answer cannot be asked for again."""
        no = None
        while self.owed:
            path,body,rid = self.owed[0]
            try: code,said = self.c.s.call(path,body,token=self.c.worker,rid=rid)
            except OSError as e: code,said = 503,dict(detail=str(e))
            if code>=500 or said.get("detail")==STOPPED:
                tries -= 1
                if tries>0 and code>=500: time.sleep(AGAIN); continue
                self.due = 0 if code<500 else time.monotonic()+SEND; raise RuntimeError(f"{self.count}. It is kept for later, {code}: {said.get('detail')}")
            self.owed.pop(0)
            if code!=200: no = f"{self.count}. Atlas did not take it, {code}: {said.get('detail')}"
        if no: raise RuntimeError(no)
        return "question",self.count
    def model(self,agent,version): m = self.c.own(agent,version)["model"]; return {**({"model":m} if m else {}),**({"real":True} if self.c.ways.truly else {})}
    def tell(self,tasks,lacks):
        """Say in Atlas what this computer is missing for a job, and take it back once it is there. Saying it is never worth stopping for."""
        lacks = {t["id"]:lacks[t["id"]][:200] for t in tasks if t["id"] in lacks and t.get("project") and t["status"]!="running"}
        if self.told is None: self.told = {t["id"]:None for t in tasks if t.get("missing") and t["id"] not in lacks}      # perhaps said by this computer before the loop was started again
        for id in [*lacks,*(self.told.keys()-lacks.keys())]:
            if id in lacks and self.told.get(id)==lacks[id]: continue
            code,_ = self.c.s.call(f"tasks/{id}/missing",dict(why=lacks.get(id)),token=self.c.worker)
            if id not in lacks and code<500: del self.told[id]
            elif code==200: self.told[id] = lacks[id]
    def send(self,key):
        """Hand in a verdict. It is kept while Atlas is stopped, busy or away, and dropped when Atlas says no to it."""
        _,review,said = self.kept.pop(key); self.kept[key] = time.monotonic()+SEND,review,said      # last in line
        code,answer = self.c.s.call(f"tasks/{key[0]}/review",review,token=self.c.reviewer)
        if answer.get("detail")==STOPPED: self.kept[key] = 0,review,said
        elif code<500: del self.kept[key]
        if code!=200: raise RuntimeError(f"The verdict on {key[0]} was {'kept for later' if key in self.kept else 'refused'}, {code}: {answer.get('detail')}")
        return "review",said
    def hide(self,text):
        for t in self.secret: text = text.replace(t,"[removed]")
        return text
    def run(self,until=lambda:False,idle=IDLE):
        """Go on for ever, or until told. A step that fails is said and tried again after a wait."""
        last,wait = None,.2
        while not until():
            stepped = False
            try: what,why = self.turn()
            except Exception as e:      # whatever it was, the next look starts afresh
                said = self.hide(f"{type(e).__name__}: {e}")[:300]
                stepped = bool(self.now)      # a step failed, not the look at Atlas, so another may go at once
                if self.now: self.failed[self.now],self.now = (time.monotonic()+(AGAIN if any(f in said for f in FULL) else SKIP),said),None
                what,why = "wait","That did not work: "+said
            if (what,why)!=last: self.say(self.hide(f"{what}: {why}"))
            wait = min(idle,wait*2) if what=="wait" and not stepped else .2
            if what=="wait": time.sleep(wait)
            last = what,why

def main():
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--base",default="http://127.0.0.1:8876"); p.add_argument("--repo",help="a disposable folder for jobs that name no project"); p.add_argument("--checker",default="checker")
    p.add_argument("--pretend",default="ok,corrected",help="what the fake program does on each attempt. The last one repeats")
    p.add_argument("--ttl",type=int,default=20); p.add_argument("--idle",type=float,default=IDLE)
    p.add_argument("--no-checks",action="store_true",help="leave checking, and bringing questions to the advisor, to other loops")
    p.add_argument("--gate",metavar="IMAGE",help="the gateway image by which a program reaches its provider. See gate.Dockerfile")
    p.add_argument("--stand-in",type=isolated.named,help="for a rehearsal: the pretend provider that the gateway leads to, as in isolated.py")
    p.add_argument("--real",action="append",default=[],metavar="PROVIDER",help="run this provider's own program, with --box and --gate. Only claude. See ACTIVATION.md")
    where = p.add_mutually_exclusive_group(required=True)
    where.add_argument("--box",metavar="IMAGE",help="the sandbox image that agents work in. See box.Dockerfile")
    where.add_argument("--no-box",action="store_true",help="rehearse without a sandbox. The pretend AI then runs as you")
    a = p.parse_args()
    keys = [setting(k+"_TOKEN").strip() for k in ("LOOP","WORKER","REVIEWER")]
    if not all(keys): p.error("Set ATLAS_LOOP_TOKEN, ATLAS_WORKER_TOKEN and ATLAS_REVIEWER_TOKEN privately")
    if any(not k.isascii() or not k.isprintable() or " " in k for k in keys): p.error("A token has a space or a character that does not belong in it")
    try:
        way = ways.chosen(a.real,a.box,a.gate,a.stand_in)
        if not a.repo: projects_here.read()
        if a.box:
            with Box(a.box): pass
    except (Off,projects_here.Unknown) as e: sys.exit(str(e))
    signal.signal(signal.SIGTERM,lambda *a:sys.exit(0))      # so what runs is ended too
    try: Loop(Atlas(a.base,keys[0]),a.repo,keys[1],keys[2],a.pretend.split(","),a.checker,a.ttl,lambda text:print(text,flush=True),not a.no_checks,a.box,way,not a.no_checks,True).run(idle=a.idle)
    except KeyboardInterrupt: sys.exit(0)

if __name__=="__main__": main()
