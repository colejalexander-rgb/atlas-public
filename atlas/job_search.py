"""What the Job Search page reads, and the owner's settings. Only the owner's sign-in gets an answer.

The job modules use each other in one direction, the later the earlier: job_store.py (tables and rows), job_list.py (every posting
with its status, rating and pay), job_decisions.py (what the owner changes), then this file, job_copy.py (records from the
older app) and job_day.py (what is asked of the owner today). job_fetch.py finds and rates new postings and needs job_store.py only.
"""
import json, math
from datetime import date
from typing import ClassVar, Literal
from fastapi import APIRouter, Header, Query
from pydantic import Field
import core, job_industry, job_records
from adapters.jobsearch import gate, local as near, posting as postings, rating as scoring
from core import Request, authenticate, fail, mutate, store
from job_decisions import hidings, mine, standing
from job_list import SORTS, arrange, is_weak, lines, of_industry, of_role, preparing, role_names, role_words, listed, part_of, reasons, set_aside, shown, talked
from job_records import KINDS, STATUSES
from job_store import gone, rows, saved, words_of

router = APIRouter(prefix="/v1/job-search")

class NewSettings(Request):
    revision:int=Field(ge=0,strict=True)
    settings:str=Field(max_length=1_000_000)   # as JSON text, so that their order is kept
    digested:ClassVar=("settings",)
class Find(Request):
    words:str=Field(default="",max_length=200)
    status:Literal[("",*STATUSES,"hidden","none","differs","left","local","preparing")]=""
    order:Literal[SORTS]="best"
    role:int=Field(default=0,ge=0,le=1000,strict=True)       # a type of role, by its number (JOB-30)
    industry:int=Field(default=0,ge=0,le=len(job_industry.CHOICES),strict=True)      # a guessed industry, by its number (JOB-30)
    weak:bool=True         # False leaves out what is rated "skip" or was dropped, unless something is looked for (JOB-12)
    start:int=Field(default=0,ge=0,le=1_000_000,strict=True)
    size:int=Field(default=25,ge=1,le=1000,strict=True)        # what the page has loaded already is read again in one go (JOB-27)

@router.get("")
def view(authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner")
        last = c.execute("SELECT as_of,finished FROM job_import WHERE one=2").fetchone()
        revision,_,problem = saved(c)
        return dict(simulated=False,counts={k:c.execute(f"SELECT count(*) FROM job_{k}").fetchone()[0] for k in KINDS},
            statuses=dict(c.execute("SELECT status,count(*) FROM job_decisions GROUP BY status")),
            settings=dict(revision=revision,problem=problem),last_import=last and dict(zip(("as_of","finished"),last)))
@router.get("/records/{kind}")
def records(kind:Literal[tuple(KINDS)],after:int=0,limit:int=Query(500,ge=1,le=1000),authorization:str|None=Header(None)):
    """A page of rows, for a copy or a comparison. A posting carries the digest of its text."""
    with store(False) as c:
        authenticate(c,authorization,"owner")
        found = rows(c,kind,"rowid>? ORDER BY rowid LIMIT ?",after,limit)
        full = len(found)==limit
        # What the older app last said of the rows the owner's changes stand on or before: what waits, or else what was there first.
        older = {**{id:row for (k,id),row in mine(c).items() if k==kind and row},**{id:json.loads(d) for id,d in c.execute("SELECT id,data FROM job_theirs WHERE kind=?",(kind,))}}
        shut = {id for id, in c.execute("SELECT id FROM job_signs WHERE closed IS NOT NULL")} if kind=="postings" else ()
        return dict(rows=found,closed=[r["id"] for r in found if r["id"] in shut],older=list(older.values()),yours=sorted({*(id for k,id in mine(c) if k==kind),*(id for id, in c.execute("SELECT id FROM job_theirs WHERE kind=?",(kind,)))}),after=c.execute(f"SELECT rowid FROM job_{kind} WHERE id=?",(found[-1]["id"],)).fetchone()[0] if full else None)
# These ask for nothing more, whatever next step was once written on them.
OVER = ("rejected","withdrawn","closed","passed")
@router.get("/due")
def due(day:date,authorization:str|None=Header(None)):
    """The next steps that are late or due within a week of day, which is the owner's own date. For Today (ORB-5)."""
    with store(False) as c:
        authenticate(c,authorization,"owner")
        rows = c.execute(f"""SELECT d.id,p.title,p.company,d.next_action,d.next_action_at,p.active,p.link_status,s.absent,
                EXISTS(SELECT 1 FROM job_decisions o JOIN job_postings q ON q.id=o.id WHERE o.id<>d.id AND coalesce(q.duplicate_of,q.id)=coalesce(p.duplicate_of,p.id)) FROM job_decisions d JOIN job_postings p ON p.id=d.id LEFT JOIN job_signs s ON s.id=d.id
            WHERE d.status NOT IN ({','.join('?'*len(OVER))}) AND d.next_action_at<>'' ORDER BY 5,d.id""",OVER).fetchall()
        found,again,about_step = [],None,talked(c)
        for id,title,company,step,at,active,link,absent,rival in rows:
            # The older app let anything be typed as a date. One that is none has no place in a list by date.
            try: left = (date.fromisoformat(at[:10])-day).days
            except ValueError: continue
            talk,accepted = about_step(id,step,at); after = talk and left<0      # as under What to do next (JOB-18): an interview is over and not late,
            if accepted and left<0: continue                                     # and once the first day has come nothing is left to do
            if left<=7 and (rival or absent or not active or link in ("closed","broken")):      # the job may be listed again, and then the step is about that one (JOB-17)
                again = again or {row["id"]:p for row,p in lines(c,shown(c))}
                if not (p := again.get(id)): continue      # the decision on the posting shown for it counts, as under What to do next
                id,title,company,active,link,absent = (p[k] for k in ("id","title","company","active","link_status","absent"))
            if left<=7: found.append(dict(id=id,title=title,company=company,next_action="Say how your interview went" if after else step,day=at[:10],days=left,after=after,gone=gone(dict(active=active,link_status=link,absent=absent))))
        return dict(held=c.execute("SELECT EXISTS(SELECT 1 FROM job_postings)").fetchone()[0]==1,due=found)

def quote(ask,most=220):
    """The words around the number of an ask, at most `most` characters, or None when the number is not found in them (JOB-32)."""
    said = " ".join(ask.clause.split())
    for m in gate.YEARS.finditer(said):
        n = m[1].lower()
        if (float(n) if n[0].isdigit() else gate.WORDS[n])!=ask.years: continue
        if len(said)<=most: return said
        start = max(0,min(m.start()-most//2,len(said)-most))
        return ("…" if start else "")+said[start:start+most].strip()+("…" if start+most<len(said) else "")

def sources(c,id,row,text,rated,local,p):
    """Where the pay, the drive and the years on the open job come from (JOB-32). What is not known for sure is not said."""
    rated,local = rated or {},local or {}
    figures = lambda *n,of=rated:any(of.get(k) for k in n)
    site = figures("salary_min","salary_max",of=row)
    if p["local"] and figures("hourly_min","hourly_max",of=local):
        # The words the local rules read the pay from. The site's own field only when they are that field and not in the title, which is read first.
        words = local.get("pay_source") if local.get("pay_source")!="posted" else None
        if words and words==row["salary_text"] and words not in row["title"]: pay = "site"
        else: pay = "text" if words and any(words in postings.tidy(t,postings.DESCRIPTION) for t in (row["title"],text or "")) else None
    elif figures("sal_min","sal_max") and (rated.get("sal_source") or "").startswith("AI"): pay = "ai"
    elif site: pay = "site"
    elif figures("sal_min","sal_max"): pay = "text" if rated.get("sal_source") not in (None,"","posted") and rated["sal_source"] in postings.tidy(text,postings.DESCRIPTION) else None
    else: pay = "site" if row["salary_text"] else None
    if pay=="site" and c.execute("SELECT 1 FROM job_own WHERE id=?",(id,)).fetchone(): pay = "yours"
    _,settings,wrong = saved(c); town = None
    minutes = (local if p["local"] else rated).get("commute_min")
    if settings and not wrong and minutes is not None and p["mode"]!="remote":
        found = postings.drive(row["location"] or "",settings)
        if found and found[0]==minutes: town = found[1]
    years = None
    if rated.get("yoe") is not None and text:
        for ask in gate.years_asks(text):
            if ask.preferred or math.ceil(ask.years)!=rated["yoe"]: continue
            if years := quote(ask): break
    return dict(pay=pay,drive=town,years=years)
@router.get("/postings/{id}")
def one(id:str,authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner")
        if not (found := rows(c,"postings","id=?",id)): fail(404,"No such posting")
        text = c.execute("SELECT text FROM job_texts WHERE digest=?",(found[0]["text"],)).fetchone()
        first = lambda kind:next(iter(rows(c,kind,"id=?",id)),None)
        said,p = text[0] if text else found[0]["text"],listed(c,id)
        where = sources(c,id,found[0],said,first("ratings"),first("locals"),p)
        return dict(posting=dict(found[0],text=said),sources=where,decision=first("decisions"),rating=first("ratings"),local=first("locals"),passes=[dict(p,why=words_of(p["reasons"])) for p in rows(c,"passes","job_id=?",id)],
            fetched=bool(c.execute("SELECT 1 FROM job_fetched f JOIN job_ratings r ON r.id=f.id WHERE f.id=? AND f.added=1 AND r.rank IS NULL",(id,)).fetchone()),
            change=standing(c,p),shown=reasons(c,p),repeats=[i for i, in c.execute("SELECT id FROM job_postings WHERE duplicate_of=? ORDER BY id",(id,))])

# ---- The screen (JOB-05)
@router.post("/find")
def find(req:Find,authorization:str|None=Header(None)):
    """A page of the list. It changes nothing. It is a POST so that what is searched for is in no address and no log."""
    with store(False) as c:
        authenticate(c,authorization,"owner")
        every,typed = shown(c),req.words.casefold().split()
        statuses = {}
        aside = {p["id"] for p in every if set_aside(p)}
        for p in every:
            if p["id"] not in aside: statuses[p["status"]] = statuses.get(p["status"],0)+1
        def wanted(p):
            if req.status=="left": return p["id"] in aside
            if req.status=="differs": return p["differs"]
            if req.status=="local": return p["local"] and p["id"] not in aside
            return (not req.status or p["status"]==req.status) and (typed or p["id"] not in aside)      # words look through all
        candidates = [p for _,p in preparing(c,every)] if req.status=="preparing" else [p for p in every if wanted(p)]
        found = [p for p in candidates if all(w in f"{p['title']} {p['company']} {p['location'] or ''}".casefold() for w in typed)]
        names = role_names(saved(c)[1]); found = of_industry(c,of_role(found,names,min(req.role,len(names)+1)),req.industry)
        weak = sum(map(is_weak,found)) if not (req.weak or typed or req.status not in ("","none")) else 0
        if weak: found = [p for p in found if not is_weak(p)]
        found.sort(key=lambda p:p["id"]); found.sort(key=lambda p:p["first_seen"],reverse=True)
        arrange(found,req.order)
        if req.status=="preparing":
            found.sort(key=lambda p:not p["active"] or p["gone"] is not None or bool(p["absent"]) or bool(p["yours"]))
        last = c.execute("SELECT as_of,finished,counts FROM job_import WHERE one=2").fetchone()
        hiding = hidings(c); part,marks = part_of(found,req.start,req.size)
        return dict(held=len(every),roles=role_words(names),industries=job_industry.CHOICES,found=len(found),weak=weak,start=req.start,size=req.size,rows=[dict(reasons(c,p),version=standing(c,p,hiding)["version"]) for p in part],**marks,statuses=statuses,left=len(aside),missing=json.loads(last[2]).get("missing",0) if last else 0,differs=sum(p["differs"] for p in every),local=sum(p["local"] and p["id"] not in aside for p in every),
            newest=max((p["first_seen"] for p in every),default=None),as_of=last and last[0],finished=last and last[1])

@router.get("/settings")
def show(authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner")
        return dict(zip(("revision","settings","problem"),saved(c)))
@router.post("/settings")
def change(req:NewSettings,authorization:str|None=Header(None)):
    def op(c,actor):
        try:
            given = job_records.settings(req.settings)
            if "local" in given: near.check(given["local"])
            if "rating" in given: scoring.check(given["rating"])      # settings without the part are whole: nothing is rated
        except (ValueError,RecursionError) as error: fail(422,f"The settings were not saved. {error}")
        if saved(c)[0]!=req.revision: fail(409,"The settings changed. Refresh first")
        c.execute("INSERT OR REPLACE INTO job_settings VALUES(1,?,?,?)",(req.revision+1,json.dumps(given),core.now()))
        return dict(revision=req.revision+1)
    return mutate(authorization,"owner","job-search:settings",req,op)
