"""Development features: what was agreed, what is proven and what still blocks it. Reading, a sample and removal.

Specs stay in Git and private context in Docs. Atlas keeps references and a history that is only added to. Stage and
blockers are worked out from that history with the same rules as tools/check.py, and never stored.

  python features.py remove DATABASE HISTORY.json     save the history to a new file, then take these tables out
"""
import json, re, sqlite3, sys
from collections import Counter,defaultdict
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from fastapi import APIRouter, Header
import core, rules, usage, work_list, workflow
from core import Request, authenticate, fail, mutate, store, stringify

router = APIRouter(prefix="/v1/features")
VERSION = 1
WHO = {"implementer":"Implementer","reviewer":"Independent reviewer","owner":"Owner"}

def tables(c):
    c.execute("CREATE TABLE IF NOT EXISTS schema_parts(name TEXT PRIMARY KEY, version INTEGER NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS features(id TEXT PRIMARY KEY, revision INTEGER NOT NULL)")
    c.execute("""CREATE TABLE IF NOT EXISTS feature_events(feature TEXT NOT NULL, seq INTEGER NOT NULL, at REAL NOT NULL, actor TEXT NOT NULL,
        kind TEXT NOT NULL, spec_version INTEGER NOT NULL, commit_id TEXT, data TEXT NOT NULL, PRIMARY KEY(feature,seq))""")
    c.execute("INSERT OR IGNORE INTO schema_parts VALUES('features',?)",(VERSION,))
def current(c):
    row = c.execute("SELECT version FROM schema_parts WHERE name='features'").fetchone()
    if not row: fail(409,"The feature history was taken out. Restart Atlas to start a new one")
    if row[0]!=VERSION: fail(409,"This history was written by another version of Atlas")

evidence = rules.reference

def add(c,id,actor,kind,version,commit=None,**data):
    seq = c.execute("SELECT coalesce(max(seq),0)+1 FROM feature_events WHERE feature=?",(id,)).fetchone()[0]
    c.execute("INSERT INTO feature_events VALUES(?,?,?,?,?,?,?,?)",(id,seq,core.now(),actor,kind,version,commit,stringify(data)))
    if seq==1: c.execute("INSERT INTO features VALUES(?,1)",(id,))
    else: c.execute("UPDATE features SET revision=revision+1 WHERE id=?",(id,))
def events(c,id):
    return [dict(seq=n,at=t,actor=a,kind=k,version=v,commit=h,**json.loads(d)) for n,t,a,k,v,h,d in
            c.execute("SELECT seq,at,actor,kind,spec_version,commit_id,data FROM feature_events WHERE feature=? ORDER BY seq",(id,))]

def record(history):
    """The history as one record for the shared rules. Only what was given for the current spec version, and since the
    current commit was recorded, counts. Going back to an earlier commit is a new start, so what was given for it then
    is kept in view with no commit."""
    agreed = [e for e in history if e["kind"]=="agreed"][-1]
    now = [e for e in history if e["version"]==agreed["version"]]
    last = lambda kind,rows=history: next((e for e in reversed(rows) if e["kind"]==kind),None)
    work,review,owner = last("work"),last("review",now),last("owner",now)
    since = work["seq"] if work else 0
    given = lambda e: None if e["seq"]<since and e["commit"]==work["commit"] else e["commit"]
    settled = {}
    for e in now:
        if e["kind"]=="deviation-accepted": settled[e["number"]] = given(e)
    r = {k:agreed[k] for k in ("request","scope","exclusions","spec","baseline","criteria","tasks","rollback_plan")}
    r.update(author=work and work["actor"],commit=work and work["commit"],checks={},review={},
        deviations=[dict(number=e["number"],reason=e["reason"],evidence=e["evidence"],owner_accepted_commit=settled.get(e["number"])) for e in history if e["kind"]=="deviation"],
        demo=(last("demo") or {}).get("evidence"),handoff=(last("handoff") or {}).get("note"),
        owner_accepted_commit=given(owner) if owner and owner["decision"]=="accepted" else None)
    for e in now:
        if e["kind"]=="check": r["checks"][e["criterion"]] = {**{k:e[k] for k in ("actual","evidence","status","environment")},"commit":given(e),"by":e["actor"],"at":e["at"]}
    if review: r["review"] = dict(by=review["actor"],commit=given(review),approved=review["approved"],evidence=review["evidence"],at=review["at"])
    for kind in ("deployment","rollback"):
        if e := last(kind): r[kind] = {k:e[k] for k in ("live_evidence","prior_commit","from_commit") if k in e}|dict(commit=e["commit"])
    return r
def judge(r,release=False): return rules.blockers(r,r.get("commit"),set(r["criteria"]),r["baseline"],bool(r["criteria"]),evidence,release)

def explain(r,name):
    """A blocker in plain words, and whose turn it is."""
    if name in r["criteria"]:
        got = r["checks"].get(name)
        why = "has no result yet" if not got else "has a result from before this commit was recorded again" if not got["commit"] else "has a result for an older commit" if got["commit"]!=r["commit"] else {"failed":"failed","skipped":"was skipped"}.get(got["status"],"needs evidence that can count")
        return f"{name} {why}","implementer"
    if name=="independent review":
        v = r["review"]
        return ("No independent review yet" if not v else "The review was made before this commit was recorded again" if not v["commit"] else "The review was for an older commit" if v["commit"]!=r["commit"] else "The reviewer asked for changes" if not v["approved"]
                else "The author cannot be the reviewer"),"implementer" if v and v["commit"]==r["commit"] and not v["approved"] else "reviewer"
    return {"implementation":("No commit is recorded","implementer"),"owner decision":("The owner has not accepted this commit","owner"),"unresolved deviations":("A deviation needs the owner's decision","owner"),
            "demo":("No demonstration is recorded","implementer"),"handoff":("No handoff is recorded","implementer"),"author":("No implementer is recorded","implementer")}.get(name,(f"The agreed {name.replace('_',' ')} is missing","owner"))

def stage(r,history,stops):
    done = next((e for e in reversed(history) if e["kind"]=="completed"),None)
    if not stops: return "complete" if done and done["seq"]>max(e["seq"] for e in history if e["kind"]=="work") and done["version"]==history_version(history) else "accepted"
    if not r["commit"]: return "agreed"
    if stops==["owner decision"]: return "waiting for the owner"
    if done: return "reopened"
    waiting = {who for name in stops for _,who in [explain(r,name)] if name!="owner decision"}
    return "waiting for review" if waiting=={"reviewer"} else "waiting for the owner" if waiting=={"owner"} else "in progress"
def history_version(history): return max(e["version"] for e in history)

def outdated(c,r,history):
    """The jobs of the feature whose result is not the accepted state of things any more, so that no proof or approval of the
    current commit rests on it: opened again, sent back, tried again since that commit was recorded, or made from a result that was.
    A job counts when a passed try of it names a commit of this feature. Where no try names the current one, nothing says
    which job made it, so each of them counts. Recording a new commit, or passing again with the same one, settles it.
    Not covered: a job that is cancelled although no try of it ever named a commit, because nothing ties it to one."""
    if not r["commit"]: return []
    work = [e for e in history if e["kind"]=="work"]; since = work[-1]["at"]; commits = {e["commit"] for e in work}; found = {}
    names = lambda commit,full: bool(commit) and len(commit)>=7 and full.startswith(commit)
    for t in r["tasks"]:
        job = c.execute("SELECT status FROM tasks WHERE id=?",(t,)).fetchone()
        if job: found[t] = job[0],c.execute("SELECT number,outcome,commit_id,recorded_at FROM attempts WHERE task=? ORDER BY number",(t,)).fetchall()
    known = any(names(h,r["commit"]) for _,tries in found.values() for _,_,h,_ in tries)
    def old(status,tries,t):
        passed = [(n,h,at) for n,o,h,at in tries if o=="passed"]; mine = [n for n,h,_ in passed if any(names(h,x) for x in commits)]
        now = [n for n,_,h,_ in tries if names(h,r["commit"])]
        if status=="cancelled": return bool(set(now)&set(mine))      # an accepted job cannot be cancelled, so its result was taken back
        if known and not mine and not now: return False      # a branch of its own
        before = [n for n,_,at in passed if at is None or at<=since]; base = max([*mine,*before],default=None) or min([n for n,_,_ in passed],default=None)      # else the first pass after it, or a retry would vouch for itself
        if base is None: base = max(now,default=None); return base is not None and any(not i["current"] for i in workflow.pinned(c,t,base))
        return status in ("ready","failed","running") or any(n>base and at is not None and at>since for n,_,_,at in tries) or any(not i["current"] for i in workflow.pinned(c,t,base))
    return [t for t,(status,tries) in found.items() if old(status,tries,t)]
def told_late(late): return dict(name="outdated inputs",text=f"{', '.join(late)}: opened again, tried again or sent back, or made from a result that was. Then record the new commit, or pass the job again naming this one",who="implementer")

def behind(c,tasks,sent):
    """The feature's jobs, and what they wait for, that were closed too long ago for the overview."""
    needed = c.execute("SELECT needs FROM task_needs WHERE task IN (SELECT value FROM json_each(?)) ORDER BY rowid",(json.dumps(tasks),)).fetchall()
    return [t for t in dict.fromkeys([*tasks,*(n for n, in needed)]) if t not in sent and c.execute("SELECT 1 FROM tasks WHERE id=?",(t,)).fetchone()]

def show(c,id,attempts,typed,sent=()):
    history = events(c,id); r = record(history); stops = judge(r); late = outdated(c,r,history); agreed = next(e for e in reversed(history) if e["kind"]=="agreed")
    told = [dict(zip(("text","who"),explain(r,name)),name=name) for name in stops]+([told_late(late)] if late else [])
    # attempts is keyed by job, so that showing a feature does not look through every attempt there is.
    order = ["implementer","reviewer","owner"]; turn = min(told,key=lambda b:(b["name"]=="owner decision",order.index(b["who"]),b["name"] not in ("outdated inputs","implementation"),(r["checks"].get(b["name"]) or {}).get("status")!="failed",b["name"] not in r["criteria"])) if told else None
    mine = [a for t in sorted(set(r["tasks"])) for a in attempts.get(t,())]; owner = next((e for e in reversed(history) if e["kind"]=="owner"),None)
    real = [a for a in mine if not a["simulated"]]      # their tokens are never added to the pretend ones
    at = stage(r,history,stops)
    if late: at = "reopened" if at in ("accepted","complete","reopened") else "in progress"
    total = lambda rows,key: None if not rows or any(a[key] is None for a in rows) else sum(a[key] for a in rows)
    return dict(id=id,revision=c.execute("SELECT revision FROM features WHERE id=?",(id,)).fetchone()[0],title=agreed["title"],version=agreed["version"],simulated=agreed.get("simulated",True),
        branch=agreed.get("branch"),pr=agreed.get("pr"),stage=at,outdated=late,blockers=told,next=f"{WHO[turn['who']]}: {turn['text']}" if turn else "Nothing blocks completion",
        criteria=[dict(id=k,expected=v,result=r["checks"].get(k),counts=k not in stops) for k,v in r["criteria"].items()],
        **{k:r[k] for k in ("request","scope","exclusions","spec","baseline","tasks","rollback_plan","author","commit","review","deviations","demo","handoff")},
        owner=owner and dict(decision=owner["decision"],commit=owner["commit"],at=owner["at"],counts=r["owner_accepted_commit"]==r["commit"]),
        deployment=r.get("deployment"),rollback=r.get("rollback"),release_blockers=[b for b in judge(r,True) if b not in stops or b in r["criteria"]],
        attempts=[{k:a[k] for k in ("task","number","provider","model","effort","outcome","evidence","commit","duration_ms","recorder","simulated")} for a in mine],
        jobs={k:v for k,v in work_list.jobs(c,behind(c,r["tasks"],sent)).items() if k!="reviews"},
        usage=dict(simulated_attempts=len(mine)-len(real),real_attempts=len(real),**{k:total(real or mine,k) for k in usage.TOKENS},typed_entries=sum(typed.get(t,0) for t in set(r["tasks"])),estimate_cents=None,observed_cost_cents=None),
        history=[dict(seq=e["seq"],at=e["at"],actor=e["actor"],kind=e["kind"],version=e["version"],commit=e["commit"],about=e.get("criterion") or e.get("decision") or e.get("status"),**{k:e[k] for k in ("status","actual","evidence","approved") if k in e}) for e in history])

ATTEMPT = ("task","number","provider","model","effort","outcome","evidence","fresh_tokens","cached_tokens","output_tokens","duration_ms","commit","recorder","simulated")
@router.get("")
def features(authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"read"); current(c)
        attempts = [dict(zip(ATTEMPT,r)) for r in c.execute("SELECT task,number,provider,model,effort,outcome,evidence,fresh_tokens,cached_tokens,output_tokens,duration_ms,commit_id,recorder,simulated FROM attempts ORDER BY task,number")]
        typed,sent = Counter(e["task"] for e in usage.view(c,[])["typed"]),set(work_list.current(c))
        by_task = defaultdict(list)
        for a in attempts: by_task[a["task"]].append(a)
        return dict(simulated=True,features=[show(c,i,by_task,typed,sent) for i, in c.execute("SELECT id FROM features ORDER BY id").fetchall()])

# JOB-02 as it stood on 28 December 2026: built and tested, not yet reviewed. The actors are made up.
JOB02 = dict(title="Overdue and due-today follow-ups",request="Issue 17",scope="Job Search shows which follow-ups are late and which are due today for a stated date.",
    exclusions="Live records, outreach, reminders, a date picker, stage or scoring changes",spec="docs/ai/specs/JOB-02.md",baseline="ebaecbf3a576",branch="claude/job-02-followups",
    pr="https://github.com/colejalexander-rgb/Atlas/pull/21",tasks=["job-02-sample"],rollback_plan="Revert the implementation commits. No data to restore",
    criteria={"JOB-1":"The spec is committed before any code, and a changed spec is refused","JOB-2":"One overdue, one due today, a later one in neither, no job twice",
              "JOB-3":"1 and 1 on 2027-01-04, 0 and 0 on 2027-01-02, at four widths in both themes","JOB-4":"ChatGPT compares the whole diff, and a new commit reopens the review","JOB-5":"A fresh assistant can continue from the handoff"})
SAMPLE_COMMIT = "8afb4cdc574c957a560deb3743ec2ac914965d7bcc4a4997a78560b639ccfae5"
@router.post("/sample")
def sample(req:Request,authorization:str|None=Header(None)):
    def op(c,actor):
        current(c); id = "JOB-02"
        if c.execute("SELECT 1 FROM features WHERE id=?",(id,)).fetchone() or c.execute("SELECT 1 FROM tasks WHERE id='job-02-sample'").fetchone(): fail(409,"The sample is already here")
        c.execute("INSERT INTO tasks(id,title,revision,status,needs_review) VALUES('job-02-sample','Sample: split due follow-ups',3,'review',1)")
        for n,(outcome,said) in enumerate((("failed","The new tests failed before the change, as intended"),("passed","26 Job Search tests passed")),1):
            c.execute("INSERT INTO attempts(task,number,provider,outcome,evidence,simulated,commit_id,command,recorder,recorded_at) VALUES('job-02-sample',?,'claude',?,?,1,?,'python -m unittest','sample implementer',?)",(n,outcome,said,SAMPLE_COMMIT if n==2 else None,core.now()))
        add(c,id,"owner","agreed",1,simulated=True,**JOB02); add(c,id,"sample implementer","work",1,SAMPLE_COMMIT)
        for k,actual,where in (("JOB-1","The checker compares the text with ebaecbf3a576","tools/test_process.py"),("JOB-2","1 overdue, 1 due today, later one in neither","apps/jobs/test_followups.py"),("JOB-3","Same counts in all 16 views","atlas/smoke_followups.py")):
            add(c,id,"sample implementer","check",1,SAMPLE_COMMIT,criterion=k,actual=actual,evidence=where,status="pass",environment="simulation")
        add(c,id,"sample implementer","demo",1,SAMPLE_COMMIT,evidence="atlas/smoke_followups.py"); add(c,id,"sample implementer","handoff",1,SAMPLE_COMMIT,note="Claude-Handoff-11")
        return dict(id=id,revision=c.execute("SELECT revision FROM features WHERE id=?",(id,)).fetchone()[0])
    return mutate(authorization,"owner","feature-sample",req,op)

def remove(database,out):
    """Save the history, then drop only these tables, in one transaction."""
    with closing(sqlite3.connect(Path(database).resolve().as_uri()+"?mode=rw",uri=True)) as c, c:
        c.execute("BEGIN IMMEDIATE")
        rows = [dict(zip(("feature","seq","at","actor","kind","spec_version","commit","data"),r)) for r in c.execute("SELECT * FROM feature_events ORDER BY feature,seq")]
        with open(out,"x",encoding="utf-8") as f: json.dump(dict(version=VERSION,saved=datetime.now(timezone.utc).isoformat(),events=rows),f,indent=1)
        for t in ("feature_events","features"): c.execute("DROP TABLE "+t)
        c.execute("DELETE FROM schema_parts WHERE name='features'")
    return len(rows)

if __name__=="__main__":
    if len(sys.argv)!=4 or sys.argv[1]!="remove": sys.exit(__doc__)
    try: print(f"Saved {remove(*sys.argv[2:])} entries and removed the tables")
    except (OSError,sqlite3.Error) as e: sys.exit(f"Nothing was removed: {e}")
