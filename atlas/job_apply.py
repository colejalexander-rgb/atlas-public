"""What the owner needs to apply for a job (JOB-14): the closest resume and why, answers to copy, the wording of a follow-up, and the
posting as it read when the owner applied. Atlas sends nothing. A resume is only known by its word counts (JOB-09), never by its text.
"""
import json
from collections import Counter
from typing import Annotated, ClassVar
from fastapi import APIRouter, Header
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError
import claims, core, job_decisions, job_list, job_record, job_store, screen
from adapters.jobsearch import rating as scoring
from core import Request, authenticate, fail, mutate, store

router = APIRouter(prefix="/v1/job-search/apply")
ABOUT = .92          # a resume this near to the closest one is called about as close
NAMED = 8            # skills named at most
Short = lambda most:Annotated[str,StringConstraints(strip_whitespace=True,max_length=most)]
class Answer(BaseModel):
    model_config = ConfigDict(extra="forbid",strict=True)
    question:Annotated[str,StringConstraints(strip_whitespace=True,min_length=1,max_length=200)]
    answer:Short(4000)=""
    share:bool=False      # whether a draft may be made from it (JOB-24). One to a sensitive question never is
class Answers(BaseModel):
    model_config = ConfigDict(extra="forbid",strict=True)
    answers:list[Answer]=Field(max_length=40)
    note:Short(4000)
class Save(Request):
    revision:int=Field(ge=0,strict=True)
    answers:str=Field(max_length=400_000)                    # Answers as JSON text. The request log keeps its digest only
    digested:ClassVar=("answers",)
FIRST = dict(answers=[dict(question=q,answer="") for q in ("Are you allowed to work here?","What pay do you expect?","When can you start?","Why do you want to work with us?")],
    note="Hello,\n\nI applied for the {title} position at {company} on {day}, and I am still very interested. Is there anything else you need from me?\n\nThank you")

def tables(c):
    c.execute("CREATE TABLE IF NOT EXISTS job_answers(one INTEGER PRIMARY KEY CHECK(one=1), revision INTEGER NOT NULL, data TEXT NOT NULL, saved REAL NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS job_copies(id TEXT PRIMARY KEY, at TEXT NOT NULL, data TEXT NOT NULL)")
def held(c):
    row = c.execute("SELECT revision,data FROM job_answers").fetchone()
    return dict(revision=row[0],**json.loads(row[1])) if row else dict(revision=0,**FIRST)
def copy_of(c,decision):
    """Only the copy made for this application: one from before an Undo is not shown."""
    if not decision or not decision["applied_at"]: return None
    row = c.execute("SELECT at,data FROM job_copies WHERE id=? AND at=?",(decision["id"],decision["applied_at"])).fetchone()
    return row and dict(at=row[0],**json.loads(row[1]))

def named(resume,term):
    """As in the rating: a term that is kept with a count of 0 is on the resume, though its words alone would not show it."""
    return term.lower() in resume or bool(scoring.words(term)) and set(scoring.words(term))<={w for w,n in resume.items() if n}
def compared(settings,title,text):
    """The owner's resumes, the closest to a posting first, with the skills the posting asks for."""
    s = (settings or {}).get("rating") or {}
    resumes = {k:v for k,v in s.get("resumes",{}).items() if any(v.values())}
    if not resumes or not (text or "").strip() or scoring.problem(settings): return []
    text = f"{title}\n{text}"
    # Without the owner's count of rare words every word weighs the same.
    stock = scoring.kept_stock(settings) or (1,Counter()); here = scoring.weighed(Counter(scoring.words(text)),stock)
    asked = [t for t in dict.fromkeys([*s["skills"],*s["common_skills"]]) if scoring.has(text,t)]
    found = [dict(name=k,close=scoring.closeness(here,scoring.weighed(r,stock))*(1-s.get("left_out",{}).get(k,0))**.5,has=[t for t in asked if named(r,t)]) for k,r in resumes.items()]
    found.sort(key=lambda r:-r["close"])
    if not found[0]["close"]: return []
    top = found[0]["close"]
    return [dict(name=r["name"],near=r["close"]>=ABOUT*top,has=r["has"][:NAMED],elsewhere=[dict(skill=t,on=on) for t in asked if t not in r["has"] and (on := next((o["name"] for o in found if t in o["has"]),None))][:NAMED]) for r in found]

def versions(c,settings,title,text):
    """The owner's resume versions (JOB-31), the closest to the posting first. Their words are counted here and change no rating."""
    d = job_record.held(c); counts = {}
    for v in d["versions"]:
        entries = job_record.chosen(d,v["picked"])[0]
        if entries: counts[v["name"]] = Counter(scoring.words(" ".join(t for e in entries for t in (e["title"],*e["lines"]))))
    s = (settings or {}).get("rating") or {}
    near = [r["name"] for r in compared(dict(settings or {},rating=dict(s,resumes=counts,left_out={})),title,text)] if s else []
    return [dict(id=v["id"],name=v["name"]) for v in sorted(d["versions"],key=lambda v:near.index(v["name"]) if v["name"] in near else len(near)) if v["name"] in counts],bool(near)
@router.get("/answers")
def answers(authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner")
        return held(c)
@router.post("/answers")
def save(req:Save,authorization:str|None=Header(None)):
    def op(c,actor):
        try: given = Answers.model_validate_json(req.answers).model_dump()
        except ValidationError as error:
            first = error.errors()[0]; at = [p for p in first["loc"] if isinstance(p,int)]
            fail(422,"Nothing was saved. "+(f"Answer {at[0]+1}: " if at else "")+{"string_too_short":"a question is empty","string_too_long":"a text is too long","too_long":"40 answers are the most"}.get(first["type"],first["msg"]))
        if any(screen.secret(t) for a in given["answers"] for t in (a["question"],a["answer"],f"{a['question'].rstrip(' ?!.:')}: {a['answer']}")) or screen.secret(given["note"]): fail(422,screen.MESSAGE)
        if at := next((n for n,a in enumerate(given["answers"],1) if a["share"] and claims.kept(a["question"],a["answer"])),None): fail(422,f"Nothing was saved. Answer {at}: an answer about pay, permission to work or you as a person is never sent, so it cannot be allowed for drafts")
        now = held(c)["revision"]
        if now!=req.revision: fail(409,"The answers were changed elsewhere")
        c.execute("INSERT OR REPLACE INTO job_answers VALUES(1,?,?,?)",(now+1,json.dumps(given),core.now()))
        return dict(revision=now+1)
    return mutate(authorization,"owner","job-search:answers",req,op)
@router.get("/postings/{id}")
def one(id:str,authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner")
        p = job_list.listed(c,id); s = job_decisions.standing(c,p); row = job_store.rows(c,"postings","id=?",id)[0]
        text = c.execute("SELECT text FROM job_texts WHERE digest=?",(row["text"],)).fetchone()
        _,settings,problem = job_store.saved(c)
        words = text[0] if text else row["text"]; made,told = versions(c,settings,row["title"],words)
        return dict(id=id,title=row["title"],company=row["company"],location=row["location"],url=row["url"],version=s["version"],decision=s["decision"],undo=bool(s["undo"] and not s["undo"]["later"]),
            resumes=compared(settings,row["title"],words),versions=made,closest=told,sent=job_record.sent_of(c,s["decision"]),used=s["resumes"],copy=copy_of(c,s["decision"]),**held(c))
