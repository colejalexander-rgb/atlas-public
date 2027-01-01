"""A job the owner adds: by its link, where the site is one that Atlas can read, or by typing it (JOB-16).

The link itself is never asked for. It only says which board of a known site holds the posting, and the readers of job_sources.py
ask that site's fixed address, as a fetch does and only while fetching is switched on.
"""
import json, re, sys, urllib.parse
from datetime import datetime, timezone
from typing import Annotated, ClassVar, Literal
from fastapi import APIRouter, Header
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError
import core, job_decisions, job_fetch, job_list, job_records, job_sources as sources, job_store, screen
from adapters.jobsearch import gate, posting
from core import Request, Strict, authenticate, digest, fail, mutate, store

router = APIRouter(prefix="/v1/job-search/add")
OWN = "own"          # the source of a job that is at none of the sites below
READ = 60            # seconds one link may take
_one = job_fetch.looking

# seen: whether a fetch has found the job too (job_fetch.py).
def tables(c): c.execute("CREATE TABLE IF NOT EXISTS job_own(id TEXT PRIMARY KEY, at TEXT NOT NULL, seen INTEGER NOT NULL)")

Line = lambda most,least=0:Annotated[str,StringConstraints(strip_whitespace=True,min_length=least,max_length=most)]
class Given(BaseModel):
    model_config = ConfigDict(extra="forbid",strict=True)
    title:Line(300,1); company:Line(200,1)
    url:Line(sources.URL)=""; location:Line(300)=""; mode:Literal["","remote","hybrid","onsite"]=""; pay:Line(200)=""; text:Line(100_000)=""
class Add(Request):
    job:str=Field(max_length=400_000)      # Given as JSON text. The request log keeps its digest only
    digested:ClassVar=("job",)
class Link(Strict):
    link:str=Field(min_length=1,max_length=sources.URL)
    request_id:str|None=Field(default=None,max_length=96)

NUMBER = re.compile(r"(?<=[?&])token=\d{1,20}(?=&|$)")      # at Greenhouse this is only the number of the job
def safe(link):
    """The parts of a link that may be kept, or a refusal."""
    try: u = urllib.parse.urlsplit(link); host = u.hostname
    except ValueError: host = None
    if not host or u.scheme!="https" or re.search(r"\s",link): fail(422,"The link must be a whole address that starts with https://")
    if u.username or u.password or screen.secret(NUMBER.sub("",link) if host in BOARDS else link): fail(422,"This link seems to hold a sign-in or a key. Use the public address of the job")
    return u
BOARDS = {"boards.greenhouse.io":("greenhouse",""),"job-boards.greenhouse.io":("greenhouse",""),"jobs.lever.co":("lever",""),"jobs.eu.lever.co":("lever","eu"),"jobs.ashbyhq.com":("ashby","")}
def at_site(u,searches):
    """(site, the employer as a reader needs it, the posting's own ID there), or None. The owner's list has the employer's name and
    writes the board as the fetch does, so that both give the posting one ID."""
    parts = [p for p in u.path.split("/") if p]; site,region = BOARDS.get(u.hostname,(None,None))
    if site=="greenhouse":
        asked = urllib.parse.parse_qs(u.query)
        if parts==["embed","job_app"]: parts = [*asked.get("for",[])[:1],*asked.get("token",[])[:1]]
        elif parts[1:2]==["jobs"]: del parts[1]
        parts[:1] = [p.lower() for p in parts[:1]]      # the site takes either, and one ID needs one way
    else: parts[1:2] = [p.lower() for p in parts[1:2]]
    if not site or len(parts)<2 or not re.fullmatch(sources.SLUG,parts[0]) or not re.fullmatch(r"\d{1,20}" if site=="greenhouse" else r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}",parts[1]): return None
    listed = next((e for e in (searches or {}).get("companies",()) if e["ats"]==site and (e.get("slug") or "").casefold()==parts[0].casefold()),{})
    return site,dict(ats=site,slug=listed.get("slug") or parts[0],name=listed.get("name") or parts[0].replace("-"," ").replace("_"," ").title(),region=region),parts[1]
# What only says where a visitor came from is no part of which job it is.
TRAIL = re.compile(r"(?i)(utm_[^=]*|gh_src|lever-source.*|trk|trackingid)=.*|(ref|refid|source|src)=\D*")
def plain_link(link):
    try: u = urllib.parse.urlsplit(link or "")
    except ValueError: return None
    return (u.netloc.lower().removeprefix("www."),u.path.rstrip("/"),*sorted(p for p in u.query.split("&") if p and not TRAIL.fullmatch(p)),u.fragment if u.fragment[:1] in ("/","!") else "") if u.netloc else None

@router.post("/read")
def read(req:Link,authorization:str|None=Header(None)):
    """What the site says about the job behind a link. Kept is only that a site asked to be left alone."""
    with store(False) as c:
        authenticate(c,authorization,"owner"); searches = job_fetch.held_searches(c)[1]; alone = job_fetch.left_alone(job_fetch.state(c))
    u = safe(req.link)
    if not (found := at_site(u,searches)): return dict(job=None,why="Atlas cannot read this site. Type what the job says")
    if not job_fetch.allowed(): return dict(job=None,why="Fetching is switched off, so Atlas did not ask the site. Type what the job says")
    site,employer,id = found
    if not _one.acquire(blocking=False): fail(409,"Atlas is reading another link")
    web = sources.Web(READ,alone)
    try: jobs,_,_ = sources.COMPANY[site](employer,web)
    except sources.Stopped as error: return dict(job=None,why="The site asked Atlas to wait, so Atlas did not ask it. Type the job in by hand" if str(error)==sources.SLOWED else f"The site could not be read: {error}. Type what the job says")
    except sources.Trouble as error: return dict(job=None,why=f"The site could not be read: {error}. Type what the job says")
    except sources.BAD: return dict(job=None,why="The site's answer was not readable. Type what the job says")
    finally:
        try:
            if web.asked:      # before the lock is let go, so that the next link and the next fetch see it
                with store() as c:
                    data = job_fetch.state(c); data.setdefault("later",{}).update({k:core.now()+s for k,s in web.asked.items()}); job_fetch.keep(c,data)
        finally:
            _one.release(); web.close()
    job = next((j for j in jobs if j.external_id==f"{employer['slug']}:{id}"),None)
    if not job: return dict(job=None,why="This job is not on the employer's list any more. It may be closed")
    pay,said = sources.pay_words(job.salary_min,job.salary_max),job.salary_text or ""
    if not pay or re.match(r"(?!USD)[A-Z]{3} ",said): pay = said      # the words of the site, where the figures alone would mislead
    return dict(job=dict(title=job.title.strip()[:300],company=job.company.strip()[:200],location=job.location.strip()[:300],mode=job.work_mode_hint or "",pay=pay.strip()[:200],text=job.description.strip()[:100_000]),why=None)

def paid(text):
    """The pay field as (low, high) a year. A lone amount is no sure pay in a whole posting, but in this field it is."""
    low,high,_ = gate.parse_salary(text)
    if not high and (m := re.fullmatch(r"\$?\s*(\d[\d,]*(?:\.\d+)?)\s*([kK])?\s*(?:(?:/|per|an?)\s*(?:hour|hr|year|yr))?\.?",text)):
        n = float(m[1].replace(",",""))*(1000 if m[2] else 1); n *= gate.HOURS if 7<=n<=300 else 1
        if 15000<=n<=600000: low = high = n
    return low,high
def here(c,job,key):
    """The posting that is this job already, or None. The one shown for its repeats, or where the job is listed now (JOB-17)."""
    def now(id):
        id = job_store.lead(c,id); of = c.execute("SELECT nullif(dedupe_key,'') FROM job_postings WHERE id=?",(id,)).fetchone(); same = of and of[0] and job_store.postings_of(c,of[0])
        return same and same[1] or id
    if row := c.execute("SELECT id FROM job_postings WHERE id=? OR source=? AND external_id=? COLLATE NOCASE ORDER BY id<>? LIMIT 1",(job.id,job.source,job.external_id,job.id)).fetchone(): return now(row[0])
    if link := plain_link(job.url):
        # One page can list several jobs under one address, so the link alone does not say that it is the same.
        for id,url,title in c.execute("SELECT id,url,title FROM job_postings WHERE url<>'' ORDER BY active DESC,rowid"):
            if plain_link(url)==link and posting.title_key(title)==posting.title_key(job.title): return now(id)
    first = job_store.postings_of(c,key)
    return first and first[1]
def again(c,key):
    """The closed posting of which a new one is another listing, or None (JOB-17). One the owner decided about keeps that, and the added job stands alone."""
    first = job_store.postings_of(c,key)
    return first[0] if first and job_list.undecided(job_list.listed(c,first[0])) else None
# What it returns is written to the audit list. The ID is a digest and says nothing of the job.
@router.post("")
def add(req:Add,authorization:str|None=Header(None)):
    def op(c,actor):
        try: given = Given.model_validate_json(req.job)
        except ValidationError as error:
            first = error.errors()[0]; name = dict(company="employer",url="link",location="place").get(first["loc"][0],first["loc"][0]) if first["loc"] else "job"
            fail(422,f"Not added. The {name} is "+("missing" if first["type"] in ("missing","string_too_short") else "too long" if first["type"]=="string_too_long" else "not readable"))
        settings = job_store.settings(c)
        found = at_site(safe(given.url),job_fetch.held_searches(c)[1]) if given.url else None
        source,external = (found[0],f"{found[1]['slug']}:{found[2]}") if found else (OWN,digest(json.dumps([plain_link(given.url),given.title.casefold(),given.company.casefold(),given.location.casefold()])))
        low,high = paid(given.pay)
        job = posting.Job(source,external,given.company,given.title,given.url,given.location,given.text,work_mode_hint=given.mode or None,salary_min=low,salary_max=high,salary_text=given.pay or None)
        key = posting.job_key(job,settings)
        if held := here(c,job,key): return dict(added=0,id=held)
        place,now = posting.where(job,settings),job_store.moment()
        row,rating = job_fetch.rows(job,gate.gate(job,settings,place,datetime.fromtimestamp(core.now(),timezone.utc)),place,key,again(c,key),now,False)
        text = row.pop("description"); row["text"] = digest(text) if text else text
        if text: c.execute("INSERT OR IGNORE INTO job_texts VALUES(?,?)",(row["text"],text))
        job_fetch.add(c,"postings",row); c.execute("DELETE FROM job_ratings WHERE id=?",(job.id,)); job_fetch.add(c,"ratings",rating)
        c.execute("INSERT OR REPLACE INTO job_fetched VALUES(?,1)",(job.id,))
        job_decisions.keep(c,job.id,[None,"shortlisted"],[("decisions",job.id,dict(dict.fromkeys(job_store.FIELDS["decisions"]),id=job.id,status="shortlisted",updated_at=now))])
        c.execute("INSERT OR REPLACE INTO job_own SELECT job_id,at,0 FROM job_changes WHERE job_id=? ORDER BY id DESC LIMIT 1",(job.id,))      # the time of that change, so that job_day.py knows it
        return dict(added=1,id=job.id)
    done = mutate(authorization,"owner","job-search:add",req,op)
    if done["added"]:
        try: job_fetch.rate_found(done["id"])
        except Exception as error: print("Job rating failed:",type(error).__name__,file=sys.stderr)      # it is saved, and the next fetch rates it
    return done
