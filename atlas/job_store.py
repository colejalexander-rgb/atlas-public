"""The tables of the owner's Job Search records, and reading and writing one row or the settings (JOB-04).

These are the owner's own records, not sample data, so only the owner's sign-in reads or writes them. Every other job module may
use this one, and it uses none of them. It has no routes. What several of them must judge alike stands here: which copy of a
posting is shown for the others (lead), which job a decision or answer is about (about), and whether a posting is open (gone).
"""
import json
from datetime import datetime, timezone
import core, job_records
from adapters.jobsearch.posting import company_key
from core import fail
from job_records import KINDS

# A posting's text is kept once, under its digest. It is most of the size, so the last step has little to write.
FIELDS = {kind:tuple("text" if name=="description" else name for name in model.model_fields) for kind,model in KINDS.items()}

# The stages of a decision about a job that was applied to. One that is only "closed" may never have been.
SENT = ("applied","recruiter_screen","interview","offer","rejected","withdrawn","closed")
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
    c.execute("CREATE TABLE IF NOT EXISTS job_fetched(id TEXT PRIMARY KEY, added INTEGER NOT NULL)")      # postings job_fetch.py saw or closed (JOB-07, JOB-08). What 0 to 3 mean stands there, in apply
    c.execute("CREATE INDEX IF NOT EXISTS job_changes_of_job ON job_changes(job_id)")      # asked for every application (SPEED-01)
    c.execute("CREATE INDEX IF NOT EXISTS job_postings_by_job ON job_postings(dedupe_key)")
    c.execute("CREATE INDEX IF NOT EXISTS job_postings_copies ON job_postings(duplicate_of) WHERE duplicate_of IS NOT NULL")      # the copies of one posting (SPEED-01)
    # found: when a fetch last found this job. absent: the date of the first copy that no longer held a posting an earlier one gave.
    # closed: a fetch closed it, and only who saw it later than this says that it is open (JOB-15).
    c.execute("CREATE TABLE IF NOT EXISTS job_signs(id TEXT PRIMARY KEY, found TEXT, absent TEXT, closed TEXT)")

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
def held(c,kind,id): return next(iter(rows(c,kind,"id=?",id)),None)
def put(c,kind,id,row):
    names = FIELDS[kind]
    if row is None: c.execute(f"DELETE FROM job_{kind} WHERE id=?",(id,))
    else: c.execute(f"INSERT INTO job_{kind}({','.join(names)}) VALUES({','.join('?'*len(names))}) ON CONFLICT(id) DO UPDATE SET {','.join(f'{n}=excluded.{n}' for n in names)}",[row[n] for n in names])
def moment(): return datetime.fromtimestamp(core.now(),timezone.utc).isoformat(timespec="seconds")
def words_of(text):
    """A saved JSON list of phrases. One that cannot be read is left out, not shown broken."""
    try: found = json.loads(text or "[]")
    except (ValueError,RecursionError): return []
    return [str(w) for w in found if isinstance(w,(str,int,float))] if isinstance(found,list) else []
def lead(c,id): return (c.execute("SELECT coalesce(duplicate_of,id) FROM job_postings WHERE id=?",(id,)).fetchone() or (id,))[0]
def dropped(c):
    """[(ID, the rule it failed, what it was or None, when)] of the postings that the rules dropped and Atlas does not hold (JOB-27)."""
    return [(id,why,json.loads(about) if about else None,at) for id,why,about,at in c.execute("SELECT id,why,about,at FROM job_dropped WHERE coalesce(why,'')<>'held' AND id NOT IN (SELECT id FROM job_postings) ORDER BY at DESC,id")]
def gone(p):
    """Why a posting is not open, or None while it is. The one place that says so (JOB-15). p has active, link_status and absent.
    "left" is not "closed": the older app's copy no longer brings it, which can also mean that it was screened out there."""
    return "closed" if not p["active"] or p["link_status"] in ("closed","broken") else "left" if p["absent"] else None
def postings_of(c,key,but=()):
    """(the posting shown for the job with this key, the one under which it is listed now or None), or None for a job not held (JOB-17).
    One job can have several postings that repeat no other, as when the older app brings what a fetch had found.
    but: postings that do not count."""
    if key.startswith("|"): return None      # without an employer nothing says that it is the same job
    found = [dict(zip(("id","repeat","active","link_status","absent"),r)) for r in c.execute("""SELECT p.id,p.duplicate_of IS NOT NULL,p.active,p.link_status,s.absent FROM job_postings p LEFT JOIN job_signs s ON s.id=p.id
        WHERE p.dedupe_key=? OR p.duplicate_of IN (SELECT id FROM job_postings WHERE dedupe_key=? AND duplicate_of IS NULL) ORDER BY s.absent IS NOT NULL,2,p.first_seen,p.rowid""",(key,key)) if r[0] not in but]
    first,now = next((p for p in found if not p["repeat"]),None),next((p for p in found if gone(p)!="closed"),None)
    if not first and now: first = now      # what it repeats does not count
    return first and (first["id"],now and now["id"])
def decided(c): return {job for job, in c.execute("SELECT job_id FROM job_changes UNION SELECT id FROM job_decisions UNION SELECT job_id FROM job_passes")}
def give_way(c,id,to,said):
    """A posting that a fetch added goes, as another one stands for its job. One that something was decided about, or that others
    repeat, stays and points there."""
    if id in said or c.execute("SELECT 1 FROM job_postings WHERE duplicate_of=?",(id,)).fetchone(): c.execute("UPDATE job_postings SET duplicate_of=? WHERE id=? OR duplicate_of=?",(to,id,id))
    else:
        for table in ("postings","ratings","locals","fetched","signs"): c.execute(f"DELETE FROM job_{table} WHERE id=?",(id,))
def about(c,kind,row):
    """The job a decision or answer is about, by the first of its copies, or else the employer."""
    job = row["id"] if kind=="decisions" else row["job_id"]
    return lead(c,job) if job else company_key(row["company"])
