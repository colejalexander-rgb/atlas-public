"""The owner's Job Search records: postings, what the owner decided about each, "not interested" answers, ratings and settings.

These are the owner's own records, not sample data, so only the owner's sign-in reads or writes them. They come from the older
Job Search app through job_search_import.py. An import travels in parts, because one request could not hold it. The parts wait in
job_staged, where nothing reads them, and the last step takes all of them or none.
"""
import json, re
from typing import ClassVar, Literal
from fastapi import APIRouter, Header, Query
from pydantic import Field
import core, job_records, screen
from adapters.jobsearch.posting import company_key
from core import Request, Strict, authenticate, digest, fail, mutate, store
from job_records import KINDS, PART, STATUSES, Moment

router = APIRouter(prefix="/v1/job-search")
# A posting's text is kept once, under its digest. It is most of the size, so the last step has little to write.
FIELDS = {kind:tuple("text" if name=="description" else name for name in model.model_fields) for kind,model in KINDS.items()}
SAID = dict(decisions=("notes","next_action"),passes=("detail","note"))        # the owner's own words

def tables(c):
    for kind,names in FIELDS.items(): c.execute(f"CREATE TABLE IF NOT EXISTS job_{kind}({','.join('id PRIMARY KEY NOT NULL' if n=='id' else n for n in names)})")
    c.execute("CREATE TABLE IF NOT EXISTS job_texts(digest TEXT PRIMARY KEY, text TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS job_staged(kind TEXT NOT NULL, id NOT NULL, data TEXT NOT NULL, PRIMARY KEY(kind,id))")
    # 1 is the one under way, 2 the last one that finished. as_of is the last time the older app wrote in that copy.
    c.execute("CREATE TABLE IF NOT EXISTS job_import(one INTEGER PRIMARY KEY CHECK(one IN (1,2)), id TEXT NOT NULL, as_of TEXT NOT NULL, parts INTEGER NOT NULL, got INTEGER NOT NULL, counts TEXT NOT NULL, finished REAL)")
    c.execute("CREATE TABLE IF NOT EXISTS job_settings(one INTEGER PRIMARY KEY CHECK(one=1), revision INTEGER NOT NULL, data TEXT NOT NULL, saved REAL NOT NULL)")

ImportId = Field(min_length=1,max_length=64,pattern=r'^[A-Za-z0-9_-]+$')
Count = Field(ge=0,le=10_000_000,strict=True)
class Counts(Strict):
    postings:int=Count
    decisions:int=Count
    passes:int=Count
    ratings:int=Count
    locals:int=Count
class Start(Request):
    import_id:str=ImportId
    as_of:Moment
    parts:int=Field(ge=1,le=10_000,strict=True)
    counts:Counts
class Part(Request):
    import_id:str=ImportId
    part:int=Field(ge=1,strict=True)
    records:str=Field(max_length=PART)   # lists of rows by kind, as JSON. The request log keeps its digest only
    digested:ClassVar=("records",)
class Finish(Request):
    import_id:str=ImportId
    update:bool=False
class NewSettings(Request):
    revision:int=Field(ge=0,strict=True)
    settings:str=Field(max_length=1_000_000)   # as JSON text, so that their order is kept
    digested:ClassVar=("settings",)
class Find(Request):
    words:str=Field(default="",max_length=200)
    status:Literal[("",*STATUSES,"hidden","none")]=""
    order:Literal["best","newest"]="best"
    start:int=Field(default=0,ge=0,le=1_000_000,strict=True)

def saved(c):
    """(revision, settings, what is wrong with them). Never the example, which would judge real postings by made-up facts."""
    row = c.execute("SELECT revision,data FROM job_settings").fetchone()
    if not row: return 0,None,"The Job Search settings are missing"
    try: return row[0],job_records.settings(row[1]),None
    except ValueError as error: return row[0],None,f"The saved Job Search settings no longer fit. {error}"
def settings(c):
    """For whatever judges a posting."""
    _,given,problem = saved(c)
    if problem: fail(409,problem)
    return given
def rows(c,kind,where="1",*args):
    return [dict(zip(FIELDS[kind],r)) for r in c.execute(f"SELECT {','.join(FIELDS[kind])} FROM job_{kind} WHERE {where}",args)]
def forget_parts(c):
    c.execute("DELETE FROM job_staged")
    c.execute("DELETE FROM job_texts WHERE digest NOT IN (SELECT text FROM job_postings WHERE text IS NOT NULL)")
def under_way(c,id):
    row = c.execute("SELECT parts,got,counts,as_of FROM job_import WHERE one=1 AND id=?",(id,)).fetchone()
    if not row: fail(409,"This import is over, or another one has started. Start again")
    return row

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
        return dict(rows=found,after=c.execute(f"SELECT rowid FROM job_{kind} WHERE id=?",(found[-1]["id"],)).fetchone()[0] if full else None)
@router.get("/postings/{id}")
def one(id:str,authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner")
        if not (found := rows(c,"postings","id=?",id)): fail(404,"No such posting")
        text = c.execute("SELECT text FROM job_texts WHERE digest=?",(found[0]["text"],)).fetchone()
        first = lambda kind:next(iter(rows(c,kind,"id=?",id)),None)
        return dict(posting=dict(found[0],text=text[0] if text else found[0]["text"]),decision=first("decisions"),rating=first("ratings"),local=first("locals"),passes=[dict(p,why=words_of(p["reasons"])) for p in rows(c,"passes","job_id=?",id)],
            shown=next(reasons(c,p) for p in shown(c) if p["id"]==id),repeats=[i for i, in c.execute("SELECT id FROM job_postings WHERE duplicate_of=? ORDER BY id",(id,))])

# ---- The screen (JOB-05)
PAGE = 25
SHOWN = """SELECT p.id,p.title,p.company,p.location,p.salary_text,p.salary_min,p.salary_max,p.first_seen,p.last_seen,p.active,p.link_status,p.duplicate_of,d.status,
 r.passed kept,r.rank,r.sal_min,r.sal_max,r.sal_source,r.scored_at,r.ai_scored_at,r.ai_verdict,r.rule_verdict,r.rule_components IS NOT NULL ruled,r.ai_fit IS NOT NULL AND r.components IS NOT NULL ai,
 l.passed near,l.score,l.hourly_min,l.hourly_max,l.pay_source,l.scored_at near_at
 FROM job_postings p LEFT JOIN job_decisions d ON d.id=p.id LEFT JOIN job_ratings r ON r.id=p.id LEFT JOIN job_locals l ON l.id=p.id"""
def words_of(text):
    """A saved JSON list of phrases. One that cannot be read is left out, not shown broken."""
    try: found = json.loads(text or "[]")
    except (ValueError,RecursionError): return []
    return [str(w) for w in found if isinstance(w,(str,int,float))] if isinstance(found,list) else []
PER_YEAR = {2080:"hourly",260:"daily",52:"weekly",26:"two-weekly",12:"monthly"}   # how the older app makes pay yearly
def numbers(wording): return [float(n.replace(",",""))*(1000 if k else 1) for n,k in re.findall(r"(\d[\d,]*(?:\.\d+)?)\s*(k\b)?",wording or "",re.I)]
def worked_from(low,high,wording):
    """What a yearly figure was worked out from, or None. The older app kept the wording, but not that it had multiplied."""
    said = numbers(wording)
    near = lambda times:any(abs(n*times-v)<=1 for n in said for v in (low,high) if v)
    if near(1): return None
    return next((name for times,name in PER_YEAR.items() if near(times)),None) or ("hourly" if re.search(r"/\s*h(ou)?r\b|\bhour(ly)?\b|\bhr\b",wording or "",re.I) else None)
def pay(p):
    """(pay in words, how the posting said it). A figure the older app worked out says so, and one its AI read says that."""
    dollars = lambda v:f"${v:,.2f}".removesuffix(".00")
    def span(low,high,unit): return (dollars(low) if low==high else f"{dollars(low)} to {dollars(high)}" if low and high else f"from {dollars(low)}" if low else f"up to {dollars(high)}")+unit
    if p["local"] and (p["hourly_min"] or p["hourly_max"]):
        low,high,wording = p["hourly_min"],p["hourly_max"],p["pay_source"] or p["salary_text"]
        return span(low,high," an hour")+(", worked out from yearly pay" if any(abs(n/2080-v)<.01 for n in numbers(wording) if n>=300 for v in (low,high) if v) else ""),wording
    low,high,wording = p["sal_min"],p["sal_max"],p["sal_source"]
    if not (low or high): low,high,wording = p["salary_min"],p["salary_max"],p["salary_text"]
    if wording=="posted": wording = None   # the older app's word for figures that came without any
    if not (low or high): return (wording or p["salary_text"] or "Pay unknown"),wording or p["salary_text"]
    if (wording or "").startswith("AI"): return span(low,high," a year")+" (AI read)",None
    if max(low or 0,high or 0)<300: return span(low,high," an hour"),wording   # too little for a year
    made = worked_from(low,high,wording)
    return span(low,high," a year")+(f", worked out from {made} pay" if made else ""),wording
def shown(c):
    """Every posting as the list needs it, with the owner's status and the one rating that counts."""
    cursor = c.execute(SHOWN); names = [n for n,*_ in cursor.description]; found = [dict(zip(names,r)) for r in cursor]
    refused,employers = set(),set()
    for job,company,reasons in c.execute("SELECT job_id,company,reasons FROM job_passes WHERE active=1"):
        if job: refused.add(job)
        if company and "company" in words_of(reasons): employers.add(company_key(company))
    for p in found: p["status"] = p["status"] or ("passed" if p["id"] in refused else None)
    # A decision about one copy of a posting is about the same job. The copy that is shown for the others goes first.
    decided = {}
    for p in sorted(found,key=lambda p:(bool(p["duplicate_of"]),p["id"])):
        if p["status"]: decided.setdefault(p["duplicate_of"] or p["id"],p)
    decided = {job:(p["id"],p["status"]) for job,p in decided.items()}
    for p in found:
        p["decided_on"],status = (None,None) if p["status"] else decided.get(p["duplicate_of"] or p["id"],(None,None))
        p["status"] = p["status"] or status or ("hidden" if employers and company_key(p["company"]) in employers else "none")
        # The older app's local list has its own rating, for a posting that its first list did not keep.
        near,kept = p.pop("near"),p.pop("kept"); p["local"],p["dropped"] = bool(near and not kept),kept==0 and not near
        ai,ruled,by_ai,by_rule,near_at,score = (p.pop(k) for k in ("ai","ruled","ai_verdict","rule_verdict","near_at","score"))
        if p["local"]: p.update(by="local",verdict=None,rank=score,rated=near_at)
        else: p.update(by="ai" if ai else "rules" if ruled else None,verdict=by_ai if ai else by_rule if ruled else None,rated=ai and p["ai_scored_at"] or p["scored_at"])
        if p["dropped"]: p.update(verdict=None,rank=None)   # what is left of its rating says nothing
        p["pay"],p["posted_pay"] = pay(p)
        for name in ("ai_scored_at","scored_at","salary_text","salary_min","salary_max","sal_min","sal_max","sal_source","hourly_min","hourly_max","pay_source"): del p[name]
    return found
def reasons(c,p):
    """Why, why not, what is missing and other remarks, from the rating that is shown."""
    p.update(summary=None,why=[],why_not=[],gaps=[],flags=[])
    if p["local"]:
        signals,flags = c.execute("SELECT signals,reasons FROM job_locals WHERE id=?",(p["id"],)).fetchone()
        p.update(why=words_of(signals),flags=words_of(flags))
    elif row := c.execute(f"SELECT ai_summary,{'ai_why,why_not,gaps' if p['by']=='ai' else 'rule_why,rule_why_not,rule_gaps'},reasons,ai_flags FROM job_ratings WHERE id=?",(p["id"],)).fetchone():
        p.update(dict(zip(("why","why_not","gaps"),map(words_of,row[1:4]))),summary=row[0] if p["by"]=="ai" else None,flags=words_of(row[4])+(words_of(row[5]) if p["by"]=="ai" else []))
    return p
@router.post("/find")
def find(req:Find,authorization:str|None=Header(None)):
    """A page of the list. It changes nothing. It is a POST so that what is searched for is in no address and no log."""
    with store(False) as c:
        authenticate(c,authorization,"owner")
        every,typed = shown(c),req.words.casefold().split()
        statuses = {}
        for p in every: statuses[p["status"]] = statuses.get(p["status"],0)+1
        found = [p for p in every if (not req.status or p["status"]==req.status) and all(w in f"{p['title']} {p['company']} {p['location'] or ''}".casefold() for w in typed)]
        found.sort(key=lambda p:p["id"]); found.sort(key=lambda p:p["first_seen"],reverse=True)
        if req.order=="best": found.sort(key=lambda p:-1 if p["rank"] is None else p["rank"],reverse=True)
        last = c.execute("SELECT as_of,finished FROM job_import WHERE one=2").fetchone()
        return dict(held=len(every),found=len(found),start=req.start,size=PAGE,rows=[reasons(c,p) for p in found[req.start:req.start+PAGE]],statuses=statuses,
            newest=max((p["first_seen"] for p in every),default=None),as_of=last and last[0],finished=last and last[1])

# What a change returns is written to the audit list, so it holds counts and never a record.
@router.post("/import")
def start(req:Start,authorization:str|None=Header(None)):
    def op(c,actor):
        forget_parts(c)
        c.execute("INSERT OR REPLACE INTO job_import VALUES(1,?,?,?,0,?,NULL)",(req.import_id,req.as_of,req.parts,json.dumps(req.counts.model_dump())))
        return dict(parts=req.parts,**req.counts.model_dump())
    return mutate(authorization,"owner","job-search:import-start",req,op)
@router.post("/import/part")
def take(req:Part,authorization:str|None=Header(None)):
    def op(c,actor):
        parts,got,*_ = under_way(c,req.import_id)
        if req.part!=got+1 or req.part>parts: fail(409,f"Part {got+1} of {parts} is next")
        try: given = json.loads(req.records)
        except (ValueError,RecursionError): fail(422,"The part is not JSON")
        if not isinstance(given,dict) or not given.keys()<=KINDS.keys() or not all(isinstance(v,list) for v in given.values()): fail(422,"The part has another shape")
        for kind,listed in given.items():
            for row in listed:
                try: row = job_records.checked(kind,row)
                except ValueError as error: fail(422,str(error))
                if any(row[k] and screen.secret(row[k]) for k in SAID.get(kind,())): fail(422,f"{kind}, ID {row['id']}: {screen.MESSAGE}")
                if kind=="postings":
                    text = row.pop("description")
                    row["text"] = digest(text) if text else text   # empty and missing stay two things
                    if text: c.execute("INSERT OR IGNORE INTO job_texts VALUES(?,?)",(row["text"],text))
                if not c.execute("INSERT OR IGNORE INTO job_staged VALUES(?,?,?)",(kind,row["id"],json.dumps(row))).rowcount: fail(422,f"{kind}, ID {row['id']}: given twice")
        c.execute("UPDATE job_import SET got=? WHERE one=1",(req.part,))
        return dict(part=req.part,rows=sum(map(len,given.values())))
    return mutate(authorization,"owner","job-search:import-part",req,op)
@router.post("/import/finish")
def finish(req:Finish,authorization:str|None=Header(None)):
    """All of the parts or none. A row that only Atlas holds stays."""
    def op(c,actor):
        parts,got,counts,as_of = under_way(c,req.import_id)
        held = {k:0 for k in KINDS}|dict(c.execute("SELECT kind,count(*) FROM job_staged GROUP BY kind"))
        if got!=parts or held!=json.loads(counts): fail(409,"Parts are missing. Nothing was imported")
        latest = c.execute("SELECT as_of FROM job_import WHERE one=2").fetchone()
        added,changed,first = 0,dict.fromkeys(KINDS,0),""
        for kind,names in FIELDS.items():
            for id,data in c.execute("SELECT id,data FROM job_staged WHERE kind=? ORDER BY rowid",(kind,)):
                new = json.loads(data); row = tuple(new[n] for n in names)
                here = c.execute(f"SELECT {','.join(names)} FROM job_{kind} WHERE id=?",(id,)).fetchone()
                if not here: c.execute(f"INSERT INTO job_{kind}({','.join(names)}) VALUES({','.join('?'*len(names))})",row); added += 1
                elif row!=here:
                    changed[kind] += 1; first = first or f"{kind}, ID {id}"
                    if req.update: c.execute(f"UPDATE job_{kind} SET {','.join(n+'=?' for n in names)} WHERE id=?",(*row,id))
        if first and latest and as_of<latest[0]: fail(409,f"This copy is older than what Atlas holds. The first difference is {first}. Nothing was imported")
        if first and not req.update: fail(409,"Atlas holds other values for "+", ".join(f"{n} {k}" for k,n in changed.items() if n)+f". The first is {first}. Nothing was imported")
        for kind,name in (("postings","duplicate_of"),("decisions","id"),("ratings","id"),("locals","id")):
            if lost := c.execute(f"SELECT id FROM job_{kind} WHERE {name} NOT IN (SELECT id FROM job_postings) LIMIT 1").fetchone(): fail(422,f"{kind}, ID {lost[0]}: its posting is missing. Nothing was imported")
        if c.execute("SELECT 1 FROM job_postings WHERE text<>'' AND text NOT IN (SELECT digest FROM job_texts)").fetchone(): fail(409,"A posting's text is missing. Nothing was imported")
        alone = c.execute("SELECT count(*) FROM job_postings WHERE id NOT IN (SELECT id FROM job_staged WHERE kind='postings')").fetchone()[0]
        forget_parts(c)
        c.execute("DELETE FROM job_import WHERE one=2"); c.execute("UPDATE job_import SET one=2,finished=?,as_of=?",(core.now(),max(as_of,latest[0]) if latest else as_of))   # an older copy that says the same makes nothing older
        return dict(added=added,changed=sum(changed.values()),already=sum(held.values())-added-sum(changed.values()),only_here=alone)
    return mutate(authorization,"owner","job-search:import",req,op)

@router.get("/settings")
def show(authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner")
        return dict(zip(("revision","settings","problem"),saved(c)))
@router.post("/settings")
def change(req:NewSettings,authorization:str|None=Header(None)):
    def op(c,actor):
        try: given = job_records.settings(req.settings)
        except ValueError as error: fail(422,f"The settings were not saved. {error}")
        if saved(c)[0]!=req.revision: fail(409,"The settings changed. Refresh first")
        c.execute("INSERT OR REPLACE INTO job_settings VALUES(1,?,?,?)",(req.revision+1,json.dumps(given),core.now()))
        return dict(revision=req.revision+1)
    return mutate(authorization,"owner","job-search:settings",req,op)
