"""The steps a feature may take. Atlas refuses each one that is not earned, whoever asks and however.

Who acts comes from the credential. The implementer uses the task scope, the reviewer the review scope, and only the
owner agrees scope, settles deviations and decides. This Atlas is a simulation, so it records no live evidence and no
release: those go in the record for process/check.py --release.
"""
from typing import Annotated, Literal
from fastapi import APIRouter, Header
from pydantic import Field
import rules, screen
from core import Request, Rev, fail, mutate
from features import add, current, evidence, events, explain, history_version, judge, outdated, record, stage, told_late

router = APIRouter(prefix="/v1/features")
Id = r'^[A-Za-z0-9_.-]+$'
Full = r'^([0-9a-f]{40}|[0-9a-f]{64})$'   # a short commit could be mistaken for another
Text = Annotated[str,Field(min_length=1,max_length=400)]
Name = Annotated[str,Field(min_length=1,max_length=64,pattern=Id)]
Commit = Annotated[str,Field(pattern=Full)]

class Agreement(Rev):
    title:str=Field(min_length=1,max_length=120)
    request:Text
    scope:Text
    exclusions:Text
    spec:str=Field(max_length=120,pattern=r'^((docs/ai|process)/specs/[A-Za-z0-9_-]+\.md|(docs/ai/)?SPEC\.md#[a-z0-9-]+)$')
    baseline:str=Field(pattern=r'^[0-9a-f]{12,64}$')
    criteria:dict[Name,Text]=Field(min_length=1,max_length=20)
    tasks:list[Name]=Field(min_length=1,max_length=20)
    rollback_plan:Text
    branch:str|None=Field(default=None,max_length=120,pattern=r'^[A-Za-z0-9_./-]+$')
    pr:str|None=Field(default=None,max_length=200)
    reason:Text|None=None
class New(Agreement): id:Name
class Work(Rev): commit:Commit
class Check(Work):
    criterion:Name
    status:Literal["pass","failed","skipped"]
    actual:Text
    evidence:str=Field(max_length=300)
    environment:Literal["simulation","live"]
class Deviation(Rev):
    reason:Text
    evidence:str=Field(max_length=300)
class Settle(Work): number:int=Field(ge=1)
class Review(Work):
    approved:bool
    evidence:str=Field(max_length=300)
class Demo(Work): evidence:str=Field(max_length=300)
class Handoff(Work): note:str=Field(min_length=1,max_length=100,pattern=r'^[A-Za-z0-9 _.-]+$')
class Decide(Work):
    decision:Literal["accepted","rejected"]
    source:Text

def clean(req):
    """No credentials in any text, and only evidence that can count."""
    given = req.model_dump(exclude={"request_id","revision"})
    if screen.secret("\n".join(str(x) for v in given.values() for x in ([*v,*v.values()] if isinstance(v,dict) else v if isinstance(v,list) else [v]))): fail(422,screen.MESSAGE)
    for key in ("evidence","pr"):
        if given.get(key) is not None and not evidence(given[key]): fail(422,"Give a file in the repository or an HTTPS address. Name a private Doc by its title in the handoff")
    return given

def step(scope,kind,id,req,authorization,work):
    """One entry in the history, from the current revision only. work checks it and returns (commit, data)."""
    given = clean(req)
    def op(c,actor):
        current(c)
        row = c.execute("SELECT revision FROM features WHERE id=?",(id,)).fetchone()
        if not row: fail(404,"Feature not found")
        if row[0]!=req.revision: fail(409,"This feature changed. Refresh first")
        history = events(c,id); r = record(history)
        if "commit" in given and kind!="work" and given["commit"]!=r["commit"]: fail(409,"This is not the current commit")
        version,commit,data = work(c,actor,history,r,given) or (history_version(history),given.pop("commit",r["commit"]),given)
        add(c,id,actor,kind,version,commit,**data)
        history = events(c,id); r = record(history); stops = judge(r)
        return dict(id=id,revision=req.revision+1,stage=stage(r,history,stops),blockers=stops)
    return mutate(authorization,scope,f"feature-{kind}:{id}",req,op)
def rests(c,r,history,what):
    """Nothing is accepted or completed on a result that was opened again since."""
    if late := outdated(c,r,history): fail(409,what+": "+told_late(late)["text"])
def refuse(r,stops,what): fail(409,what+": "+"; ".join(explain(r,b)[0] for b in stops))
def worked(history,actor): return any(rules.person(e["actor"])==rules.person(actor) for e in history if e["kind"] in ("work","check","demo","deviation"))

@router.post("")
def agree(req:New,authorization:str|None=Header(None)):
    given = clean(req)
    def op(c,actor):
        current(c); id = given.pop("id")
        if req.revision!=1 or c.execute("SELECT 1 FROM features WHERE id=?",(id,)).fetchone(): fail(409,"This feature exists")
        add(c,id,actor,"agreed",1,simulated=True,**given)
        return dict(id=id,revision=1,stage="agreed")
    return mutate(authorization,"owner","feature-agreed",req,op)
@router.post("/{id}/agree")
def change(id:str,req:Agreement,authorization:str|None=Header(None)):
    def work(c,actor,history,r,given):
        if not given["reason"]: fail(422,"Say why the agreed scope changes")
        return history_version(history)+1,r["commit"],dict(given,simulated=True)
    return step("owner","agreed",id,req,authorization,work)
@router.post("/{id}/commit")
def commit(id:str,req:Work,authorization:str|None=Header(None)):
    def work(c,actor,history,r,given):
        if given["commit"]==r["commit"]: fail(409,"This is already the current commit")
    return step("task","work",id,req,authorization,work)
@router.post("/{id}/check")
def check(id:str,req:Check,authorization:str|None=Header(None)):
    def work(c,actor,history,r,given):
        if given["criterion"] not in r["criteria"]: fail(409,"This criterion is not in the agreed spec")
        if given["environment"]=="live": fail(409,"This Atlas is a simulation. Keep live evidence in the record for process/check.py --release")
    return step("task","check",id,req,authorization,work)
@router.post("/{id}/deviation")
def deviate(id:str,req:Deviation,authorization:str|None=Header(None)):
    return step("task","deviation",id,req,authorization,lambda c,actor,history,r,given: (history_version(history),r["commit"],dict(given,number=len(r["deviations"])+1)))
@router.post("/{id}/settle")
def settle(id:str,req:Settle,authorization:str|None=Header(None)):
    def work(c,actor,history,r,given):
        if given["number"]>len(r["deviations"]): fail(404,"No such deviation")
    return step("owner","deviation-accepted",id,req,authorization,work)
@router.post("/{id}/demo")
def demo(id:str,req:Demo,authorization:str|None=Header(None)): return step("task","demo",id,req,authorization,lambda *a: None)
@router.post("/{id}/handoff")
def handoff(id:str,req:Handoff,authorization:str|None=Header(None)): return step("task","handoff",id,req,authorization,lambda *a: None)
@router.post("/{id}/review")
def review(id:str,req:Review,authorization:str|None=Header(None)):
    def work(c,actor,history,r,given):
        if actor=="owner": fail(403,"Use a separate reviewer identity. The owner decides afterwards")
        if worked(history,actor): fail(403,"The one who did the work cannot review it")
    return step("review","review",id,req,authorization,work)
@router.post("/{id}/decide")
def decide(id:str,req:Decide,authorization:str|None=Header(None)):
    def work(c,actor,history,r,given):
        left = [b for b in judge(r) if b!="owner decision"]
        if given["decision"]=="accepted" and left: refuse(r,left,"Not ready to accept")
        if given["decision"]=="accepted": rests(c,r,history,"Not ready to accept")
    return step("owner","owner",id,req,authorization,work)
@router.post("/{id}/complete")
def complete(id:str,req:Work,authorization:str|None=Header(None)):
    def work(c,actor,history,r,given):
        if left := judge(r): refuse(r,left,"Not complete")
        rests(c,r,history,"Not complete")
        if stage(r,history,[])=="complete": fail(409,"This commit is already complete")
    return step("task","completed",id,req,authorization,work)
