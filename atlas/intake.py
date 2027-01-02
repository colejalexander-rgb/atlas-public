"""One message becomes draft tickets, and one ticket at a time writes to a repository (QUEUE-01).

A trial. The running Atlas does not mount it, so its tables exist only where a test makes them. Nothing here asks a model,
reaches a network or starts anything: a model's answer, the issue tracker and what Git says are handed in.
A draft ticket has a private number, T-n. Published issues are linked to it. The one active ticket holds the repository's place.
"""
import hashlib, json, secrets
from typing import Annotated
from pydantic import Field, ValidationError
import briefs, core, screen, tickets
from core import Strict, fail

MODES = ("together","draft","autonomous")      # who settles the plan. None of them starts a build
FINDS = "atlas-draft"      # begins the line by which a posted issue is found again, so no draft may hold it
POSTING = 600              # seconds for which one try keeps an issue to itself, so that a second press does not post it too
Number = Annotated[int,Field(ge=1,le=12)]
class Group(Strict):
    title:str=Field(min_length=1,max_length=150)
    issues:list[Number]=Field(min_length=1,max_length=12)      # which of the drafts, counted from 1
    after:list[Number]=Field(default=[],max_length=12)         # which of the groups before this one have to be merged first
class Drafts(Strict):
    """What the Product Owner answers to one message."""
    issues:list[tickets.Ticket]=Field(min_length=1,max_length=12)
    groups:list[Group]=Field(min_length=1,max_length=12)

def trial_tables(c):
    """Not named tables: app.py sets up every module with those, and this one is not loaded."""
    c.execute("""CREATE TABLE IF NOT EXISTS intake(ticket INTEGER PRIMARY KEY AUTOINCREMENT, parent INTEGER, repo TEXT NOT NULL, title TEXT NOT NULL, message TEXT NOT NULL,
        mode TEXT NOT NULL DEFAULT 'together', split INTEGER NOT NULL DEFAULT 0, plan TEXT, files TEXT, base TEXT, question TEXT, revision INTEGER NOT NULL DEFAULT 0,
        approved INTEGER, build INTEGER, job TEXT, started TEXT, merged TEXT, release INTEGER NOT NULL DEFAULT 0, done INTEGER NOT NULL DEFAULT 0, why TEXT)""")
    c.execute("CREATE TABLE IF NOT EXISTS intake_after(ticket INTEGER NOT NULL, needs INTEGER NOT NULL, PRIMARY KEY(ticket,needs))")
    c.execute("CREATE TABLE IF NOT EXISTS intake_issues(ticket INTEGER NOT NULL, number INTEGER NOT NULL, body TEXT NOT NULL, line TEXT NOT NULL, link TEXT, posting REAL, PRIMARY KEY(ticket,number))")
    c.execute("CREATE TABLE IF NOT EXISTS intake_filing(ticket INTEGER PRIMARY KEY, mark TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS intake_sessions(session INTEGER PRIMARY KEY AUTOINCREMENT, ticket INTEGER NOT NULL, owner TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS intake_said(seq INTEGER PRIMARY KEY AUTOINCREMENT, ticket INTEGER NOT NULL, session INTEGER, at REAL NOT NULL, words TEXT NOT NULL)")
    # The one-writer rule: a repository has one row or none, so taking the place is one operation that only one can win.
    c.execute("CREATE TABLE IF NOT EXISTS intake_place(repo TEXT PRIMARY KEY, ticket INTEGER NOT NULL UNIQUE)")

def one(c,ticket):
    row = c.execute("SELECT * FROM intake WHERE ticket=?",(ticket,)).fetchone() or fail(404,"No such ticket")
    return dict(zip([x[0] for x in c.execute("SELECT * FROM intake LIMIT 0").description],row))
def save(c,ticket,**values): c.execute(f"UPDATE intake SET {','.join(k+'=?' for k in values)} WHERE ticket=?",(*values.values(),ticket))
def log(c,ticket,words,session=None): c.execute("INSERT INTO intake_said(ticket,session,at,words) VALUES(?,?,?,?)",(ticket,session,core.now(),words))
def working(c,ticket):
    """A ticket that may be planned and built: not the record of a split, and not finished."""
    t = one(c,ticket)
    if t["split"]: fail(409,f"T-{ticket} only records how a message was split. It is not planned or built")
    if t["done"]: fail(409,f"T-{ticket} is done")
    return t

def named(repo): return repo.strip().lower()      # GitHub ignores case, so two spellings are one repository and one place

# Intake
def usable(issue):
    t = tickets.visible(issue) or fail(422,"A part of an issue has no visible text")
    if any(FINDS in x.lower() for x in t.all()): fail(422,f"A draft cannot hold the words {FINDS}")
    return t
def receive(c,repo,message):
    """Keep the message and its ticket number before any model is asked."""
    text = briefs.lines(message)
    if not text or screen.secret(text): fail(422,screen.MESSAGE if text else "Say what should be done")
    return c.execute("INSERT INTO intake(repo,title,message) VALUES(?,?,?)",(named(repo),screen.tidy(text.split("\n")[0])[:80],text)).lastrowid
def draft(c,ticket,answer):
    """The Product Owner's issues, grouped into tickets in order. Returns the tickets. One group keeps the ticket it came from."""
    t = working(c,ticket)
    if t["revision"]: fail(409,"This ticket has a plan already. A new message gets a ticket of its own")
    if c.execute("SELECT 1 FROM intake_issues WHERE ticket IN (SELECT ticket FROM intake WHERE ticket=? OR parent=?)",(ticket,ticket)).fetchone(): fail(409,"The issues are drafted already")
    a = Drafts.model_validate_json(answer)
    if sorted(n for g in a.groups for n in g.issues)!=list(range(1,len(a.issues)+1)): fail(422,"Each issue belongs to exactly one group")
    if any(m>=n for n,g in enumerate(a.groups,1) for m in g.after): fail(422,"A group can wait only for one before it, so that none waits for itself")
    issues = [usable(i) for i in a.issues]
    made = [ticket] if len(a.groups)==1 else [c.execute("INSERT INTO intake(parent,repo,title,message,mode) VALUES(?,?,?,'',?)",(ticket,t["repo"],screen.tidy(g.title),t["mode"])).lastrowid for g in a.groups]
    if len(made)>1: save(c,ticket,split=1); log(c,ticket,"Split into "+", ".join(f"T-{x}" for x in made))
    for new,g in zip(made,a.groups):
        c.executemany("INSERT INTO intake_issues(ticket,number,body,line) VALUES(?,?,?,?)",[(new,n,issues[n-1].model_dump_json(),secrets.token_hex(8)) for n in g.issues])
        c.executemany("INSERT INTO intake_after VALUES(?,?)",[(new,made[m-1]) for m in set(g.after)])
    return made

def public(t,line):
    """The exact title and text of one issue. The last line is how a retry finds an issue that was posted already, by a mark of chance that a stranger cannot guess. Nothing of the message is in it."""
    return dict(title=t["title"],body="\n\n".join([f"What you will notice\n{t['notice']}",f"What happens today\n{t['today']}",
        "How we know it is done\n"+"\n".join(f"{i}. {x}" for i,x in enumerate(t["checks"],1)),f"What stays unchanged\n{t['unchanged']}",f"Size: {t['size']}",f"<!-- {FINDS} {line} -->"]))
def drafted(c,ticket):
    """The issues of a ticket, or of all the tickets that one message was split into."""
    return [dict(ticket=x,number=n,line=line,link=link,**json.loads(body)) for x,n,body,line,link in c.execute(
        "SELECT ticket,number,body,line,link FROM intake_issues WHERE ticket IN (SELECT ticket FROM intake WHERE ticket=? OR parent=?) ORDER BY number",(ticket,ticket))]
def preview(c,ticket):
    """Every word that would be published, and the mark that a yes is for."""
    repo = one(c,ticket)["repo"]; issues = []
    for d in drafted(c,ticket):
        if no := tickets.private(d): fail(422,f"Issue {d['number']}: {no}")
        issues.append(dict(public(d,d["line"]),ticket=d["ticket"],number=d["number"]))
    if not issues: fail(409,"There is nothing drafted")
    return dict(repository=repo,issues=issues,mark=hashlib.sha256(core.stringify([repo,[(i["title"],i["body"]) for i in issues]]).encode()).hexdigest()[:16])
def change(c,ticket,number,issue):
    """The owner rewrites a draft. The mark changes with it, so an earlier yes no longer counts."""
    new = usable(tickets.Ticket(**issue)); t = one(c,ticket)
    if holder(c,t["repo"])==ticket or t["merged"]: fail(409,"This ticket is built already")
    if not c.execute("UPDATE intake_issues SET body=? WHERE ticket=? AND number=? AND link IS NULL AND posting IS NULL",(new.model_dump_json(),ticket,number)).rowcount: fail(409,"No such draft, or it is published, or a post of it may be out. Look for it first")
    if t["revision"]:
        job_for(c,t,t["plan"],t["base"],t["revision"]+1)      # the checks are part of the job, so a draft that no longer fits is not kept
        save(c,ticket,revision=t["revision"]+1); log(c,ticket,f"Draft {number} changed, so the plan needs its yes again")
def approve_filing(c,ticket,mark):
    if preview(c,ticket)["mark"]!=mark: fail(409,"The text changed. Look again")
    c.execute("INSERT OR REPLACE INTO intake_filing VALUES(?,?)",(ticket,mark))
def publish(ticket,tracker):
    """Post what was approved. The tracker is handed in: find(repository,line) gives the link of an issue of the posting account whose text holds that line, post(repository,title,body) makes one.
    Each issue is kept for this try and read again right before it goes out, and its link is kept as soon as it is known. A post whose answer was lost is found on the next try."""
    out,numbers = dict(filed=[],failed=[]),None
    while True:
        with core.store() as c:
            now = preview(c,ticket)
            if c.execute("SELECT mark FROM intake_filing WHERE ticket=?",(ticket,)).fetchone()!=(now["mark"],): fail(409,"This text was not approved. Look at it and say yes")
            if numbers is None: numbers = [i["number"] for i in now["issues"]]
            i,link,posting = None,None,None
            while numbers and i is None:
                n = numbers.pop(0); i = next(x for x in now["issues"] if x["number"]==n)
                link,posting = c.execute("SELECT link,posting FROM intake_issues WHERE ticket=? AND number=?",(i["ticket"],n)).fetchone()
                if link: i = None
            if i is None: return out
            if posting is not None and posting>=core.now()-POSTING: out["failed"].append(i["number"]); return out      # another try has it
            mine,key = core.now(),(i["ticket"],i["number"])      # posting: when a try holds it, 0 when a post may be out and nobody holds it
            c.execute("UPDATE intake_issues SET posting=? WHERE ticket=? AND number=?",(mine,*key))
        link = None
        try: link = tracker.find(now["repository"],i["body"].rsplit("\n",1)[1]) or tracker.post(now["repository"],i["title"],i["body"])
        except (OSError,TimeoutError): out["failed"].append(i["number"]); return out
        finally:
            with core.store() as c:
                if link: c.execute("UPDATE intake_issues SET link=?,posting=NULL WHERE ticket=? AND number=? AND link IS NULL",(link,*key))
                else: c.execute("UPDATE intake_issues SET posting=0 WHERE ticket=? AND number=? AND link IS NULL AND posting=?",(*key,mine))      # a later try's hold is left alone
        out["filed"].append(i["number"])

def look(ticket,number,tracker):
    """Settle a post whose answer was lost, so that a draft is changed only when its old text is known not to be out."""
    with core.store() as c:
        repo = one(c,ticket)["repo"]
        line,posting = c.execute("SELECT line,posting FROM intake_issues WHERE ticket=? AND number=?",(ticket,number)).fetchone() or fail(404,"No such draft")
        if posting is not None and posting>=core.now()-POSTING: fail(409,"A try is posting it now")
    link = tracker.find(repo,f"<!-- {FINDS} {line} -->")
    with core.store() as c: c.execute("UPDATE intake_issues SET link=coalesce(link,?),posting=NULL WHERE ticket=? AND number=?",(link,ticket,number))
    return link

# Planning
def open_session(c,ticket,owner):
    """A session belongs to one ticket for as long as it exists."""
    working(c,ticket); return c.execute("INSERT INTO intake_sessions(ticket,owner) VALUES(?,?)",(ticket,owner)).lastrowid
def bound(c,session,ticket):
    if c.execute("SELECT ticket FROM intake_sessions WHERE session=?",(session,)).fetchone()!=(ticket,): fail(403,"This session belongs to another ticket")
def say(c,session,ticket,words): bound(c,session,ticket); log(c,ticket,briefs.lines(words),session)
def history(c,session): return [w for w, in c.execute("SELECT words FROM intake_said WHERE session=? ORDER BY seq",(session,))]
def set_mode(c,ticket,mode):
    if mode not in MODES: fail(422,"Choose together, draft or autonomous")
    working(c,ticket); save(c,ticket,mode=mode); log(c,ticket,"Planning is "+mode)
def write_plan(c,session,ticket,text,files,base,question=None):
    """A new revision of the plan. A yes given to the one before it no longer counts, for the plan or for the build."""
    bound(c,session,ticket); t = working(c,ticket)
    if holder(c,t["repo"])==ticket: fail(409,"This ticket is being built. Stop the work before its plan changes")
    if t["merged"]: fail(409,f"T-{ticket} is merged already")
    if not briefs.lines(text): fail(422,"The plan has no visible text")
    job_for(c,t,briefs.lines(text),base,t["revision"]+1)      # what cannot become a job is refused now and not after two yeses
    save(c,ticket,plan=briefs.lines(text),files=core.stringify(sorted(set(files))),base=base,question=question,revision=t["revision"]+1,why=None)
    log(c,ticket,f"Plan {t['revision']+1} written",session); return t["revision"]+1
def ready(t):
    """Whether the plan is settled. An open question always waits for the owner. Autonomous planning needs no yes for the plan itself."""
    return bool(t["revision"] and not t["question"] and (t["approved"]==t["revision"] or t["mode"]=="autonomous"))
def exact(c,ticket,revision):
    t = working(c,ticket)
    if t["revision"]!=revision: fail(409,"The plan changed. Look at it again")
    return t
def approve_plan(c,ticket,revision):
    if q := exact(c,ticket,revision)["question"]: fail(409,f"Answer the question first: {q}")
    save(c,ticket,approved=revision); log(c,ticket,f"The owner approved plan {revision}")
def approve_build(c,ticket,revision):
    """The separate yes to build exactly this plan."""
    if not ready(exact(c,ticket,revision)): fail(409,"The plan is not ready")
    save(c,ticket,build=revision); log(c,ticket,f"The owner said to build plan {revision}")

# One writer
def job_for(c,t,plan,head,revision):
    """The job as the worker gets it: where to start, the plan and what will be checked."""
    checks = "".join(f"\n\n{d['title']}\n"+"\n".join(f"- {x}" for x in d["checks"]) for d in drafted(c,t["ticket"]))
    details = f"Repository {t['repo']}. Start from commit {head}.\n\n{plan}{checks}"
    try: job = core.NewTask(request_id=f"intake-{t['ticket']}",id=f"intake-{t['ticket']}-{revision}",title=t["title"],needs_review=True,details=details)
    except ValidationError: fail(422,"The plan and its checks are too long for one job, or the title cannot be used. Make the ticket smaller")
    briefs.check(job); return job
def back(c,ticket,why):
    """Free the place and hand the plan back to its owner."""
    t = one(c,ticket); c.execute("DELETE FROM intake_place WHERE ticket=?",(ticket,))
    save(c,ticket,job=None,started=None,approved=None,build=None,revision=t["revision"]+1,question="Does the plan still fit?",why=why); log(c,ticket,why)
def result(c,t):
    """The commit of the job's latest result."""
    return next((x for x, in c.execute("SELECT commit_id FROM results WHERE task=? ORDER BY number DESC LIMIT 1",(t["job"],))),None)
def foreign(c,t):
    """Whether the job's latest result was made from another state of the code than the one it was given."""
    row = c.execute("SELECT base FROM results WHERE task=? ORDER BY number DESC LIMIT 1",(t["job"],)).fetchone()
    return bool(row and row[0]!=t["started"])
def holder(c,repo): return next((x for x, in c.execute("SELECT ticket FROM intake_place WHERE repo=?",(repo,))),None)
def unmet(c,ticket): return [f"T-{n}" for n, in c.execute("SELECT needs FROM intake_after JOIN intake ON intake.ticket=needs WHERE intake_after.ticket=? AND merged IS NULL ORDER BY needs",(ticket,))]
def next_up(c,repo):
    """The ticket that should start now, or None. Plain code reads stored facts, so waiting costs nothing."""
    repo = named(repo)
    if holder(c,repo): return None
    for x, in c.execute("SELECT ticket FROM intake WHERE repo=? AND split=0 AND merged IS NULL ORDER BY ticket",(repo,)):
        t = one(c,x)
        if t["build"]==t["revision"] and ready(t) and not unmet(c,x): return x
    return None
def claim(c,ticket,head,changed):
    """Take the repository's place for a ticket and make its job. head is where the shared branch stands, changed the files that differ from the plan's base.
    Returns the job, or None when the code moved where the plan works, and the plan goes back to its owner."""
    t = working(c,ticket)
    if t["merged"]: fail(409,f"T-{ticket} is merged already")
    if not ready(t) or t["build"]!=t["revision"]: fail(409,"Nobody said yes to building this plan")
    if need := unmet(c,ticket): fail(409,"Waiting for "+", ".join(need))
    if not c.execute("INSERT OR IGNORE INTO intake_place VALUES(?,?)",(t["repo"],ticket)).rowcount: fail(409,f"T-{holder(c,t['repo'])} holds {t['repo']}")
    if stale := sorted(set(json.loads(t["files"]))&set(changed)): return back(c,ticket,"The code changed where this plan works: "+", ".join(stale))
    job = job_for(c,t,t["plan"],head,t["revision"]); core.add_task(c,"atlas",job)
    save(c,ticket,job=job.id,started=head,why=None); log(c,ticket,f"Building from {head[:12]}"); return job.id
def merged(c,ticket,branch):
    """branch: the commits the shared branch holds, newest first. Only an accepted result that is among them frees the place."""
    t = working(c,ticket)
    if holder(c,t["repo"])!=ticket or core.task(c,t["job"])["status"]!="accepted": fail(409,"Only an accepted result of the ticket that holds the place can be merged")
    if foreign(c,t): fail(409,"The result was made from another state of the code")
    if result(c,t) not in branch: fail(409,"The shared branch does not hold the accepted result")
    head = branch[0]; save(c,ticket,merged=head); c.execute("DELETE FROM intake_place WHERE ticket=?",(ticket,)); log(c,ticket,f"Merged at {head[:12]}")

def stop(c,ticket,branch):
    """Give the place back when its job cannot go on: cancelled, which ends its worker's lease, or accepted and not on the shared branch, whose commits are given."""
    t = working(c,ticket)
    if holder(c,t["repo"])!=ticket: fail(409,"This ticket does not hold the repository")
    status = core.task(c,t["job"])["status"]
    if status=="accepted" and not foreign(c,t) and result(c,t) in branch: fail(409,"The result is on the shared branch. Record it as merged")
    if status not in ("accepted","cancelled"): fail(409,"Cancel the job first")
    back(c,ticket,"Stopped, and the place is free")

# Delivery
def approve_release(c,ticket):
    if not working(c,ticket)["merged"]: fail(409,"There is nothing merged to release")
    save(c,ticket,release=1); log(c,ticket,"The owner approved the release")
def verify(c,ticket,installed):
    """installed: the commits the running version holds. A merge alone never counts as live."""
    t = working(c,ticket)
    if not t["release"]: fail(409,"The release is held until the owner says yes")
    if t["merged"] not in installed: save(c,ticket,why="The installed version does not hold this change"); return False
    save(c,ticket,done=1,why=None); log(c,ticket,"Seen in the installed version"); return True

def shown(c,t):
    """(phase, agent, activity, why), each worked out from what is stored."""
    if t["split"]: return "Split","","Done","Its work is in the tickets it was split into"
    if t["done"]: return "Done","","Done","Seen in the installed version"
    if t["merged"]:
        if not t["release"]: return "Releasing","Updater","Waiting for the owner","Approve the release"
        return "Releasing","Updater","Blocked" if t["why"] else "Queued",t["why"] or "The installed version has not been checked"
    if holder(c,t["repo"])==t["ticket"]:
        job = core.task(c,t["job"]); status = job["status"]
        if status=="cancelled": return "Implementing","","Waiting for the owner","The job was cancelled. Stop this ticket to free the repository"
        if job["held"]: return "Implementing","","Waiting for the owner",job["held"]
        if status in ("review","accepted") and foreign(c,t): return "Reviewing","","Waiting for the owner","The result was made from another state of the code. Cancel or stop this ticket"
        if status=="running": return "Implementing","Implementer","Running","Holds the repository"
        if status=="failed": return "Implementing","Implementer","Queued","The try failed or the review asked for changes. Holds the repository"
        if status=="accepted": return "Reviewing","","Queued","Accepted, waits to be merged. Stop this ticket if it cannot be"
        if status=="review": return ("Reviewing","","Waiting for the owner","Accept the reviewed result") if job["review"]=="approved" else ("Reviewing","Reviewer","Queued","Waits for a review")
        return "Implementing","Implementer","Queued","Waits for a worker"
    if not t["revision"]: return "Planning","Product Owner","Queued","No plan yet"
    if t["question"]: return "Planning","Product Owner","Waiting for the owner",(t["why"]+". " if t["why"] else "")+t["question"]
    if not ready(t): return "Planning","Product Owner","Waiting for the owner",f"Approve plan {t['revision']}"
    if t["build"]!=t["revision"]: return "Planning","Product Owner","Waiting for the owner","Say yes to building it"
    if need := unmet(c,t["ticket"]): return "Planning","","Blocked","Waits for "+", ".join(need)
    if other := holder(c,t["repo"]): return "Planning","","Queued",f"T-{other} holds the repository"
    first = next_up(c,t["repo"])
    return "Planning","","Queued","Next to start" if first==t["ticket"] else f"Goes after T-{first}"
def board(c,repo):
    return [dict(ticket=x,title=t["title"],**dict(zip(("phase","agent","activity","why"),shown(c,t)))) for x, in c.execute("SELECT ticket FROM intake WHERE repo=? ORDER BY ticket",(named(repo),)).fetchall() for t in [one(c,x)]]
