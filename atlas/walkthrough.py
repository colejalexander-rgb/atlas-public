"""ORBIT-01, ORB-12. A made-up feature, Add recipe filters, that the owner of a practice copy can follow step by step.

It is written into the same history and jobs as a real feature, so the same rules judge it and nothing on the page is
drawn for show. Each press does the next thing its made-up workers would do. What only the owner may decide is left to
the owner, and nothing here is ever released, so its deployment stays unknown.
"""
import uuid
from typing import Literal
from fastapi import APIRouter, Header
import core, limits, sections, workflow
from core import Request, fail, mutate, stamp
from features import add, current, events, judge, outdated, record

router = APIRouter(prefix="/v1/features")
ID,A,B,SPEC,BUSY = "recipe-filters","a1"*20,"b2"*20,"docs/ai/specs/ORBIT-01.md",900      # a job's time in seconds
PLANNER,BUILDER,WRITER,PHOTOS,REVIEWER = ("sample "+w for w in ("planner","builder","writer","photographer","reviewer"))
JOBS = (("recipe-plan","Plan the filters",()),("recipe-names","Name the filters",("recipe-plan",)),
        ("recipe-list","Filter the list",("recipe-names","recipe-plan")),("recipe-photos","Photos for each filter",("recipe-plan",)))
FEATURE = dict(title="Add recipe filters",request="Find a recipe by what is in the house",scope="The recipe list can be narrowed by ingredient, time and season, one or several at once.",
    exclusions="A recipe database, shopping lists and any live data",spec=SPEC,baseline="0"*40,branch="sample/recipe-filters",pr=None,tasks=[id for id,_,_ in JOBS],rollback_plan="Revert the sample commits. No data to restore",
    criteria={"RF-1":"One filter shows only the recipes that fit it","RF-2":"Two filters show only the recipes that fit both","RF-3":"With no match the page says so and offers to clear the filters"})

def attempt(c,id,number,actor,outcome,evidence,commit=None):
    """One try of a made-up job, pinned to the accepted results it builds on, as a claim would do."""
    c.execute("INSERT INTO attempts(task,number,provider,outcome,evidence,simulated,commit_id,command,recorder,recorded_at) VALUES(?,?,'script',?,?,1,?,'sample',?,?)",(id,number,outcome,evidence,commit,actor,core.now()))
    workflow.pin(c,id,number)
def settle(c,id,status): c.execute("UPDATE tasks SET revision=revision+1,status=? WHERE id=?",(status,id))
def check(c,commit,criterion,ok,actual): add(c,ID,BUILDER,"check",1,commit,criterion=criterion,actual=actual,evidence=SPEC,status="pass" if ok else "failed",environment="simulation")
def photos(c):
    """The separate branch. It holds a real lease that runs out, because only a lease may say that somebody works."""
    revision,tries = c.execute("SELECT revision,(SELECT count(*) FROM attempts WHERE task=t.id) FROM tasks t WHERE id='recipe-photos'").fetchone()
    attempt(c,"recipe-photos",tries+1,PHOTOS,"running","Awaiting simulated adapter result"); settle(c,"recipe-photos","running")
    c.execute("INSERT INTO worker_leases VALUES(?,?,?,?,?,?,'active',?,?)",(uuid.uuid4().hex,"recipe-photos",PHOTOS,"job-followup",revision+1,core.now()+BUSY,tries+1,core.now()))

def start(c):
    if c.execute(f"SELECT 1 FROM tasks WHERE id IN ({','.join('?'*len(JOBS))})",[j[0] for j in JOBS]).fetchone(): fail(409,"A job of the walkthrough is already here")
    add(c,ID,"owner","agreed",1,simulated=True,**FEATURE)
    for id,title,needs in JOBS:
        c.execute("INSERT INTO tasks(id,title,revision,status,needs_review,workflow) VALUES(?,?,1,'ready',?,?)",(id,"Sample: "+title.lower(),int(id=="recipe-list"),ID)); limits.setup(c,id,needs,3,BUSY)
    for id,actor,said in (("recipe-plan",PLANNER,"Three filters, and what the page says when nothing fits"),("recipe-names",WRITER,"Ingredient, time and season")): attempt(c,id,1,actor,"passed",said); settle(c,id,"accepted")
    attempt(c,"recipe-list",1,BUILDER,"failed","RF-3 failed: with no match the list stays empty and says nothing",A); settle(c,"recipe-list","failed"); photos(c)
    add(c,ID,BUILDER,"work",1,A); check(c,A,"RF-1",True,"12 of 40 sample recipes, all with the ingredient"); check(c,A,"RF-2",True,"3 sample recipes, all fit both"); check(c,A,"RF-3",False,"An empty page without a word")
def correct(c):
    attempt(c,"recipe-list",2,BUILDER,"passed","An empty result now says so and offers to clear the filters",B); settle(c,"recipe-list","review")
    add(c,ID,BUILDER,"work",1,B)
    for k,said in (("RF-1","12 of 40 sample recipes, checked again"),("RF-2","3 sample recipes, checked again"),("RF-3","“No recipe fits” and a button that clears the filters")): check(c,B,k,True,said)
    add(c,ID,BUILDER,"demo",1,B,evidence=SPEC); add(c,ID,BUILDER,"handoff",1,B,note="Sample-Handoff-1")
def approve(c):
    add(c,ID,REVIEWER,"review",1,B,approved=True,evidence=SPEC)
    c.execute("INSERT INTO task_reviews(task,number,reviewer,verdict,commit_id,evidence,at,epoch) VALUES('recipe-list',2,?,'approved',?,'All three checks hold for this commit',?,?)",(REVIEWER,B,stamp(),core.now()))
STEPS = dict(start=start,correct=correct,approve=approve)
def step(r,history,late):
    """The next thing the made-up workers would do, or None when it is the owner's turn or nothing is left."""
    if late or any(e["kind"]=="owner" for e in history): return None
    return "correct" if r["commit"]==A else "approve" if judge(r)==["independent review","owner decision"] and not r["review"] else None

class Next(Request): step:Literal["start","correct","approve"]      # what the button said, so an old page never does more than it showed
@router.post("/walkthrough")
def walkthrough(req:Next,authorization:str|None=Header(None)):
    def op(c,actor):
        current(c)
        if not sections.practice(): fail(409,"The walkthrough is made up, so only a practice copy has it")
        if not c.execute("SELECT 1 FROM features WHERE id=?",(ID,)).fetchone(): done = "start"
        else:
            history = events(c,ID); r = record(history); done = step(r,history,outdated(c,r,history)) or fail(409,"The next step is yours")
        if done!=req.step: fail(409,"This moved on. Refresh first")
        STEPS[done](c)
        return dict(id=ID,did=done)
    return mutate(authorization,"owner","feature-walkthrough",req,op)
