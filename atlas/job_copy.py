"""The older Job Search app's records, brought over from a copy of it (JOB-04). job_search_import.py sends them.

An import travels in parts, because one request could not hold it. The parts wait in job_staged, where nothing reads them, and
the last step takes all of them or none. What the owner changed in Atlas wins (JOB-06).

Atlas also fetches postings itself (job_fetch.py, JOB-07) and rates them (JOB-09). A posting that the fetch added is
taken over by the older app's row once, without --update. After that, and for a posting that a copy gave and the fetch has seen since, only
when each of them looked, and whether it is still listed, may differ without --update.

A posting that a copy gave and a later one lacks is marked as having left the copy (JOB-15). Its row stays as it was.
"""
import json
from datetime import datetime, timedelta
from typing import ClassVar
from fastapi import APIRouter, Header
from pydantic import Field
import core, job_list, job_records, screen
from core import Request, Strict, digest, fail, mutate
from job_decisions import mine, touched
from job_records import KINDS, PART, Moment
from job_store import FIELDS, about, decided, give_way

router = APIRouter(prefix="/v1/job-search")
SAID = dict(decisions=("notes","next_action"),passes=("detail","note"))        # the owner's own words
OWN_EYES = timedelta(days=2)     # a posting Atlas's fetch found this long before a copy was written has not left. A fetch runs about twice a day
FEW = 5                          # this many missing are never too many, unless the copy brings no posting at all
LOOKED = ("last_seen","active","link_status")   # what a fetch writes on a posting it did not add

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
    accept_missing:bool=False      # the owner says that the copy is whole, however much it lacks

def forget_parts(c):
    c.execute("DELETE FROM job_staged")
    c.execute("DELETE FROM job_texts WHERE digest NOT IN (SELECT text FROM job_postings WHERE text IS NOT NULL)")
def under_way(c,id):
    row = c.execute("SELECT parts,got,counts,as_of FROM job_import WHERE one=1 AND id=?",(id,)).fetchone()
    if not row: fail(409,"This import is over, or another one has started. Start again")
    return row

# What a change returns is written to the audit list, so it holds counts and never a record.
def only_fetched(c):
    """A job that Atlas's fetch added, and that this copy brings under another ID, is listed once: under the older
    app's ID. Where something is decided about Atlas's one, it stays and points there, so the decision holds for both."""
    staged = {}
    for id,data in c.execute("SELECT id,data FROM job_staged WHERE kind='postings'"):
        row = json.loads(data)
        if not row["duplicate_of"] and row["dedupe_key"] and not row["dedupe_key"].startswith("|"): staged.setdefault(row["dedupe_key"],id)
    here = {id for id, in c.execute("SELECT id FROM job_staged WHERE kind='postings'")}
    said = decided(c)
    added = {id for id, in c.execute("SELECT id FROM job_fetched WHERE added=1")}      # never one that a copy gave first
    for id,key in c.execute("SELECT id,dedupe_key FROM job_postings WHERE duplicate_of IS NULL").fetchall():
        if id not in added or id in here or key not in staged: continue
        yours = c.execute("SELECT 1 FROM job_own WHERE id=? AND seen=0",(id,)).fetchone()      # the owner added it, and no fetch has found it
        # The fetch found this job, so the copy's posting of it was found too, unless Atlas's one was gone before the
        # comparison began: then it was an earlier opening (JOB-08). 3, as the fetch wrote nothing on it.
        if not yours: c.execute("""INSERT INTO job_fetched SELECT ?,3 FROM job_postings WHERE id=? AND (active OR last_seen>=coalesce((SELECT json_extract(data,'$.since') FROM job_fetch),''))
            ON CONFLICT(id) DO UPDATE SET added=0 WHERE added=2""",(staged[key],id))
        c.execute("INSERT INTO job_signs(id,found) SELECT ?,found FROM job_signs WHERE id=? AND found IS NOT NULL ON CONFLICT(id) DO UPDATE SET found=max(coalesce(found,''),excluded.found)",(staged[key],id))
        give_way(c,id,staged[key],said)

def left_the_copy(c,as_of,sure):
    """Mark what a copy once gave and this one lacks. Returns (how many now, how many came back, how many are missing but
    too many to believe). What a fetch found itself shortly before the copy was written, or since, is not missing."""
    here = "SELECT id FROM job_staged WHERE kind='postings'"
    back = c.execute(f"UPDATE job_signs SET absent=NULL WHERE absent IS NOT NULL AND id IN ({here})").rowcount
    since = (datetime.fromisoformat(as_of)-OWN_EYES).isoformat(timespec="seconds")
    # Before there was job_signs only last_seen says when a fetch saw it. It can be the older app's own, which waits two days at most.
    lost = [id for id, in c.execute(f"""SELECT p.id FROM job_postings p LEFT JOIN job_fetched f ON f.id=p.id LEFT JOIN job_signs s ON s.id=p.id
        WHERE coalesce(f.added,0)<>1 AND s.absent IS NULL AND coalesce(s.found,CASE f.added WHEN 0 THEN p.last_seen END,'')<? AND p.id NOT IN ({here})""",(since,))]
    if lost and not sure:
        # Only an open posting without a decision can be hidden by mistake, so only those are counted, on both sides.
        offered = {p["id"] for p in job_list.shown(c) if job_list.undecided(p) and not p["gone"]}
        held = {id for id, in c.execute(here)}; hidden,brought = len(offered.intersection(lost)),len(offered&held)
        if not held or hidden and not brought or hidden>=FEW and 3*hidden>brought+hidden: return 0,back,hidden or len(lost)
    c.executemany("INSERT INTO job_signs(id,absent) VALUES(?,?) ON CONFLICT(id) DO UPDATE SET absent=excluded.absent",[(id,as_of) for id in lost])
    return len(lost),back,0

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
def rated_again(names,new,here):
    """Whether Atlas rated the row that it holds, and the copy says nothing else that is new."""
    return '"scale"' in (dict(zip(names,here))["rule_components"] or "") and all(a==b for n,a,b in zip(names,new,here) if n not in job_records.RATED)
@router.post("/import/finish")
def finish(req:Finish,authorization:str|None=Header(None)):
    """All of the parts or none. A row that only Atlas holds stays, and so does what the owner decided in Atlas."""
    def op(c,actor):
        parts,got,counts,as_of = under_way(c,req.import_id)
        staged = {k:0 for k in KINDS}|dict(c.execute("SELECT kind,count(*) FROM job_staged GROUP BY kind"))
        if got!=parts or staged!=json.loads(counts): fail(409,"Parts are missing. Nothing was imported")
        latest = c.execute("SELECT as_of,counts FROM job_import WHERE one=2").fetchone()
        fetched = dict(c.execute("SELECT id,added FROM job_fetched"))      # 1: the fetch added it and no copy has held it
        only_fetched(c)
        ours,jobs,news,kept,both = mine(c),touched(c),not latest or as_of>=latest[0],0,0
        added,changed,first = 0,dict.fromkeys(KINDS,0),""
        closed = dict(c.execute("SELECT id,closed FROM job_signs WHERE closed IS NOT NULL"))
        for kind,names in FIELDS.items():
            for id,data in c.execute("SELECT id,data FROM job_staged WHERE kind=? ORDER BY rowid",(kind,)):
                new = json.loads(data)
                if kind=="postings" and new["active"] and id in closed:      # a fetch closed it. Open again only if the older app saw it later
                    if new["last_seen"]<=closed[id]: new["active"] = 0
                    else: c.execute("UPDATE job_signs SET closed=NULL WHERE id=?",(id,))
                row = tuple(new[n] for n in names)
                here = c.execute(f"SELECT {','.join(names)} FROM job_{kind} WHERE id=?",(id,)).fetchone()
                # The older app's word counts only for a posting the owner has not touched in Atlas.
                if (kind,id) in ours or kind in ("decisions","passes") and about(c,kind,new) in jobs:
                    differ = row!=here; kept += differ; differ = differ and ((kind,id) not in ours or new!=ours[kind,id]); both += differ
                    if news: c.execute("DELETE FROM job_theirs WHERE kind=? AND id=?",(kind,id))
                    if news and differ: c.execute("INSERT INTO job_theirs VALUES(?,?,?,?)",(kind,id,data,as_of))
                elif not here: c.execute(f"INSERT INTO job_{kind}({','.join(names)}) VALUES({','.join('?'*len(names))})",row); added += 1
                elif row!=here:
                    if kind=="ratings" and rated_again(names,row,here): continue      # only what Atlas rated again differs (JOB-30)
                    taken = kind in ("postings","ratings","locals") and fetched.get(id)==1      # the copy takes over what the fetch added
                    looked = kind=="postings" and fetched.get(id) in (0,1,2) and all(n in LOOKED or a==b for n,a,b in zip(names,row,here))
                    if looked and not news:      # an older copy may not close what is still listed
                        was = dict(zip(names,here)); looked = new["active"]>=was["active"] and (new["link_status"] not in ("closed","broken") or new["link_status"]==was["link_status"])
                    if not (taken or looked): changed[kind] += 1; first = first or f"{kind}, ID {id}"
                    if req.update or taken or looked:
                        c.execute(f"UPDATE job_{kind} SET {','.join(n+'=?' for n in names)} WHERE id=?",(*row,id))
                        # Atlas's score was made from the old words. The mark says to rate it again (JOB-30).
                        if kind=="postings" and any(n in ("title","text") and a!=b for n,a,b in zip(names,row,here)):
                            c.execute("""UPDATE job_ratings SET rule_components=json_set(rule_components,'$.scale',0) WHERE id=? AND CASE WHEN json_valid(rule_components) THEN json_type(rule_components,'$.scale') END IS NOT NULL""",(id,))
        if first and latest and as_of<latest[0]: fail(409,f"This copy is older than what Atlas holds. The first difference is {first}. Nothing was imported")
        if first and not req.update: fail(409,"Atlas holds other values for "+", ".join(f"{n} {k}" for k,n in changed.items() if n)+f". The first is {first}. Nothing was imported")
        for kind,name in (("postings","duplicate_of"),("decisions","id"),("ratings","id"),("locals","id")):
            if lost := c.execute(f"SELECT id FROM job_{kind} WHERE {name} NOT IN (SELECT id FROM job_postings) LIMIT 1").fetchone(): fail(422,f"{kind}, ID {lost[0]}: its posting is missing. Nothing was imported")
        if c.execute("SELECT 1 FROM job_postings WHERE text<>'' AND text NOT IN (SELECT digest FROM job_texts)").fetchone(): fail(409,"A posting's text is missing. Nothing was imported")
        alone = c.execute("SELECT count(*) FROM job_postings WHERE id NOT IN (SELECT id FROM job_staged WHERE kind='postings')").fetchone()[0]
        # What Atlas rated is the older app's from here on. Where the copy rates none, Atlas's rating goes, so that it is not taken for that app's.
        c.execute("""UPDATE job_ratings SET kw_score=NULL,kw_hits=NULL,kw_missing=NULL,rule_components=NULL,rule_verdict=NULL,rule_why=NULL,rule_why_not=NULL,rule_gaps=NULL,rank=NULL
            WHERE id IN (SELECT id FROM job_fetched WHERE added=1) AND id IN (SELECT id FROM job_staged WHERE kind='postings') AND id NOT IN (SELECT id FROM job_staged WHERE kind='ratings')""")
        c.execute("""DELETE FROM job_locals WHERE id IN (SELECT id FROM job_fetched WHERE added=1) AND id IN (SELECT id FROM job_staged WHERE kind='postings') AND id NOT IN (SELECT id FROM job_staged WHERE kind='locals')""")
        c.execute("UPDATE job_fetched SET added=0 WHERE added=1 AND id IN (SELECT id FROM job_staged WHERE kind='postings')")
        left,back,missing = left_the_copy(c,as_of,req.accept_missing) if news else (0,0,json.loads(latest[1]).get("missing",0))
        forget_parts(c)
        c.execute("DELETE FROM job_import WHERE one=2"); c.execute("UPDATE job_import SET one=2,finished=?,as_of=?,counts=?",(core.now(),max(as_of,latest[0]) if latest else as_of,json.dumps(dict(json.loads(counts),missing=missing))))   # an older copy that says the same makes nothing older
        return dict(added=added,changed=sum(changed.values()),already=sum(staged.values())-added-sum(changed.values())-kept,only_here=alone,**dict(kept=kept,both=both) if kept else {},**{k:n for k,n in dict(left=left,back=back,missing=missing if news else 0).items() if n})
    return mutate(authorization,"owner","job-search:import",req,op)
