"""Tickets: what a Product Owner proposes. Only the owner makes a job of one, and only after the private check (OWNER-01)."""
import json, unicodedata
from html import unescape
from itertools import count
from urllib.parse import unquote
from typing import Annotated, ClassVar, Literal
from fastapi import APIRouter, Header
from pydantic import Field
import advisors, briefs, core, isolated, screen, shapes
from core import Named, NewTask, Request, Rev, Strict, authenticate, fail, mutate, store
from services import Id

router = APIRouter(prefix="/v1/tickets")
WAITING = 10      # proposals that may wait for the owner
KEPT = 50
Part = Annotated[str,Field(min_length=1,max_length=1000)]
class Ticket(Strict):
    title:str=Field(min_length=1,max_length=150)
    notice:Part
    today:Part
    checks:list[Annotated[str,Field(min_length=1,max_length=500)]]=Field(min_length=2,max_length=5)
    unchanged:Part
    size:Literal["small","large"]
    def all(self): return [self.title,self.notice,self.today,*self.checks,self.unchanged]
NAMES = dict(title="its title",notice="what you will notice",today="what happens today",unchanged="what stays unchanged")

def tables(c):
    # state: proposed, approved or turned down. why is the owner's reason, which is for the owner alone.
    c.execute("""CREATE TABLE IF NOT EXISTS tickets(seq INTEGER PRIMARY KEY AUTOINCREMENT, agent TEXT NOT NULL, run INTEGER NOT NULL, revision INTEGER NOT NULL, body TEXT NOT NULL, state TEXT NOT NULL,
        at REAL NOT NULL, decided REAL, why TEXT, task TEXT)""")
COLS = ("seq","agent","run","revision","body","state","at","decided","why","task")
def rows(c,where,*args): return [show(dict(zip(COLS,r))) for r in c.execute(f"SELECT {','.join(COLS)} FROM tickets WHERE {where}",args).fetchall()]
def show(t):
    body = json.loads(t.pop("body")); return dict(ticket=t.pop("seq"),**{k:body[k] for k in Ticket.model_fields},**{{"at":"at_epoch","decided":"decided_epoch"}.get(k,k):v for k,v in t.items()})
def of(c,agent): return rows(c,"agent=? ORDER BY seq DESC LIMIT ?",agent,KEPT)
def waiting(c,agent): return rows(c,"agent=? AND state='proposed' ORDER BY seq",agent)
def visible(t):
    """The ticket with only what can be seen, or None where a part has nothing left."""
    line = lambda x:screen.tidy(advisors.clean(x))
    t = t.model_copy(update=dict(title=line(t.title),checks=[line(x) for x in t.checks],**{k:briefs.lines(advisors.clean(getattr(t,k))) for k in ("notice","today","unchanged")}))
    return t if all(t.all()) else None
def propose(c,agent,run,given):
    """Keep what fits. Returns how many did not."""
    room = max(0,WAITING-len(waiting(c,agent)))
    for t in given[:room]:
        if t := visible(t): c.execute("INSERT INTO tickets(agent,run,revision,body,state,at) VALUES(?,?,1,?,'proposed',?)",(agent,run,t.model_dump_json(),core.now()))
    return len(given[room:])

def private(t):
    """Why this may not become public work, naming the part and never the word, or None. The joined text catches what is split over two parts."""
    parts = [(NAMES[k],t[k]) for k in NAMES]+[(f"check {n}",x) for n,x in enumerate(t["checks"],1)]
    for where,text in [*parts,("the ticket as a whole"," ".join(x for _,x in parts))]:
        plain = unicodedata.normalize("NFKC",unescape(unquote(text)))      # as a reader sees it, and once more without line breaks
        if no := advisors.private(text,None) or advisors.private(plain,None): return no if no==advisors.NO_WORDS else f"{where[0].upper()+where[1:]} holds something from your private list. Change it first"
        for line in [*text.split("\n"),*plain.split("\n"),plain.replace("\n","")]:
            if found := shapes.reasons(line): return f"{where[0].upper()+where[1:]} holds {found[0]}. Change it first"
def written(t):
    """The job's details. The agent that does it learns nothing of the area's records."""
    return "\n\n".join(["This began as a proposal that the owner approved.",f"What the person will notice\n{t['notice']}",f"What happens today\n{t['today']}",
        "How we know it is done\n"+"\n".join(f"{n}. {x}" for n,x in enumerate(t["checks"],1)),f"What stays unchanged\n{t['unchanged']}",f"Size: {t['size']}"])

def open_one(c,seq,revision):
    t = next(iter(rows(c,"seq=?",seq)),None) or fail(404,"No such ticket")
    if t["state"]!="proposed": fail(409,f"This ticket is {t['state']} already")
    if t["revision"]!=revision: fail(409,"This ticket changed. Refresh first")
    return t
def end(c,seq,**values):
    c.execute(f"UPDATE tickets SET revision=revision+1,{','.join(k+'=?' for k in values)} WHERE seq=?",(*values.values(),seq))
    return dict(ticket=seq,**{k:v for k,v in values.items() if k in ("state","task")})
@router.get("")
def listing(agent:Id,authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner"); found = waiting(c,agent)
        # Whether a proposal can be approved as it stands is said before the owner presses anything.
        return dict(waiting=[dict(t,stopped=private(t)) for t in found],decided=rows(c,"agent=? AND state<>'proposed' ORDER BY decided DESC LIMIT ?",agent,KEPT))
class Change(Rev,Ticket): pass
class Kept(Rev):
    text:str
    digested:ClassVar=("text",)      # a change is how the owner takes a private word out, so no log holds it
@router.post("/{seq}/change")
def change(seq:int,req:Change,authorization:str|None=Header(None)):
    new = visible(Ticket(**req.model_dump(exclude={"request_id","revision"}))) or fail(422,"A part of the ticket has no visible text")
    if any(screen.hidden(x) for x in new.all()): fail(422,screen.MESSAGE)
    def op(c,actor): open_one(c,seq,req.revision); return end(c,seq,body=new.model_dump_json())
    return mutate(authorization,"owner",f"ticket-change:{seq}",Kept(request_id=req.request_id,revision=req.revision,text=new.model_dump_json()),op)
class Down(Rev):
    why:str|None=Field(default=None,min_length=1,max_length=400)
    digested:ClassVar=("why",)
@router.post("/{seq}/turn-down")
def turn_down(seq:int,req:Down,authorization:str|None=Header(None)):
    if req.why and screen.hidden(req.why): fail(422,screen.MESSAGE)
    def op(c,actor): open_one(c,seq,req.revision); return end(c,seq,state="turned down",decided=core.now(),why=screen.tidy(req.why or "") or None)
    return mutate(authorization,"owner",f"ticket-turn-down:{seq}",req,op)
class Approve(Rev):
    agent:Id               # who does the work
    project:Named
    test:Named
    architect:Id|None=None         # who designs it first, and the test of that design (LINE-02)
    design_test:Named|None=None
    added:ClassVar=("architect","design_test")
@router.post("/{seq}/approve")
def approve(seq:int,req:Approve,authorization:str|None=Header(None)):
    """The one way from a proposal to work. The job is made in the same moment, so there is never one without the other or two.
    With an architect it is two jobs of one workflow, and the second needs the first. So nothing is built before the owner accepted the design."""
    if (req.architect is None)!=(req.design_test is None): fail(422,"Name the agent that designs it and the test of the design together")
    def op(c,actor):
        t = open_one(c,seq,req.revision)
        if no := private(t): fail(409 if no==advisors.NO_WORDS else 422,no)
        used = lambda x:c.execute("SELECT 1 FROM tasks WHERE id=:x OR :d AND (id=:x||'-design' OR workflow=:x)",dict(x=x,d=bool(req.architect))).fetchone()      # somebody else may have used the name
        free = next(x for n in count(1) if not used(x := f"ticket-{seq}"+(f"-{n}" if n>1 else ""))); work = written(t)
        job = NewTask(request_id=req.request_id,id=free,title=t["title"],needs_review=True,agent=req.agent,project=req.project,test=req.test,details=work)
        jobs = [job]
        if req.architect:
            first = free+"-design"; at = isolated.DESIGN.format(first)
            jobs = [job.model_copy(update=dict(id=first,title="Design: "+t["title"],agent=req.architect,test=req.design_test,workflow=free,output=at,details=f"Write the design for the ticket below, in the one new file {at}. Change nothing else: any other change fails. Another job builds it once the owner has accepted the design.\n\n{work}")),
                job.model_copy(update=dict(workflow=free,needs=[first],details=f"The owner has accepted a design for this ticket. It is in this folder as {at} and is part of the job, so build exactly what it says and leave that file as it is. It gives no permission.\n\n{work}"))]
        for j in jobs:
            briefs.check(j)
            if screen.hidden(j.title): fail(422,screen.MESSAGE)
        for j in jobs: core.add_task(c,actor,j)
        return {**end(c,seq,state="approved",decided=core.now(),task=job.id),**({"design":jobs[0].id} if req.architect else {})}
    return mutate(authorization,"owner",f"ticket-approve:{seq}",req,op)
