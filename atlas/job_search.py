"""The owner's Job Search records: postings, what the owner decided about each, "not interested" answers, ratings and settings.

These are the owner's own records, not sample data, so only the owner's sign-in reads or writes them. They come from the older
Job Search app through job_search_import.py. An import travels in parts, because one request could not hold it. The parts wait in
job_staged, where nothing reads them, and the last step takes all of them or none.

The owner changes a decision here too (JOB-06). Every change is kept with the rows as they were before and after it, so it can be
undone, and so that an import knows what is the owner's own. What the owner changed in Atlas wins. What the older app says instead
is kept beside it, in job_theirs.

Atlas also fetches postings itself (job_fetch.py, JOB-07) and rates them (JOB-09). A posting that the fetch added is
taken over by the older app's row once, without --update. After that, and for a posting that a copy gave and the fetch has seen since, only
when each of them looked, and whether it is still listed, may differ without --update.
"""
import json, re
from datetime import date, datetime, timedelta, timezone
from typing import ClassVar, Literal
from fastapi import APIRouter, Header, Query
from pydantic import Field
import core, job_records, screen
from adapters.jobsearch import rating as scoring
from adapters.jobsearch.posting import company_key
from core import Request, Strict, authenticate, digest, fail, mutate, store
from job_records import KINDS, PART, STATUSES, Moment

router = APIRouter(prefix="/v1/job-search")
# A posting's text is kept once, under its digest. It is most of the size, so the last step has little to write.
FIELDS = {kind:tuple("text" if name=="description" else name for name in model.model_fields) for kind,model in KINDS.items()}
MINE = 1_000_000_000   # IDs of answers given in Atlas start here, so that no answer of the older app has the same one
SAID = dict(decisions=("notes","next_action"),passes=("detail","note"))        # the owner's own words
LOOKED = ("last_seen","active","link_status")   # what a fetch writes on a posting it did not add
UNCOMPARED = "not compared with a resume, so closeness, experience gaps and missing skills are left out"

def tables(c):
    for kind,names in FIELDS.items(): c.execute(f"CREATE TABLE IF NOT EXISTS job_{kind}({','.join('id PRIMARY KEY NOT NULL' if n=='id' else n for n in names)})")
    c.execute("CREATE TABLE IF NOT EXISTS job_texts(digest TEXT PRIMARY KEY, text TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS job_staged(kind TEXT NOT NULL, id NOT NULL, data TEXT NOT NULL, PRIMARY KEY(kind,id))")
    # 1 is the one under way, 2 the last one that finished. as_of is the last time the older app wrote in that copy.
    c.execute("CREATE TABLE IF NOT EXISTS job_import(one INTEGER PRIMARY KEY CHECK(one IN (1,2)), id TEXT NOT NULL, as_of TEXT NOT NULL, parts INTEGER NOT NULL, got INTEGER NOT NULL, counts TEXT NOT NULL, finished REAL)")
    c.execute("CREATE TABLE IF NOT EXISTS job_settings(one INTEGER PRIMARY KEY CHECK(one=1), revision INTEGER NOT NULL, data TEXT NOT NULL, saved REAL NOT NULL)")
    # what: [stage before, stage after, what else]. rows: [[kind, ID, the row before, the row after]]. Either row can be missing.
    c.execute("CREATE TABLE IF NOT EXISTS job_changes(id INTEGER PRIMARY KEY AUTOINCREMENT, job_id TEXT NOT NULL, at TEXT NOT NULL, what TEXT NOT NULL, rows TEXT NOT NULL, undone TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS job_theirs(kind TEXT NOT NULL, id NOT NULL, data TEXT NOT NULL, as_of TEXT NOT NULL, PRIMARY KEY(kind,id))")
    c.execute("CREATE TABLE IF NOT EXISTS job_fetched(id TEXT PRIMARY KEY, added INTEGER NOT NULL)")      # postings job_fetch.py saw or closed (JOB-07, JOB-08)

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
    status:Literal[("",*STATUSES,"hidden","none","differs")]=""
    order:Literal["best","newest"]="best"
    weak:bool=True         # False leaves out what is rated "skip" or was dropped, unless something is looked for (JOB-12)
    start:int=Field(default=0,ge=0,le=1_000_000,strict=True)

class Undo(Request):
    posting:str=Field(min_length=1,max_length=64)
    version:str=Field(min_length=1,max_length=64)   # of what the page showed
    digested:ClassVar=("posting","version")
class Decide(Undo):
    change:str=Field(max_length=20_000)             # a job_records.Change, as JSON text
    digested:ClassVar=("posting","version","change")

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
        # What the older app last said of the rows the owner's changes stand on or before: what waits, or else what was there first.
        older = {**{id:row for (k,id),row in mine(c).items() if k==kind and row},**{id:json.loads(d) for id,d in c.execute("SELECT id,data FROM job_theirs WHERE kind=?",(kind,))}}
        return dict(rows=found,older=list(older.values()),yours=sorted({*(id for k,id in mine(c) if k==kind),*(id for id, in c.execute("SELECT id FROM job_theirs WHERE kind=?",(kind,)))}),after=c.execute(f"SELECT rowid FROM job_{kind} WHERE id=?",(found[-1]["id"],)).fetchone()[0] if full else None)
# These ask for nothing more, whatever next step was once written on them.
OVER = ("rejected","withdrawn","closed","passed")
@router.get("/due")
def due(day:date,authorization:str|None=Header(None)):
    """The next steps that are late or due within a week of day, which is the owner's own date. For Today (ORB-5)."""
    with store(False) as c:
        authenticate(c,authorization,"owner")
        rows = c.execute(f"""SELECT d.id,p.title,p.company,d.next_action,substr(d.next_action_at,1,10) FROM job_decisions d JOIN job_postings p ON p.id=d.id
            WHERE d.status NOT IN ({','.join('?'*len(OVER))}) AND d.next_action_at<>'' ORDER BY 5,d.id""",OVER).fetchall()
        found = []
        for id,title,company,step,at in rows:
            # The older app let anything be typed as a date. One that is none has no place in a list by date.
            try: left = (date.fromisoformat(at)-day).days
            except ValueError: continue
            if left<=7: found.append(dict(id=id,title=title,company=company,next_action=step,day=at,days=left))
        return dict(held=c.execute("SELECT EXISTS(SELECT 1 FROM job_postings)").fetchone()[0]==1,due=found)

@router.get("/postings/{id}")
def one(id:str,authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner")
        if not (found := rows(c,"postings","id=?",id)): fail(404,"No such posting")
        text = c.execute("SELECT text FROM job_texts WHERE digest=?",(found[0]["text"],)).fetchone()
        first = lambda kind:next(iter(rows(c,kind,"id=?",id)),None)
        return dict(posting=dict(found[0],text=text[0] if text else found[0]["text"]),decision=first("decisions"),rating=first("ratings"),local=first("locals"),passes=[dict(p,why=words_of(p["reasons"])) for p in rows(c,"passes","job_id=?",id)],
            fetched=bool(c.execute("SELECT 1 FROM job_fetched f JOIN job_ratings r ON r.id=f.id WHERE f.id=? AND f.added=1 AND r.rank IS NULL",(id,)).fetchone()),
            change=standing(c,p := listed(c,id)),shown=reasons(c,p),repeats=[i for i, in c.execute("SELECT id FROM job_postings WHERE duplicate_of=? ORDER BY id",(id,))])

# ---- The screen (JOB-05)
PAGE = 25
SHOWN = """SELECT p.id,p.title,p.company,p.location,p.salary_text,p.salary_min,p.salary_max,p.first_seen,p.last_seen,p.active,p.link_status,p.duplicate_of,d.status,
 r.passed kept,r.rank,r.sal_min,r.sal_max,r.sal_source,r.scored_at,r.ai_scored_at,r.ai_verdict,r.rule_verdict,r.rule_components IS NOT NULL ruled,r.ai_fit IS NOT NULL AND r.components IS NOT NULL ai,f.added=1 own,
 l.passed near,l.score,l.hourly_min,l.hourly_max,l.pay_source,l.scored_at near_at
 FROM job_postings p LEFT JOIN job_decisions d ON d.id=p.id LEFT JOIN job_ratings r ON r.id=p.id LEFT JOIN job_locals l ON l.id=p.id LEFT JOIN job_fetched f ON f.id=p.id"""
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
def lead(c,id): return (c.execute("SELECT coalesce(duplicate_of,id) FROM job_postings WHERE id=?",(id,)).fetchone() or (id,))[0]
def about(c,kind,row):
    """The job a decision or answer is about, by the first of its copies, or else the employer."""
    job = row["id"] if kind=="decisions" else row["job_id"]
    return lead(c,job) if job else company_key(row["company"])
def shown(c):
    """Every posting as the list needs it, with the owner's status and the one rating that counts."""
    cursor = c.execute(SHOWN); names = [n for n,*_ in cursor.description]; found = [dict(zip(names,r)) for r in cursor]
    refused,employers = set(),set()
    for job,company,reasons in c.execute("SELECT job_id,company,reasons FROM job_passes WHERE active=1"):
        if job: refused.add(job)
        if company and "company" in words_of(reasons): employers.add(company_key(company))
    for p in found: p["status"] = p["status"] or ("passed" if p["id"] in refused else None)
    other = {about(c,kind,json.loads(d)) for kind,d in c.execute("SELECT kind,data FROM job_theirs")}
    for p in found: p["differs"] = bool(other and {p["duplicate_of"] or p["id"],company_key(p["company"])}&other)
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
        ai,ruled,own,by_ai,by_rule,near_at,score = (p.pop(k) for k in ("ai","ruled","own","ai_verdict","rule_verdict","near_at","score"))
        if p["local"]: p.update(by="local",verdict=None,rank=score,rated=near_at)
        else: p.update(by="ai" if ai else ("atlas" if own else "rules") if ruled else None,verdict=by_ai if ai else by_rule if ruled else None,rated=ai and p["ai_scored_at"] or p["scored_at"])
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
    elif row := c.execute(f"SELECT ai_summary,{'ai_why,why_not,gaps' if p['by']=='ai' else 'rule_why,rule_why_not,rule_gaps'},reasons,ai_flags,kw_missing FROM job_ratings WHERE id=?",(p["id"],)).fetchone():
        p.update(dict(zip(("why","why_not","gaps"),map(words_of,row[1:4]))),summary=row[0] if p["by"]=="ai" else None,flags=words_of(row[4])+(words_of(row[5]) if p["by"]=="ai" else []))
        if p["by"]=="atlas" and row[6] is None: p["flags"].append(UNCOMPARED)      # Atlas holds no words of a resume
        # A label of the pay settings at the fetch would say the opposite of a rating made with today's.
        if p["by"]=="atlas" and "pay meets your target" in p["why"]: p["flags"] = [f for f in p["flags"] if not f.startswith("compromise pay")]
    return p
def is_weak(p): return p["status"]=="none" and (p["verdict"]=="skip" or p["dropped"])
@router.post("/find")
def find(req:Find,authorization:str|None=Header(None)):
    """A page of the list. It changes nothing. It is a POST so that what is searched for is in no address and no log."""
    with store(False) as c:
        authenticate(c,authorization,"owner")
        every,typed = shown(c),req.words.casefold().split()
        statuses = {}
        for p in every: statuses[p["status"]] = statuses.get(p["status"],0)+1
        found = [p for p in every if (not req.status or (p["differs"] if req.status=="differs" else p["status"]==req.status)) and all(w in f"{p['title']} {p['company']} {p['location'] or ''}".casefold() for w in typed)]
        weak = sum(map(is_weak,found)) if not (req.weak or typed or req.status not in ("","none")) else 0
        if weak: found = [p for p in found if not is_weak(p)]
        found.sort(key=lambda p:p["id"]); found.sort(key=lambda p:p["first_seen"],reverse=True)
        if req.order=="best": found.sort(key=lambda p:-1 if p["rank"] is None else p["rank"],reverse=True)
        last = c.execute("SELECT as_of,finished FROM job_import WHERE one=2").fetchone()
        hiding = hidings(c)
        return dict(held=len(every),found=len(found),weak=weak,start=req.start,size=PAGE,rows=[dict(reasons(c,p),version=standing(c,p,hiding)["version"]) for p in found[req.start:req.start+PAGE]],statuses=statuses,differs=sum(p["differs"] for p in every),
            newest=max((p["first_seen"] for p in every),default=None),as_of=last and last[0],finished=last and last[1])

# ---- What the owner changes (JOB-06)
def listed(c,id): return next((p for p in shown(c) if p["id"]==id),None) or fail(404,"No such posting")
def hidings(c): return [p for p in rows(c,"passes","active=1 AND company IS NOT NULL ORDER BY id") if "company" in words_of(p["reasons"])]
def live(c): return [(id,json.loads(r)) for id,r in c.execute("SELECT id,rows FROM job_changes WHERE undone IS NULL ORDER BY id")]
def mine(c):
    """Every row that a change of the owner's stands on, with what it was before the first of them."""
    first = {}
    for _,changed in live(c):
        for kind,id,before,_ in changed: first.setdefault((kind,id),before)
    return first
def touched(c): return {lead(c,job) for job, in c.execute("SELECT DISTINCT job_id FROM job_changes WHERE undone IS NULL")}
def held(c,kind,id): return next(iter(rows(c,kind,"id=?",id)),None)
def put(c,kind,id,row):
    names = FIELDS[kind]
    if row is None: c.execute(f"DELETE FROM job_{kind} WHERE id=?",(id,))
    else: c.execute(f"INSERT INTO job_{kind}({','.join(names)}) VALUES({','.join('?'*len(names))}) ON CONFLICT(id) DO UPDATE SET {','.join(f'{n}=excluded.{n}' for n in names)}",[row[n] for n in names])
def standing(c,p,hiding=None):
    """What stands about one posting, and its version. A page sends the version back, so that nothing is changed from an old view."""
    on,key = p["decided_on"] or p["id"],company_key(p["company"])   # a repeat has its decision on another copy
    hiding = [h for h in (hidings(c) if hiding is None else hiding) if key and company_key(h["company"])==key]
    decision,answers = held(c,"decisions",on),rows(c,"passes","job_id=? ORDER BY id",on)
    changes = c.execute("SELECT id,at,what,rows,undone FROM job_changes WHERE job_id=? ORDER BY id DESC",(on,)).fetchall()
    theirs = [dict(kind=k,row=json.loads(d),as_of=t) for k,d,t in c.execute("SELECT kind,data,as_of FROM job_theirs ORDER BY kind,id")]
    theirs = [t for t in theirs if about(c,t["kind"],t["row"]) in (lead(c,on),key)]
    last = next((r for r in changes if not r[4]),None)
    # An employer can be shown again from another of its postings. That one is undone first.
    undo = last and dict(what=json.loads(last[2]),at=last[1],later=any(held(c,k,i)!=after for k,i,_,after in json.loads(last[3])))
    return dict(on=on,decision=decision,answers=[dict(a,why=words_of(a["reasons"])) for a in answers],hiding=hiding,theirs=theirs,undo=undo,
        history=[dict(at=at,what=json.loads(what),undone=undone) for _,at,what,_,undone in changes],resumes=[r for r, in c.execute("SELECT DISTINCT resume_variant FROM job_decisions WHERE resume_variant<>'' ORDER BY 1")],
        version=digest(json.dumps([on,decision,answers,hiding,theirs,[(r[0],r[4]) for r in changes],undo])))
def current(c,req):
    p = listed(c,req.posting); s = standing(c,p)
    if s["version"]!=req.version: fail(409,"What you decided about this posting has changed since this page read it. Nothing was saved")
    return p,s
def moment(): return datetime.fromtimestamp(core.now(),timezone.utc).isoformat(timespec="seconds")
def teaches(reasons,note): return bool(job_records.LESSONS&{*reasons} or "other" in reasons and note)
def keep(c,on,what,changed):
    """Write the rows and the change itself. changed: (kind, ID or None for a new answer, the new row)."""
    n = c.execute("INSERT INTO job_changes(job_id,at,what,rows) VALUES(?,?,?,'')",(on,moment(),json.dumps(what))).lastrowid
    done = []
    for kind,id,row in changed:
        if id is None: id = MINE+n; row = dict(row,id=id)
        before = held(c,kind,id); put(c,kind,id,job_records.checked(kind,row)); done.append([kind,id,before,row])
    c.execute("UPDATE job_changes SET rows=? WHERE id=?",(json.dumps(done),n))
KEPT = ("title","company","location","url","salary_text","salary_min","salary_max","text")
def keep_copy(c,id,at,shown):
    """The posting as it reads now, for the day an employer calls. Called where a decision becomes Applied. shown is
    the posting on the page. The decision, id, can stand on another copy of it."""
    p = rows(c,"postings","id=?",shown)[0]
    text = c.execute("SELECT text FROM job_texts WHERE digest=?",(p["text"],)).fetchone()
    c.execute("INSERT OR REPLACE INTO job_copies VALUES(?,?,?)",(id,at,json.dumps(dict({k:p[k] for k in KEPT},text=text[0] if text else p["text"]))))
def answer(on,posting,reasons,**more): return dict(dict.fromkeys(FIELDS["passes"]),job_id=on,company=posting["company"].strip(),reasons=json.dumps(reasons),created_at=moment(),active=1,**more)

# What a change returns is written to the audit list, so it holds counts and never a record.
def only_fetched(c):
    """A job that Atlas's fetch added, and that this copy brings under another ID, is listed once: under the older
    app's ID. Where something is decided about Atlas's one, it stays and points there, so the decision holds for both."""
    staged = {}
    for id,data in c.execute("SELECT id,data FROM job_staged WHERE kind='postings'"):
        row = json.loads(data)
        if not row["duplicate_of"] and row["dedupe_key"]: staged.setdefault(row["dedupe_key"],id)
    here = {id for id, in c.execute("SELECT id FROM job_staged WHERE kind='postings'")}
    said = {job for job, in c.execute("SELECT job_id FROM job_changes UNION SELECT id FROM job_decisions UNION SELECT job_id FROM job_passes")}
    added = {id for id, in c.execute("SELECT id FROM job_fetched WHERE added=1")}      # never one that a copy gave first
    for id,key in c.execute("SELECT id,dedupe_key FROM job_postings WHERE duplicate_of IS NULL").fetchall():
        if id not in added or id in here or key not in staged: continue
        # The fetch found this job, so the copy's posting of it was found too, unless Atlas's one was gone before the
        # comparison began: then it was an earlier opening (JOB-08). 3, as the fetch wrote nothing on it.
        c.execute("""INSERT INTO job_fetched SELECT ?,3 FROM job_postings WHERE id=? AND (active OR last_seen>=coalesce((SELECT json_extract(data,'$.since') FROM job_fetch),''))
            ON CONFLICT(id) DO UPDATE SET added=0 WHERE added=2""",(staged[key],id))
        if id in said or c.execute("SELECT 1 FROM job_postings WHERE duplicate_of=?",(id,)).fetchone():
            c.execute("UPDATE job_postings SET duplicate_of=? WHERE id=? OR duplicate_of=?",(staged[key],id,id))
        else:
            for table in ("postings","ratings","fetched"): c.execute(f"DELETE FROM job_{table} WHERE id=?",(id,))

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
    """All of the parts or none. A row that only Atlas holds stays, and so does what the owner decided in Atlas."""
    def op(c,actor):
        parts,got,counts,as_of = under_way(c,req.import_id)
        staged = {k:0 for k in KINDS}|dict(c.execute("SELECT kind,count(*) FROM job_staged GROUP BY kind"))
        if got!=parts or staged!=json.loads(counts): fail(409,"Parts are missing. Nothing was imported")
        latest = c.execute("SELECT as_of FROM job_import WHERE one=2").fetchone()
        fetched = dict(c.execute("SELECT id,added FROM job_fetched"))      # 1: the fetch added it and no copy has held it
        only_fetched(c)
        ours,jobs,news,kept,both = mine(c),touched(c),not latest or as_of>=latest[0],0,0
        added,changed,first = 0,dict.fromkeys(KINDS,0),""
        for kind,names in FIELDS.items():
            for id,data in c.execute("SELECT id,data FROM job_staged WHERE kind=? ORDER BY rowid",(kind,)):
                new = json.loads(data); row = tuple(new[n] for n in names)
                here = c.execute(f"SELECT {','.join(names)} FROM job_{kind} WHERE id=?",(id,)).fetchone()
                # The older app's word counts only for a posting the owner has not touched in Atlas.
                if (kind,id) in ours or kind in ("decisions","passes") and about(c,kind,new) in jobs:
                    differ = row!=here; kept += differ; differ = differ and ((kind,id) not in ours or new!=ours[kind,id]); both += differ
                    if news: c.execute("DELETE FROM job_theirs WHERE kind=? AND id=?",(kind,id))
                    if news and differ: c.execute("INSERT INTO job_theirs VALUES(?,?,?,?)",(kind,id,data,as_of))
                elif not here: c.execute(f"INSERT INTO job_{kind}({','.join(names)}) VALUES({','.join('?'*len(names))})",row); added += 1
                elif row!=here:
                    taken = kind in ("postings","ratings") and fetched.get(id)==1      # the copy takes over what the fetch added
                    looked = kind=="postings" and fetched.get(id) in (0,1,2) and all(n in LOOKED or a==b for n,a,b in zip(names,row,here))
                    if looked and not news:      # an older copy may not close what is still listed
                        was = dict(zip(names,here)); looked = new["active"]>=was["active"] and (new["link_status"] not in ("closed","broken") or new["link_status"]==was["link_status"])
                    if not (taken or looked): changed[kind] += 1; first = first or f"{kind}, ID {id}"
                    if req.update or taken or looked: c.execute(f"UPDATE job_{kind} SET {','.join(n+'=?' for n in names)} WHERE id=?",(*row,id))
        if first and latest and as_of<latest[0]: fail(409,f"This copy is older than what Atlas holds. The first difference is {first}. Nothing was imported")
        if first and not req.update: fail(409,"Atlas holds other values for "+", ".join(f"{n} {k}" for k,n in changed.items() if n)+f". The first is {first}. Nothing was imported")
        for kind,name in (("postings","duplicate_of"),("decisions","id"),("ratings","id"),("locals","id")):
            if lost := c.execute(f"SELECT id FROM job_{kind} WHERE {name} NOT IN (SELECT id FROM job_postings) LIMIT 1").fetchone(): fail(422,f"{kind}, ID {lost[0]}: its posting is missing. Nothing was imported")
        if c.execute("SELECT 1 FROM job_postings WHERE text<>'' AND text NOT IN (SELECT digest FROM job_texts)").fetchone(): fail(409,"A posting's text is missing. Nothing was imported")
        alone = c.execute("SELECT count(*) FROM job_postings WHERE id NOT IN (SELECT id FROM job_staged WHERE kind='postings')").fetchone()[0]
        # What Atlas rated is the older app's from here on. Where the copy rates none, Atlas's rating goes, so that it is not taken for that app's.
        c.execute("""UPDATE job_ratings SET kw_score=NULL,kw_hits=NULL,kw_missing=NULL,rule_components=NULL,rule_verdict=NULL,rule_why=NULL,rule_why_not=NULL,rule_gaps=NULL,rank=NULL
            WHERE id IN (SELECT id FROM job_fetched WHERE added=1) AND id IN (SELECT id FROM job_staged WHERE kind='postings') AND id NOT IN (SELECT id FROM job_staged WHERE kind='ratings')""")
        c.execute("UPDATE job_fetched SET added=0 WHERE added=1 AND id IN (SELECT id FROM job_staged WHERE kind='postings')")
        forget_parts(c)
        c.execute("DELETE FROM job_import WHERE one=2"); c.execute("UPDATE job_import SET one=2,finished=?,as_of=?",(core.now(),max(as_of,latest[0]) if latest else as_of))   # an older copy that says the same makes nothing older
        return dict(added=added,changed=sum(changed.values()),already=sum(staged.values())-added-sum(changed.values())-kept,only_here=alone,**dict(kept=kept,both=both) if kept else {})
    return mutate(authorization,"owner","job-search:import",req,op)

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
            if "rating" in given: scoring.check(given["rating"])      # settings without the part are whole: nothing is rated
        except (ValueError,RecursionError) as error: fail(422,f"The settings were not saved. {error}")
        if saved(c)[0]!=req.revision: fail(409,"The settings changed. Refresh first")
        c.execute("INSERT OR REPLACE INTO job_settings VALUES(1,?,?,?)",(req.revision+1,json.dumps(given),core.now()))
        return dict(revision=req.revision+1)
    return mutate(authorization,"owner","job-search:settings",req,op)
@router.post("/decide")
def decide(req:Decide,authorization:str|None=Header(None)):
    """One change to what the owner decided, by the older app's rules."""
    def op(c,actor):
        try: given = job_records.change(req.change)
        except ValueError as error: fail(422,f"Nothing was saved. {error}")
        if any(screen.secret(t) for t in (given.note,given.detail,given.next_action,given.resume_variant) if t): fail(422,screen.MESSAGE)
        p,s = current(c,req)
        on,was = s["on"],s["decision"] or dict.fromkeys(FIELDS["decisions"],None)
        posting = held(c,"postings",on); stage = was["status"]
        if given.take_back is not None:
            taken = next((a for a in rows(c,"passes","job_id=? AND active=1",on) if a["id"]==given.take_back),None)
            if not taken: fail(404,"No such answer")
            if taken["id"] in [h["id"] for h in s["hiding"]]: fail(409,"This answer hides an employer. Show the employer again instead")
            keep(c,on,[stage,stage,"back"],[("passes",taken["id"],dict(taken,active=0))])
        elif given.employer=="hide":
            if not company_key(p["company"]): fail(422,"This posting names no employer")
            if s["hiding"]: return dict(changed=0)
            keep(c,on,[stage,stage,"hide"],[("passes",None,answer(None,p,["company"]))])
        elif given.employer=="show":
            if not s["hiding"]: return dict(changed=0)
            changed = []
            for h in s["hiding"]:
                rest = [r for r in words_of(h["reasons"]) if r!="company"]
                changed.append(("passes",h["id"],dict(h,reasons=json.dumps(rest)) if teaches(rest,h["note"]) else dict(h,active=0)))
            keep(c,on,[stage,stage,"show"],changed)
        else:
            row = dict(was,id=on,status=given.status or stage,lane=was["lane"] or ("bridge" if p["local"] else None))   # the older app's word for its local list
            if not row["status"]: fail(422,"Nothing was saved. Choose a status first")
            if given.status=="applied": row["applied_at"] = was["applied_at"] or moment()
            for name in ("next_action","next_action_at","resume_variant"):
                if (typed := getattr(given,name)) is not None and typed!=(was[name] or ""): row[name] = typed or None
            if row["next_action_at"] and not row["next_action"]: row["next_action"] = "Follow up"
            reasons,note = [r for r in job_records.REASONS if r in (given.reasons or ())]," ".join(given.note.split())
            detail = given.detail if "experience" in reasons else ""
            line = note
            if given.reasons is not None:
                said = ", ".join(job_records.REASONS[r]+(f" ({detail})" if r=="experience" and detail else "") for r in reasons)
                line = "Not interested"+(f": {said}" if said else "")+(f". {note}" if note else "")
            if line:
                try: near = abs(job_records.date(given.day)-datetime.fromtimestamp(core.now(),timezone.utc).date())<=timedelta(days=1)
                except ValueError: near = False
                if not near: fail(422,"Nothing was saved. The day on this device is not today's")
                row["notes"] = (was["notes"]+"\n" if was["notes"] else "")+f"[{given.day}] {line}"
            if row==dict(was,id=on,lane=row["lane"]): return dict(changed=0)
            changed = [("decisions",on,dict(row,updated_at=moment()))]
            # An answer that teaches nothing and hides nobody is only in the notes.
            if given.reasons is not None and (teaches(reasons,"") or note or "company" in reasons): changed.append(("passes",None,answer(on,posting,reasons,title=posting["title"],detail=detail or None,note=note or None)))
            also = [name for name,yes in (("reasons",reasons),("note",note),("next",any(row[n]!=was[n] for n in ("next_action","next_action_at"))),("resume",row["resume_variant"]!=was["resume_variant"]),("hide","company" in reasons)) if yes]
            keep(c,on,[stage,row["status"],*also],changed)
            if row["applied_at"]!=was["applied_at"]: keep_copy(c,on,row["applied_at"],p["id"])       # as it reads on the day (JOB-14)
        return dict(changed=1)
    return mutate(authorization,"owner","job-search:decide",req,op)
@router.post("/undo")
def undo(req:Undo,authorization:str|None=Header(None)):
    """Put back what was there before the last change. Under the first one that is what the older app said last."""
    def op(c,actor):
        _,s = current(c,req)
        last = c.execute("SELECT id,rows FROM job_changes WHERE job_id=? AND undone IS NULL ORDER BY id DESC LIMIT 1",(s["on"],)).fetchone()
        if not last: fail(409,"There is no change to undo")
        if s["undo"]["later"]: fail(409,"The same employer was changed from another posting after this. Undo that change first")
        for kind,id,before,_ in json.loads(last[1]): put(c,kind,id,before)
        c.execute("UPDATE job_changes SET undone=? WHERE id=?",(moment(),last[0]))
        # What an import kept apart is taken once nothing of the owner's stands against it.
        ours,jobs = mine(c),touched(c)
        for kind,id,data in c.execute("SELECT kind,id,data FROM job_theirs").fetchall():
            if (kind,id) in ours or about(c,kind,row := json.loads(data)) in jobs: continue
            put(c,kind,id,row); c.execute("DELETE FROM job_theirs WHERE kind=? AND id=?",(kind,id))
        return dict(changed=1)
    return mutate(authorization,"owner","job-search:undo",req,op)
