"""Interviews and offers of an application, and what the owner has ready for them (JOB-18). Atlas sends nothing.

The stage and the next step stay in the decision. Saving here moves both as one ordinary change, so the history shows it and Undo
takes it back. What reaches the account each month is the owner's own share of the pay and no tax calculation.
"""
import json
from datetime import date, datetime, timedelta, timezone
from typing import Annotated, ClassVar, Literal
from fastapi import APIRouter, Header
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError
import core, job_apply, job_day, job_decisions, job_list, job_store, screen
from adapters.jobsearch import rating as scoring
from core import Request, authenticate, fail, mutate, store
from job_day import OPEN, SENT

router = APIRouter(prefix="/v1/job-search/talks")
Short = lambda most,least=0:Annotated[str,StringConstraints(strip_whitespace=True,min_length=least,max_length=most)]
Day = Annotated[str,Field(pattern=r'^([0-9]{4}-[0-9]{2}-[0-9]{2})?$')]
Money = Annotated[int|float,Field(ge=0,le=10_000_000)]
class Part(BaseModel): model_config = ConfigDict(extra="forbid",strict=True,allow_inf_nan=False)
class Talk(Part):
    day:Annotated[str,Field(pattern=r'^[0-9]{4}-[0-9]{2}-[0-9]{2}$')]
    time:Annotated[str,Field(pattern=r'^(([01][0-9]|2[0-3]):[0-5][0-9])?$')]=""      # the owner's own clock
    kind:Literal["phone","video","onsite","other"]="video"
    minutes:int|None=Field(default=None,ge=1,le=1440)
    who:Short(300)=""
    where:Short(1000)=""
    notes:Short(4000)=""
class Offer(Part):
    pay:Annotated[int|float,Field(gt=0,le=10_000_000)]
    per:Literal["year","hour"]="year"
    hours:Annotated[int|float,Field(gt=0,le=100)]=40       # a week, for pay by the hour
    extra:Money=0                                          # a year
    costs:Money=0                                          # a month, for insurance
    share:Annotated[int|float,Field(ge=1,le=100)]=75       # percent that is left after tax, as the owner sees it
    start:Day=""
    answer_by:Day=""
    accepted:bool=False
    notes:Short(4000)=""
class Told(Part):
    talks:list[Talk]=Field(max_length=12)
    offer:Offer|None
class Story(Part):
    title:Short(200,1)
    text:Short(4000)=""
class Ready(Part):
    stories:list[Story]=Field(max_length=30)
    questions:list[Short(300,1)]=Field(max_length=30)
    thanks:Short(4000)
    more_time:Short(4000)
FIRST = dict(stories=[dict(title=t,text="") for t in ("A mistake you caught before it did harm","Something hard you learned fast","A difficult customer or colleague, and how it ended")],
    questions=["What does a normal week look like?","Who would I learn from?","What would make the first three months a success?","What happens next, and when?"],
    thanks="Hello,\n\nThank you for your time on {day}. I enjoyed hearing about the {title} position at {company}, and I am still very interested. Please tell me if you need anything else from me.\n\nThank you",
    more_time="Hello,\n\nThank you for the offer for the {title} position at {company}. I am very interested, and I want to give you a firm answer. Could I have two more days to decide?\n\nThank you")
class Save(Request):
    posting:str=Field(min_length=1,max_length=64)
    version:str=Field(min_length=1,max_length=64)            # of the decision that the page showed
    revision:int=Field(ge=0,strict=True)
    day:Annotated[str,Field(pattern=r'^[0-9]{4}-[0-9]{2}-[0-9]{2}$')]      # the owner's own date
    time:Annotated[str,Field(pattern=r'^([01][0-9]|2[0-3]):[0-5][0-9]$')]="00:00"      # and clock, so that an interview of this morning is over
    told:str=Field(max_length=200_000)                       # Told as JSON text. The request log keeps its digest only
    digested:ClassVar=("posting","version","told")
class SaveReady(Request):
    revision:int=Field(ge=0,strict=True)
    ready:str=Field(max_length=400_000)
    digested:ClassVar=("ready",)

def tables(c):
    # steps: the next steps this module has set, each [text, day], because Undo can bring an earlier one back. job_day.py reads them too.
    c.execute("CREATE TABLE IF NOT EXISTS job_talks(id TEXT PRIMARY KEY, revision INTEGER NOT NULL, data TEXT NOT NULL, steps TEXT NOT NULL, saved REAL NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS job_ready(one INTEGER PRIMARY KEY CHECK(one=1), revision INTEGER NOT NULL, data TEXT NOT NULL, saved REAL NOT NULL)")
def held(c,id):
    row = c.execute("SELECT revision,data,steps FROM job_talks WHERE id=?",(id,)).fetchone()
    return (row[0],json.loads(row[1]),json.loads(row[2])) if row else (0,dict(talks=[],offer=None),[])
def ready(c):
    row = c.execute("SELECT revision,data FROM job_ready").fetchone()
    return dict(revision=row[0],**json.loads(row[1])) if row else dict(revision=0,**FIRST)
def given(model,text):
    """What the page sent, or a refusal that names the field and never what was typed."""
    try: found = model.model_validate_json(text)
    except ValidationError as error:
        first = error.errors()[0]; at = first["loc"]
        where = {"talks":"Interview","stories":"Story","questions":"Question","offer":"The offer"}.get(at[0] if at else "","")
        where += f" {at[1]+1}" if len(at)>1 and isinstance(at[1],int) else ""
        fail(422,"Nothing was saved. "+": ".join(filter(None,(where,", ".join(str(p) for p in at[1:] if not isinstance(p,int)),first["msg"]))))
    said = found.model_dump()
    def texts(v): return [v] if isinstance(v,str) else [t for x in (v.values() if isinstance(v,dict) else v if isinstance(v,list) else ()) for t in texts(x)]
    if any(map(screen.secret,[*texts(said),*(f"{s['title'].rstrip(' ?!.:')}: {s['text']}" for s in said.get("stories",()))])): fail(422,screen.MESSAGE)
    return said
def calendar(day,what):
    try: found = date.fromisoformat(day)
    except ValueError: fail(422,f"Nothing was saved. {what} is not a day")
    if not 2000<=found.year<=2100: fail(422,f"Nothing was saved. {what} is not a day")
    return found

def worth(offer):
    """(in a year, about what reaches the account each month)"""
    year = (offer["pay"]*offer["hours"]*52 if offer["per"]=="hour" else offer["pay"])+offer["extra"]
    return round(year),round(year/12*offer["share"]/100-offer["costs"])
def order(talk): return talk["day"],talk["time"] or "24"
def clock(time):
    hour,minute = map(int,time.split(":")); return f"{hour%12 or 12}:{minute:02} {'PM' if hour>11 else 'AM'}"
def over(t,today,time):
    """An interview without a time is over the next day, and one without a length takes an hour. The clock is the owner's own."""
    if not t["time"]: return t["day"]<today.isoformat()
    return datetime.fromisoformat(f"{t['day']}T{t['time']}")+timedelta(minutes=t["minutes"] or 60)<datetime.fromisoformat(f"{today}T{time}")
def next_step(told,was,today,time):
    """[text, day] for the decision, or None when nothing here asks for one."""
    if offer := told["offer"]: return ["First day",offer["start"] or None] if offer["accepted"] else ["Answer the offer",offer["answer_by"] or None]
    ahead = next((t for t in told["talks"] if not over(t,today,time)),None)
    if ahead: return [("Phone screen" if ahead["kind"]=="phone" else "Interview")+(f" at {clock(ahead['time'])}" if ahead["time"] else ""),ahead["day"]]
    return ["Follow up",(today+timedelta(days=7)).isoformat()] if was or told["talks"] else None
def stage(status,told):
    if status not in OPEN: return status
    to = "offer" if told["offer"] else "interview" if any(t["kind"]!="phone" for t in told["talks"]) else "recruiter_screen" if told["talks"] else status
    return max(status,to,key=OPEN.index)

def asked(settings,title,text,resume,stories):
    """Skills the posting names, whether the resume that was sent has each, and the owner's stories that mention it."""
    s = (settings or {}).get("rating") or {}
    if not s or scoring.problem(settings) or not (text or "").strip(): return []
    has = s.get("resumes",{}).get(resume or "")
    found = [t for t in dict.fromkeys([*s["skills"],*s["common_skills"]]) if scoring.has(f"{title}\n{text}",t)]
    return [dict(skill=t,has=job_apply.named(has,t) if has else None,stories=[x["title"] for x in stories if x["text"] and scoring.has(f"{x['title']}\n{x['text']}",t)]) for t in found[:12]]
def others(c,on,day):
    """The owner's other offers and interviews that are still open."""
    found,seen = [],{job_store.lead(c,on)}
    for id,data in c.execute("SELECT id,data FROM job_talks ORDER BY saved DESC").fetchall():
        d = job_store.held(c,"decisions",id); told = json.loads(data); p = d and d["status"] in OPEN and job_store.held(c,"postings",id)
        if not p or job_store.lead(c,id) in seen: continue
        seen.add(job_store.lead(c,id))      # a job has one line, however many of its copies have an offer
        ahead = next((t for t in told["talks"] if t["day"]>=day),None)
        offer = told["offer"] and not told["offer"]["accepted"] and dict(told["offer"],**dict(zip(("yearly","monthly"),worth(told["offer"]))))
        if not offer and not ahead: continue
        found.append(dict(id=p["id"],title=p["title"],company=p["company"],offer=offer or None,talk=ahead and {k:ahead[k] for k in ("day","time","kind")}))
    return sorted(found,key=lambda o:(not o["offer"],(o["talk"] or {}).get("day",""),o["id"]))

@router.get("/postings/{id}")
def one(id:str,day:date,authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner")
        p = job_list.listed(c,id); s = job_decisions.standing(c,p); revision,told,_ = held(c,s["on"]); mine = ready(c)
        row = job_store.held(c,"postings",p["id"]); copy = job_apply.copy_of(c,s["decision"])
        text = c.execute("SELECT text FROM job_texts WHERE digest=?",(row["text"],)).fetchone()
        _,settings,_ = job_store.saved(c); r = job_day.facts(c)[p["id"]]
        return dict(revision=revision,version=s["version"],**told,worth=told["offer"] and worth(told["offer"]),ready=mine,others=others(c,s["on"],day.isoformat()),
            asked=asked(settings,row["title"],copy["text"] if copy else text[0] if text else row["text"],(s["decision"] or {}).get("resume_variant"),mine["stories"]),
            knows=bool((settings or {}).get("rating")),pay=job_day.paid(r),floor=(settings or {}).get("pay",{}).get("floor"),drive=None if r["work_mode"]=="remote" else r["near_min"] if p["local"] else r["commute_min"],mode=r["work_mode"])
# What a change returns is written to the audit list, so it holds counts and never a record.
@router.post("/save")
def save(req:Save,authorization:str|None=Header(None)):
    def op(c,actor):
        told = given(Told,req.told)
        for n,t in enumerate(told["talks"],1): calendar(t["day"],f"The day of interview {n}")
        for name,what in (("start","The first day"),("answer_by","The day to answer by")):
            if told["offer"] and told["offer"][name]: calendar(told["offer"][name],what)
        told["talks"].sort(key=order); today = calendar(req.day,"The day on this device")
        if abs(today-datetime.fromtimestamp(core.now(),timezone.utc).date())>timedelta(days=1): fail(422,"Nothing was saved. The day on this device is not today's")
        p,s = job_decisions.current(c,req); on,was = s["on"],s["decision"]
        if not was or was["status"] not in SENT: fail(409,"Nothing was saved. Mark the job as applied first")
        revision,before,ours = held(c,on)
        if revision!=req.revision: fail(409,"The interviews were changed elsewhere")
        step,row,left = next_step(told,before["talks"] or before["offer"],today,req.time),dict(was,status=stage(was["status"],told)),0
        now = [was["next_action"],was["next_action_at"]]
        if was["status"] in OPEN and step:
            if now[0] in (None,"","Follow up") or now in ours:
                # A follow-up that is set for a day to come keeps it.
                if not step[0]==now[0]=="Follow up" or (now[1] or "")<today.isoformat(): row["next_action"],row["next_action_at"] = step
                at = [row["next_action"],row["next_action_at"]]; ours = [*(o for o in ours if o!=at),at][-50:]
            else: left = int(now!=step)
        if row!=was: job_decisions.keep(c,on,[was["status"],row["status"],*(["next"] if (row["next_action"],row["next_action_at"])!=(was["next_action"],was["next_action_at"]) else [])],[("decisions",on,dict(row,updated_at=job_store.moment()))])
        c.execute("INSERT OR REPLACE INTO job_talks VALUES(?,?,?,?,?)",(on,revision+1,json.dumps(told),json.dumps(ours),core.now()))
        return dict(revision=revision+1,moved=int(row["status"]!=was["status"]),kept_step=left)
    return mutate(authorization,"owner","job-search:talks",req,op)
@router.post("/ready")
def save_ready(req:SaveReady,authorization:str|None=Header(None)):
    def op(c,actor):
        said = given(Ready,req.ready); now = ready(c)["revision"]
        if now!=req.revision: fail(409,"Your stories were changed elsewhere")
        c.execute("INSERT OR REPLACE INTO job_ready VALUES(1,?,?,?)",(now+1,json.dumps(said),core.now()))
        return dict(revision=now+1)
    return mutate(authorization,"owner","job-search:ready",req,op)
