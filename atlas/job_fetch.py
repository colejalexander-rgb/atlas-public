"""Fetch new postings from public job boards. JOB-07. Off unless ATLAS_JOB_FETCH=on.

The lists of employers and searches are the owner's own, kept in the database and never in this repository. One run at
a time, in a thread of its own. One source after another: everything of a source is asked for and judged first, and
then stored in one step or not at all. A posting has the ID that the older app gives it, so a copy from that app and
a fetch bring the same posting, with one decision. The rules of JOB-03 keep or drop, and at the end of a run those of
JOB-09 rate what Atlas found: no AI. What they drop can be kept as a local job, on a list of its own (JOB-22).
"""
import asyncio, dataclasses, json, os, sys, threading
from datetime import datetime, timezone
from typing import ClassVar
from fastapi import APIRouter, Header
from pydantic import Field
import core, job_records, job_roles, job_service as service, job_sources as sources, job_store, word_search as words
from adapters.jobsearch import gate, local, posting
from adapters.jobsearch import rating as scoring
from core import Request, Strict, authenticate, digest, fail, mutate, note, store

router = APIRouter(prefix="/v1/job-search")
EVERY,PAUSE,DAY,A_DAY = 12*3600,900,86400,8      # seconds between runs by itself and by hand, and the most in a day
BOARD_GAP = 6*3600                # a remote board is read at most four times a day
UNSEEN = 30*DAY                   # a posting from a remote board that is not seen this long is no longer listed
ABSENT = 30                       # nor is one that a company board, not read whole, did not show on this many days it was read (JOB-15)
AHEAD = 60                        # seconds a noted time may lie ahead. One further on is left from a clock that was wrong
ONCE,AT_ONCE = 20*3600,13        # seconds before a Workday employer is asked again, and how many of them one run asks (JOB-07 v4)
AGAIN = 7*DAY                     # a dropped posting is judged again after this
LOST = 3                          # local jobs that may fail to be read in full before a source's others wait
DETAILS = 40                      # full postings asked for, for one source in one run. The rest come next time
RUN,LOOK = 1800,60                # seconds for a whole run, and between two looks at the clock
READS = 200                       # successful reads of a board kept for the comparison: the first and last of each day (JOB-08)

_lock,_running,_thread = threading.RLock(),False,None
looking = threading.Lock()      # held while one link of the owner's is read. No fetch begins meanwhile (JOB-20)

def allowed(): return os.environ.get("ATLAS_JOB_FETCH")=="on"
def tables(c):
    c.execute("CREATE TABLE IF NOT EXISTS job_searches(one INTEGER PRIMARY KEY CHECK(one=1), revision INTEGER NOT NULL, data TEXT NOT NULL, saved REAL NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS job_dropped(id TEXT PRIMARY KEY, at REAL NOT NULL)")      # so that its full text is not asked for again and again
    core.add_columns(c,"job_dropped",why="TEXT",about="TEXT")      # the rule it failed, and what it was where its title fits (JOB-27)
    c.execute("CREATE TABLE IF NOT EXISTS job_fetch(one INTEGER PRIMARY KEY CHECK(one=1), data TEXT NOT NULL)")

def moment(at=None): return datetime.fromtimestamp(core.now() if at is None else at,timezone.utc).isoformat(timespec="seconds")
def held_searches(c):
    """(revision, searches or None, what is wrong with them)."""
    row = c.execute("SELECT revision,data FROM job_searches").fetchone()
    if not row: return 0,None,"The list of employers and searches is missing"
    try: return row[0],job_records.searches(row[1],saved=True),None
    except ValueError as error: return row[0],None,f"The saved searches no longer fit. {error}"
def state(c):
    row = c.execute("SELECT data FROM job_fetch").fetchone()
    return json.loads(row[0]) if row else {}
def keep(c,data): c.execute("INSERT OR REPLACE INTO job_fetch VALUES(1,?)",(json.dumps(data),))
def times(data): return sorted(t for t in data.get("times",()) if core.now()-DAY<t<=core.now()+AHEAD)
def wait(data):
    """The time from which another run may begin."""
    done = times(data)
    return max(done[-1]+PAUSE if done else 0, done[-A_DAY]+DAY if len(done)>=A_DAY else 0)
def planned(searches):
    """[(name shown, site, its settings)] of what one run reads."""
    out = [(f"{e['name']} ({e['ats']})",e["ats"],e) for e in searches["companies"] if e["enabled"] and sources.readable(e)]
    return out+[(sources.LABELS[n],n,cfg) for n,cfg in searches["remote_boards"].items()]+words.planned(searches)+service.planned(searches)
def gap(site):
    """Seconds between two runs that ask this site."""
    return words.GAP if site in words.SITES else service.GAP if site==service.SITE else BOARD_GAP if site in sources.REMOTE_BOARDS else 0
def board(site,cfg):
    """A name for one company or remote board that stays the same when the lists are saved again."""
    return site if gap(site) else f"{site} {sources.scope(cfg)[1]}"
def unread(searches):
    """How many employers use each site that Atlas does not read."""
    out = {}
    for e in searches["companies"]:
        if e["enabled"] and not sources.readable(e): out[e["ats"]] = out.get(e["ats"],0)+1
    return out

# ─── One source ──────────────────────────────────────────────────────────────
def left_out(job,g,place,judge_roles=None):
    """What is kept of a posting that the rules drop. Nothing but the rule where the title is not one the owner looks for,
    unless the owner's skills fit it (JOB-33)."""
    why,words = gate.rule_of(g.reasons[0],place),lambda text,most:(text or "")[:most].encode("utf8","replace").decode()
    fits = judge_roles.note(job,place) if judge_roles and why=="family" else None
    about = None if why=="family" and not fits else json.dumps(dict(title=words(job.title,300),company=words(job.company,200),location=words(job.location,300),url=job.url if job.url.startswith("https://") and len(job.url)<=sources.URL else None,**(fits or {})))
    return job.id,why,about
def read(site,cfg,web,settings,known,dropped,unsaid=frozenset(),judge_roles=None):
    """unsaid: those of the dropped that no reason is kept of. They are judged again from what the list says, without a request.
    (IDs listed, whether a posting missing from them has closed, [(posting, decision, place, what the local list says or None)] to add, what left_out() gives of each one dropped, how many wait for the next run, how many were left out as unreadable,
    IDs under which jobs that were not read in full are listed already, why the full postings stopped before the end or None)"""
    proves,details = False,{}      # what is asked by words, and a remote board's newest, never show what has closed
    if site in words.SITES: found = words.Found(site,cfg,web,settings["home"]["state"],details)
    elif site==service.SITE: found = service.Found(cfg,web)
    elif site in sources.REMOTE_BOARDS: found = sources.REMOTE_BOARDS[site](cfg,web)
    else: found,proves,details = sources.COMPANY[sources.kind(cfg)](cfg,web)
    listed,near_ones = set(),[]
    def judge(job):
        place,now = posting.where(job,settings),datetime.fromtimestamp(core.now(),timezone.utc)
        g = gate.gate(job,settings,place,now)
        if site==service.SITE and g.passed: g.reasons.append(service.START)
        return g,place,None if g.passed or not lists else local.judge(job,place,settings,now)
    lists = not local.problem(settings)      # without the part judge() gives None
    def ordered():
        """What the site listed. The local jobs whose full text it did not give come after all the others (NEAR-4)."""
        if site in words.SITES:      # there the program that reads them ends with the list
            found.later = near_ones
            for job in found: yield job,found.closing
        else:
            yield from ((job,False) for job in found)
            yield from ((job,True) for job in near_ones)
    lost = 0      # local jobs that could not be read. After a few, or at a limit, the rest wait, and what the source gave stays
    new,out,same,asked,tried,left,bad,done,cut = [],[],[],0,0,0,0,set(),None
    for given,again in ordered():
        job = given
        listed.add(job.id)
        if job.id in done and not again or job.id in known or job.id in dropped and job.id not in unsaid: continue
        done.add(job.id)
        try:
            job = sources.placed(job,cfg.get("place"))
            g,place,near = judge(job)
            if job.id in dropped:
                if not (g.passed or g.read_posting or near): out.append(left_out(job,g,place,judge_roles))
                continue
            if near and job.id in details and not g.read_posting and not again: near_ones.append(given); continue
            if job.id in details and (g.passed or g.read_posting or near):
                if other := repeat(job,settings,near and not g.read_posting): same.append(other); continue
                # A word search has a limit of its own.
                if site not in words.SITES and (asked==DETAILS or tried==2*DETAILS or sources.kind(cfg) in sources.FULL and web.source>sources.MOST_SOURCE-sources.SPARE) or cut or lost>=LOST: left += 1; continue
                tried += 1      # one that cannot be read does not take the place of one that can
                try: job = found.full(job) if site in words.SITES else sources.placed(sources.full(job,details[job.id],web,sources.kind(cfg)),cfg.get("place"))
                except sources.Gone: continue      # closed since the list was read
                except sources.Trouble as error:
                    if isinstance(error,sources.Late): cut = str(error)
                    if again: lost += LOST if isinstance(error,(sources.Refused,sources.Limit)) else 1; left += 1; continue
                    if not isinstance(error,(sources.Refused,sources.Limit)): raise
                    # The list is read, so what was read counts and the rest wait for the next run (FETCH-10, FETCH-16, WORDS-6).
                    if site!="workday" and site not in words.SITES and not isinstance(error,sources.Late): raise
                    cut = str(error); left += 1; continue
                asked += 1; g,place,near = judge(job)
            if g.passed or near: sound(job,rows(job,g,place,posting.job_key(job,settings),None,moment(),False,near)); new.append((job,g,place,near))
            else: out.append(left_out(job,g,place,judge_roles))
        except sources.BAD: bad += job.id not in dropped      # one that was left out before is not news
    if site in words.SITES or site==service.SITE: cut = cut or found.cut
    if site==service.SITE: cfg["seen"],cfg["asked"] = found.seen,found.last
    return listed,proves and not web.bad and not cut,new,out,left,bad+web.bad,same,cut
def sound(job,made):
    """Refuse a posting that must not or cannot be stored: a link that is not https, too long a link or ID, or broken text."""
    if not job.url.startswith("https://") or len(job.url)>sources.URL or len(job.external_id)>sources.EXTERNAL: raise ValueError
    json.dumps(made,ensure_ascii=False).encode()
def held_as(c,key,near):
    """As postings_of(). For a posting of the main list, one that Atlas itself holds only as a local job does not count, open or
    closed (NEAR-3). One that the older app's copy calls local does (NEAR-7)."""
    return job_store.postings_of(c,key,() if near else own_local(c,key))
def own_local(c,key):
    return {} if key.startswith("|") else dict(c.execute("SELECT p.id,p.first_seen FROM job_postings p JOIN job_locals l ON l.id=p.id JOIN job_fetched f ON f.id=p.id AND f.added=1 WHERE p.dedupe_key=?",(key,)))
def repeat(job,settings,near):
    """The ID under which this job is listed already, or None."""
    with store() as c: found = held_as(c,posting.job_key(job,settings),near)      # waits its turn, as a run is in no hurry
    return found and found[1]
def rows(job,g,place,key,of,now,listed_at_source,near=None):
    """(the posting, its rating or what the local list says of it), ready to be stored."""
    row = dict(dict.fromkeys(job_records.Posting.model_fields),id=job.id,source=job.source,external_id=job.external_id,company=job.company,title=job.title,url=job.url,location=job.location,
        description=job.description,posted_at=job.posted_at if isinstance(job.posted_at,str) else None,work_mode_hint=job.work_mode_hint,salary_min=job.salary_min,salary_max=job.salary_max,
        salary_text=job.salary_text and job.salary_text[:sources.SALARY],dedupe_key=key,duplicate_of=of,first_seen=now,last_seen=now,active=1,link_status="live_in_feed" if listed_at_source else None)
    if near: return job_records.checked("postings",row),job_records.checked("locals",dict(near,id=job.id,scored_at=now))
    rating = dict(dict.fromkeys(job_records.Rating.model_fields),id=job.id,passed=1,eligible=1,senior=int(g.senior),reasons=json.dumps(g.reasons),work_mode=place.mode,bucket=place.bucket,
        loc_weight=place.weight,loc_note=place.note,commute_min=place.minutes,home=place.home,home_why=place.home_why,mobility=place.move,mobility_evidence=place.move_why,
        conflict=g.conflict,conflict_why=g.conflict_why,yoe=g.years,family=g.family,sal_min=g.low,sal_max=g.high,sal_source=g.pay_from,salary_lane=g.lane,scored_at=now)
    return job_records.checked("postings",row),job_records.checked("ratings",rating)
def add(c,kind,row):
    names = job_store.FIELDS[kind]
    c.execute(f"INSERT INTO job_{kind}({','.join(names)}) VALUES({','.join('?'*len(names))})",[row[n] for n in names])
def too(c,id): c.execute("UPDATE job_own SET seen=1 WHERE id=?",(id,))      # a job the owner added, which a fetch found too (JOB-16)
def there(c,id):
    """Note when a fetch found this job, on this posting and the one shown for it. What had left the older app's copy is back (JOB-15).
    The one shown stays closed when only a repeat of it was found (JOB-17)."""
    c.execute("INSERT INTO job_signs(id,found) SELECT id,? FROM job_postings WHERE id=? OR id=(SELECT duplicate_of FROM job_postings WHERE id=?) ON CONFLICT(id) DO UPDATE SET found=excluded.found,absent=NULL,closed=CASE WHEN id=? THEN NULL ELSE closed END",(moment(),id,id,id))
def saw(c,id):
    """Note that a fetch has seen this posting listed and marked it as seen."""
    there(c,id)
    c.execute("INSERT INTO job_fetched SELECT id,0 FROM job_postings WHERE id=? ON CONFLICT(id) DO UPDATE SET added=0 WHERE added IN (2,3)",(id,)); too(c,id)
def found(c,id):
    """Note that a fetch found this job and wrote nothing on this posting: it is listed under another ID, or the older
    app found its link closed. It is not a posting that Atlas follows."""
    there(c,id)
    c.execute("INSERT INTO job_fetched SELECT id,3 FROM job_postings WHERE id=? ON CONFLICT(id) DO UPDATE SET added=0 WHERE added=2",(id,)); too(c,id)
def apply(c,site,cfg,settings,listed,proves,long_ago,new,out,same):
    """Store what one source gave. Nothing of the owner's is written: no decision, answer or change. What it did not list
    has closed if the reading proves that, or if it was last seen by either app before long_ago, which can be None."""
    now,added,closed = moment(),0,0
    # In job_fetched, 1: the fetch added it and no copy has held it. 0: a copy holds it and a fetch saw it listed.
    # 2: a fetch closed a copy's posting that it never saw listed. 3: see found().
    wrote = lambda id,added:c.execute("INSERT OR IGNORE INTO job_fetched VALUES(?,?)",(id,added))
    for id in listed:
        # What a link check of the older app found closed stays closed.
        if c.execute("UPDATE job_postings SET active=1,last_seen=? WHERE id=? AND coalesce(link_status,'') NOT IN ('closed','broken')",(now,id)).rowcount: saw(c,id)
        else: found(c,id)
    for id in same: found(c,id)
    for job,g,place,near in new:
        if c.execute("SELECT 1 FROM job_postings WHERE id=?",(job.id,)).fetchone(): continue
        key = posting.job_key(job,settings); first = held_as(c,key,near)
        # A posting can name many places (CAREERS-5). The same job may be held under any one of them.
        if job.source=="careers" and not (first and first[1]):
            for place_name in job.location.split("; ")[1:]:
                other = held_as(c,posting.job_key(dataclasses.replace(job,location=place_name,cut=job.cut),settings),near)
                if other and other[1]: first = other; break
        if first and first[1]:      # the same job is listed already
            found(c,first[1])
            if near: out.append((job.id,"held",None))      # so that its full text is not asked for in every run
            continue
        row,rating = rows(job,g,place,key,first and first[0],now,not gap(site),near)
        text = row.pop("description"); row["text"] = digest(text) if text else text
        if text: c.execute("INSERT OR IGNORE INTO job_texts VALUES(?,?)",(row["text"],text))
        add(c,"postings",row); c.execute("DELETE FROM job_ratings WHERE id=?",(job.id,)); c.execute("DELETE FROM job_locals WHERE id=?",(job.id,)); add(c,"locals" if near else "ratings",rating); wrote(job.id,1); there(c,job.id)
        if not near:
            decided = job_store.decided(c)
            for id,seen in own_local(c,key).items(): job_store.give_way(c,id,row["duplicate_of"] or job.id,decided); added -= seen==now
        added += 1      # one whose earlier posting closed is listed again (JOB-17)
    gone = []
    if listed and (proves or long_ago):      # a board that answers with nothing may be broken, so it closes nothing
        column,start = ("id","") if gap(site) else sources.scope(cfg)
        # Without proof only what a fetch once found there: the rest is the older app's to follow.
        late,args = ("",()) if proves else (" AND max(last_seen,coalesce((SELECT found FROM job_signs s WHERE s.id=job_postings.id),''))<? AND id IN (SELECT id FROM job_fetched WHERE added<3)",(long_ago,))
        gone = [id for id, in c.execute(f"SELECT id FROM job_postings WHERE active=1 AND source=? AND substr({column},1,?)=?{late}",(site,len(start),start,*args)) if id not in listed]
    for id in gone:
        c.execute("UPDATE job_postings SET active=0 WHERE id=?",(id,)); wrote(id,2); closed += 1
        c.execute("INSERT INTO job_signs(id,closed) VALUES(?,?) ON CONFLICT(id) DO UPDATE SET closed=excluded.closed",(id,now if proves else long_ago))
        c.execute("UPDATE job_fetched SET added=0 WHERE id=? AND added=3",(id,))      # found before, and now written on
    # One that gets its reason later is still judged again when it would have been.
    c.executemany("INSERT INTO job_dropped(id,at,why,about) VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET why=excluded.why,about=excluded.about",[(id,core.now(),why,about) for id,why,about in out])
    return added,closed

# ─── Rating what Atlas found (JOB-09) ────────────────────────────────────────
BATCH = 200      # postings read at a time, as the computer gives Atlas little memory
def listed_texts():
    """The text of every posting listed, a batch at a time, to count how rare each word is."""
    after = 0
    while True:
        with store() as c:      # waits its turn, as a run is in no hurry
            found = c.execute("SELECT p.rowid,t.text FROM job_postings p LEFT JOIN job_texts t ON t.digest=p.text WHERE p.active AND p.duplicate_of IS NULL AND p.rowid>? ORDER BY p.rowid LIMIT ?",(after,BATCH)).fetchall()
        if not found: return
        after = found[-1][0]
        yield from (text or "" for _,text in found)
def held_job(c,id):
    """(the posting with its text, the row of its rating) as they are held, or None. A copy can have removed it."""
    held,row = job_store.held(c,"postings",id),job_store.held(c,"ratings",id)
    if not held or not row: return None
    text = c.execute("SELECT text FROM job_texts WHERE digest=?",(held["text"],)).fetchone()
    return dict(held,description=text[0] if text else ""),row
def today(held,row,settings):
    """The row with job family, seniority, pay and place as today's settings judge them. What was kept stays kept."""
    job = posting.Job(held["source"],held["external_id"],held["company"],held["title"],held["url"],held["location"] or "",held["description"],work_mode_hint=held["work_mode_hint"])
    return dict(row,family=gate.job_family(job.title,job.description,settings,None),senior=int(bool(gate.title_exclusion(job.title,settings)[1])),
        salary_lane=gate.salary_lane(row["sal_min"],row["sal_max"],settings["pay"]),loc_weight=posting.where(job,settings).weight)
def rate_found(only=None):
    """Rate what Atlas's fetch added and no copy holds: what has no rating yet, or all of it after the settings or an
    answer "Needs experience I don't have" changed. With it, what a copy holds with a score and its text is rated by the same rules (JOB-30).
    only: one posting, just added by the owner (JOB-16). A rating that fails leaves the posting as it was."""
    with store() as c:
        revision,settings,_ = job_store.saved(c)
        if not settings or scoring.problem(settings): return False
        lessons = scoring.lessons(job_store.rows(c,"passes","active=1 ORDER BY id"))
        basis = digest(json.dumps([scoring.SCALE,revision,lessons]))
        every = only is None and state(c).get("rated")!=basis
        found = c.execute("""SELECT r.id,coalesce(f.added,0)=1 FROM job_ratings r JOIN job_postings p ON p.id=r.id LEFT JOIN job_fetched f ON f.id=r.id
            WHERE (f.added=1 AND (:every OR r.rank IS NULL OR coalesce(r.rule_components,'') NOT LIKE '%"scale"%')
              OR :only IS NULL AND coalesce(f.added,0)<>1 AND r.passed=1 AND r.rank IS NOT NULL AND (p.text<>'' AND (:every OR coalesce(r.rule_components,'') NOT LIKE '%"scale"%') OR r.rule_components LIKE '%"scale":0%')
              OR f.added=1 AND r.rule_components LIKE '%"scale":0%')
            AND (:only IS NULL OR r.id=:only)""",dict(every=every,only=only)).fetchall()
    ids,own = [id for id,_ in found],{id for id,added in found if added}
    stock = None
    if ids and any(settings["rating"].get("resumes",{}).values()): stock = scoring.kept_stock(settings) or scoring.stock(listed_texts())
    failed = 0
    for start in range(0,len(ids),BATCH):
        with store() as c: jobs = [job for id in ids[start:start+BATCH] if (job := held_job(c,id))]
        made = []
        for held,row in jobs:
            try:
                if values := scoring.stored(held,today(held,row,settings) if held["id"] in own else row,settings,core.now(),stock,lessons): made.append((held["id"],values,row["scored_at"]))
            except Exception as error: failed += 1; print("Job rating failed:",type(error).__name__,file=sys.stderr)
        with store() as c:
            # A copy may have taken a posting over, or changed its rating, since it was read. Its rating stays.
            for id,values,was in made:
                still,more = ("id IN (SELECT id FROM job_fetched WHERE added=1)",()) if id in own else ("scored_at IS ?",(was,))
                c.execute(f"UPDATE job_ratings SET {','.join(n+'=?' for n in values)},scored_at=? WHERE id=? AND {still}",(*values.values(),moment(),id,*more))
    if not failed and only is None:
        with store() as c: keep(c,{**state(c),"rated":basis})
    return True      # it ran, whatever single postings did
def catch_up():
    """Rate the stored scores once after an update that changes what a score means, and after each copy, without waiting for a fetch (JOB-30)."""
    with store(False) as c:
        if job_store.saved(c)[2]: return
        copy = c.execute("SELECT finished FROM job_import WHERE one=2").fetchone()
        mark = [scoring.SCALE,copy and copy[0]]
        if state(c).get("scale")==mark: return
    # Kept only when the rating ran. A posting that fails every time waits for the next fetch or copy, not for the next minute.
    if rate_found():
        with store() as c: keep(c,{**state(c),"scale":mark})
def as_job(c,held):
    """A posting that is held, as the rules read it. Without its age: it was young enough when it was found."""
    text = c.execute("SELECT text FROM job_texts WHERE digest=?",(held["text"],)).fetchone()
    return posting.Job(*(held[k] or "" for k in ("source","external_id","company","title","url","location")),description=text[0] if text else "",work_mode_hint=held["work_mode_hint"],**{k:held[k] for k in ("salary_min","salary_max","salary_text")})
def drive_again():
    """Give what Atlas's fetch added and no copy holds the drive of today's settings, once after those changed (JOB-26). No rule is asked, so a job
    that is too far now says so too, and nothing is dropped for good."""
    with store() as c:
        revision,settings,_ = job_store.saved(c)
        if not settings or state(c).get("driven")==revision: return
        ids = [id for id, in c.execute("SELECT id FROM job_fetched WHERE added=1")]
    for start in range(0,len(ids),BATCH):
        with store() as c:
            for id in ids[start:start+BATCH]:
                if not c.execute("SELECT 1 FROM job_fetched WHERE id=? AND added=1",(id,)).fetchone() or not (held := job_store.held(c,"postings",id)): continue      # a copy took it over
                try: place = posting.where(as_job(c,held),settings)
                except Exception as error: print("Job drive failed:",type(error).__name__,file=sys.stderr); continue      # the others still get theirs
                c.execute("UPDATE job_ratings SET bucket=?,loc_note=?,commute_min=? WHERE id=?",(place.bucket,place.note,place.minutes,id)); c.execute("UPDATE job_locals SET commute_min=? WHERE id=?",(place.minutes,id))
    with store() as c: keep(c,{**state(c),"driven":revision})
def rate_near():
    """Judge the local jobs that Atlas's fetch added and no copy holds again, once after the settings changed (JOB-22). One that would now be dropped
    keeps its last rating, and one that the main rules now keep goes to the main list."""
    with store() as c:
        revision,settings,_ = job_store.saved(c)
        if not settings or "local" not in settings or local.problem(settings) or state(c).get("rated_near")==revision: return
        ids = [id for id, in c.execute("SELECT l.id FROM job_locals l JOIN job_fetched f ON f.id=l.id WHERE f.added=1")]
    for start in range(0,len(ids),BATCH):
        with store() as c:
            for id in ids[start:start+BATCH]:
                if not c.execute("SELECT 1 FROM job_fetched WHERE id=? AND added=1",(id,)).fetchone() or not (held := job_store.held(c,"postings",id)): continue      # a copy took it over
                job = as_job(c,held); place,now = posting.where(job,settings),datetime.fromtimestamp(core.now(),timezone.utc); g = gate.gate(job,settings,place,now)
                if g.passed: job_store.put(c,"locals",id,None); job_store.put(c,"ratings",id,rows(job,g,place,None,None,moment(),False)[1])      # rate_found rates it next
                elif near := local.judge(job,place,settings,now): job_store.put(c,"locals",id,job_records.checked("locals",dict(near,id=id,scored_at=moment())))
    with store() as c: keep(c,{**state(c),"rated_near":revision})

# ─── One run ─────────────────────────────────────────────────────────────────
def turn(name,cfg): return json.dumps([board("workday",cfg),name,cfg.get("search") or []])      # two entries can read one board with other words
NEVER = dict(at=0,last=None)
def in_turn(sources_planned,asked):
    """The sources of one run. The Workday employers stand in the order of their turns, the one asked longest ago first
    (FETCH-11). The other sources keep their places."""
    workday = iter(sorted((s for s in sources_planned if s[1]=="workday"),key=lambda s:asked.get(turn(s[0],s[2]),NEVER)["at"]))
    return [next(workday) if s[1]=="workday" else s for s in sources_planned]
def reading(once): return once["last"] and dict(once["last"],at=moment(once["at"]))      # what an employer gave when it was last asked (FETCH-14)
def left_alone(data):
    """The sites that are not to be asked yet. A time further off than any rest comes from a clock that was wrong."""
    return {k for k,t in data.get("later",{}).items() if core.now()<t<=core.now()+(sources.CHECKED if k.startswith("check") else DAY)+AHEAD}
def not_now(at,tried):
    """Why a Workday employer that was asked at this time is not asked in this run, or None."""
    if 0<=core.now()-at<ONCE: return "asked in the last day"
    return "left for a later fetch" if tried>=AT_ONCE else None
def days_read(old,asked):
    """The time of the first reading of each of the last days on which a board was read but not whole, with this one."""
    old = [t for t in old if t<=moment(core.now()+AHEAD)]
    return [*old,*([asked] if asked[:10] not in {t[:10] for t in old} else [])][-ABSENT:]
NOTES = ("boards","days","later","near_since","read","workday","words","service")
def remember(c,data):
    """Store the run's notes. rate_found and start write to the same row, so only these."""
    held = state(c)
    for k in left_alone(held):      # a link that was read during the run may have been told to wait
        if held["later"][k]>data.get("later",{}).get(k,0): data.setdefault("later",{})[k] = held["later"][k]
    keep(c,{**held,**{k:data[k] for k in NOTES if k in data}})
def run():
    web = sources.Web(RUN)
    try: ask_all(web)
    finally: web.close()
def ask_all(web):
    with store() as c:
        rules,searches = job_store.saved(c),held_searches(c)
        learned = scoring.lessons(job_store.rows(c,"passes","active=1 ORDER BY id"))
        data = state(c)
        # Other rules or lists judge everything afresh.
        if data.get("basis")!=[rules[0],searches[0]]:
            c.execute("DELETE FROM job_dropped"); data["basis"] = [rules[0],searches[0]]
            for site in data.get("words",{}).values(): site["whole"] = {}      # and asks as far back as at first
            keep(c,data)
        c.execute("DELETE FROM job_dropped WHERE at<?",(core.now()-AGAIN,))
    settings,searches = rules[1],searches[1]
    makes_near = "local" in settings and not local.problem(settings) and bool(settings["local"]["kinds"].keys()-{*settings["local"]["off"]}); data["near_since"] = (data.get("near_since") or moment()) if makes_near else None      # for the comparison
    web.slow = left_alone(data); results,added = [],0
    judge_roles = job_roles.Judge(settings,learned) if settings else None
    turns,tried = data.get("workday",{}),0      # when each Workday employer was last asked, and how many this run has asked
    held_now = {turn(name,cfg) for name,site,cfg in planned(searches) if site=="workday"}      # a paused one keeps its turn for a day
    data["workday"] = turns = {k:t for k,t in turns.items() if t["at"]<=core.now()+AHEAD and (k in held_now or core.now()-t["at"]<ONCE)}
    slow = {r["name"] for r in (data.get("last") or {}).get("sources",()) if r.get("why")==sources.LATE}      # these come last this time (FETCH-11)
    for name,site,cfg in sorted(in_turn(planned(searches),turns),key=lambda s:s[0] in slow):
        boards = data.get("boards",{})
        if 0<=core.now()-boards.get(site,0)<gap(site):
            results.append(dict(name=name,ok=True,why="asked a short time ago",added=0)); continue
        once = turns.get(turn(name,cfg),NEVER) if site=="workday" else None
        if once and "check" not in web.slow and (why_not := not_now(once["at"],tried)):      # behind a check they all say that, not when they would be asked
            results.append(dict(name=name,ok=True,why=why_not,added=0,asked=False,before=reading(once))); continue
        result,stopped = dict(name=name,ok=False,why=None,added=0),False
        if site in words.SITES:      # when each search was last tried, and last answered with nothing left unread
            before_words = data.get("words",{}).get(site,{})
            cfg = {**cfg,**{k:dict(before_words.get(k,{})) for k in ("tried","whole")}}
        if site==service.SITE: cfg = {**cfg,"asked":data.get("service",{}).get("asked",{})}
        web.next_source()      # here, so that nothing of the last source is taken for this one's
        try:
            asked = moment()
            with store() as c:
                known = {id for id, in c.execute("SELECT id FROM job_postings")}
                dropped = dict(c.execute("SELECT id,why FROM job_dropped"))
            listed,proves,new,out,left,bad,same,cut = read(site,cfg,web,settings,known,dropped,{id for id,why in dropped.items() if not why},judge_roles)
            sure,key = gap(site)>0 or sources.alone(cfg,searches["companies"]),board(site,cfg)
            proves,days,long_ago = proves and sure,None,None
            if gap(site): long_ago = moment(core.now()-UNSEEN)
            elif listed and sure and not proves:
                days = days_read(data.get("days",{}).get(key,()),asked)
                if len(days)==ABSENT: long_ago = days[0]
            with store() as c:
                n,closed = apply(c,site,cfg,settings,listed,proves,long_ago,new,out,same)
                if site==service.SITE:      # for the page, also at a run that does not ask it, and whom to ask first next time
                    held = data.get("service",{}).get("seen",{})
                    data["service"] = dict(at=core.now(),seen={n:k for n,k in {**held,**cfg["seen"]}.items() if n in cfg["employers"]},asked=cfg["asked"])
                result.update(ok=True,why=cut,added=n,found=len(listed),closed=closed,waiting=left,skipped=bad); added += n
            if days: data.setdefault("days",{})[key] = days
            elif listed: data.get("days",{}).pop(key,None)      # nothing is open to doubt
            if not cut and sure:      # when it was read (JOB-08). One read only in part shows nothing about what was not brought
                reads = data.setdefault("read",{}); old = reads.get(key,[])
                today = [t for t in old if t[:10]==asked[:10]]
                reads[key] = [*(t for t in old if t not in today),*today[:1],asked][-READS:]
        except sources.Trouble as error:
            result["why"],stopped = str(error),isinstance(error,sources.Stopped)
        except (ValueError,TypeError,LookupError,AttributeError,RecursionError) as error:
            result["why"] = "answer not readable"; print("Job fetch failed:",type(error).__name__,file=sys.stderr)
        except Exception as error:
            result["why"] = "Atlas could not store what it gave"; print("Job fetch failed:",type(error).__name__,file=sys.stderr)
        if web.gave_up: result.update(requests=web.source,wait=web.named)
        if site=="workday":
            if web.source: turns[turn(name,cfg)] = dict(at=core.now(),last={k:result.get(k) for k in ("ok","why","found","waiting","skipped")}); tried += 1      # also when it gave nothing, so that none holds up the others
            elif stopped: result.update(ok=True,asked=False,before=reading(once))      # not asked is not failed (FETCH-14)
        # A failed request counts too: it was asked. So does how long a site wants to be left alone.
        if site in words.SITES:
            now_in = {words.key(s) for s in cfg["searches"]}; kept = dict(tried=cfg["tried"],whole=cfg["whole"] if result["ok"] else before_words.get("whole",{}))
            data.setdefault("words",{})[site] = {k:{n:t for n,t in v.items() if n in now_in} for k,v in kept.items()}
        if gap(site) and web.source: data.setdefault("boards",{})[site] = core.now()
        for limit,seconds in web.asked.items(): data.setdefault("later",{})[limit] = core.now()+seconds
        web.asked.clear()
        results.append(result)
        try:
            with store() as c: remember(c,data)
        except Exception as error: print("Job fetch notes not stored:",type(error).__name__,file=sys.stderr)      # the next source stores them too, or the end
    for rate in (drive_again,rate_near,rate_found):
        try: rate()
        except Exception as error: print("Job rating failed:",type(error).__name__,file=sys.stderr)      # what was fetched stays
    with store() as c:
        remember(c,data); data = state(c); data.pop("turns",None)      # what JOB-07 v3 kept in place of "workday"
        # since: the second after the first run finished, so that nothing of that run counts in the comparison (JOB-08).
        keep(c,{**data,"since":data.get("since") or moment(core.now()+1),"last":dict(at=moment(),added=added,sources=results)})
        note(c,"owner","job-search:fetch",dict(sources=len(results),failed=sum(not r["ok"] for r in results),added=added))
def work():
    global _running
    try: run()
    except Exception as error: print("Job fetch failed:",type(error).__name__,file=sys.stderr)
    finally:
        with _lock: _running = False
def problem(c): return job_store.saved(c)[2] or held_searches(c)[2]
def start():
    """Begin a run in a thread of its own, or say why not. Gives the status as it is just before the run."""
    global _running,_thread
    with _lock:
        if not allowed(): fail(409,"Fetching is switched off")
        if _running: fail(409,"A fetch is already running")
        if looking.locked(): fail(409,"Atlas is reading a link. Try again in a minute")
        with store() as c:
            if wrong := problem(c): fail(409,wrong)
            data = state(c)
            if wait(data)>core.now(): fail(429,f"Atlas fetched a short time ago, or {A_DAY} times today. Try again later")
            keep(c,{**data,"times":[*times(data),core.now()]})
            answer = status(c)      # now, as the run may hold the database longer than a page read waits
        _running = True
        _thread = threading.Thread(target=work,daemon=True)
        _thread.start()
    return answer
def tick():
    """Fetch if the last run was long enough ago. Off, or without the owner's lists and rules, nothing is asked outside."""
    if _running or looking.locked(): return
    try: catch_up()      # never stops the fetch
    except Exception as error: print("Job rating failed:",type(error).__name__,file=sys.stderr)
    if not allowed(): return
    with store(False) as c:
        if problem(c): return
        done = times(state(c))
    if core.now()>=max(done[-1]+EVERY if done else 0,wait(dict(times=done))): start()
async def forever():
    while True:
        await asyncio.sleep(LOOK)
        try: await asyncio.to_thread(tick)
        except Exception as error: print("Job fetch timer failed:",type(error).__name__,file=sys.stderr)

# ─── Compared with the older app (JOB-08) ────────────────────────────────────
MISSED = 50      # listed by name. The reasons are counted for all
HELD = """SELECT p.id,p.title,p.company,p.source,p.external_id,p.url,p.first_seen,p.last_seen,p.active,coalesce(nullif(o.dedupe_key,''),o.id,p.id) job,
 f.added,coalesce(r.passed,0) kept,coalesce(l.passed,0) near FROM job_postings p LEFT JOIN job_postings o ON o.id=coalesce(p.duplicate_of,p.id)
 LEFT JOIN job_fetched f ON f.id=p.id LEFT JOIN job_ratings r ON r.id=p.id LEFT JOIN job_locals l ON l.id=p.id
 WHERE p.id NOT IN (SELECT id FROM job_own WHERE seen=0)"""      # what the owner added counts once a fetch found it too
def why(p,searches,read,makes_near=False):
    """Why only the older app found this posting. "unread": Atlas has not read its board while that app listed it, as
    when a site refused Atlas, or cannot tell, without the lists. That is no miss."""
    if p["near"] and not p["kept"] and not makes_near: return "local"      # only its list of local jobs, which Atlas makes when its settings have a part for it (JOB-22)
    site,keys = p["source"],[]
    if site not in sources.COMPANY and not gap(site) and not any(ats==site for _,ats,_ in planned(searches or dict(companies=[],remote_boards={}))): return "site"
    if not searches: return "unread"
    if gap(site):
        if site not in [s for _,s,_ in planned(searches)]: return "site"
        keys = [site]
    else:
        for _,ats,cfg in planned(searches):
            if ats==site:
                column,start = sources.scope(cfg)
                if (p[column] or "").startswith(start): keys.append(board(site,cfg))
        if not keys: return "employer"
    return "board" if any(p["first_seen"]<=t<=p["last_seen"] for k in keys for t in read.get(k,())) else "unread"
TELLS = ("board","unread","employer","site","local")      # for a job under two IDs, the reason that says most comes first
def compare(c):
    """What each app found of the jobs first seen since Atlas's first fetch and up to the older app's last copy.
    Times are all written one way (job_records), so they are compared as text."""
    data,copy = state(c),c.execute("SELECT as_of FROM job_import WHERE one=2").fetchone()
    since,read = data.get("since"),data.get("read",{})
    until,searches = copy and copy[0],held_searches(c)[1]
    settings = job_store.saved(c)[1]; near_since = data.get("near_since") if settings and "local" in settings and not local.problem(settings) else None
    jobs,counted,missed,reasons = {},dict(both=0,only_atlas=0,only_older=0,not_read=0),[],dict(site=0,employer=0,local=0,board=0)
    if since and until:
        cursor = c.execute(HELD); names = [n for n,*_ in cursor.description]
        for row in cursor:
            p = dict(zip(names,row))
            # One last seen before Atlas began to look is an earlier opening of the same job.
            if p["last_seen"]>=since: jobs.setdefault(p["job"],[]).append(p)
    for copies in jobs.values():
        first = min(p["first_seen"] for p in copies)
        if not since<=first<=until: continue
        atlas,older = any(p["added"] in (0,1,3) for p in copies),[p for p in copies if p["added"]!=1]
        if atlas: counted["both" if older else "only_atlas"] += 1; continue
        reason,p = min(((why(p,searches,read,bool(near_since and p["last_seen"]>=near_since)),p) for p in older),key=lambda m:(TELLS.index(m[0]),m[1]["first_seen"],m[1]["id"]))
        if reason=="unread": counted["not_read"] += 1; continue
        counted["only_older"] += 1; reasons[reason] += 1
        missed.append((first,p["id"],dict(id=p["id"],title=p["title"],company=p["company"],source=p["source"],why=reason)))
    missed.sort(reverse=True,key=lambda m:m[:2])
    days = (datetime.fromisoformat(until)-datetime.fromisoformat(since)).total_seconds()/DAY if since and until else 0
    return dict(since=since,days=max(0,int(days*10)/10),copy_as_of=until,**counted,missed=[m[2] for m in missed[:MISSED]],why=reasons,problem=problem(c))

# ─── Routes, for the owner only ──────────────────────────────────────────────
def status(c):
    data,(_,searches,wrong),(_,settings,broken) = state(c),held_searches(c),job_store.saved(c)
    at = wait(data)
    return dict(on=allowed(),problem=broken or wrong,unrated=settings and scoring.problem(settings),no_local=settings and local.problem(settings),running=_running,fetch_from=moment(at) if at>core.now() else None,last=data.get("last"),
        lists=searches and dict(employers=sum(not gap(n) for _,n,_ in planned(searches)),boards=sum(gap(n)>0 for _,n,_ in planned(searches)),unread=unread(searches)))
@router.get("/fetch")
def view(authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner")
        return status(c)
class Press(Strict):
    request_id:str|None=Field(default=None,max_length=96)
@router.post("/fetch")
def press(req:Press,authorization:str|None=Header(None)):
    with store(False) as c: authenticate(c,authorization,"owner")
    return {**start(),"running":True}
@router.get("/compare")
def versus(authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner")
        return compare(c)
class NewSearches(Request):
    revision:int=Field(ge=0,strict=True)
    searches:str=Field(max_length=200_000)   # as JSON text
    digested:ClassVar=("searches",)
@router.get("/searches")
def show(authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner")
        return dict(zip(("revision","searches","problem"),held_searches(c)))
@router.post("/searches")
def change(req:NewSearches,authorization:str|None=Header(None)):
    def op(c,actor):
        try: given = job_records.searches(req.searches)
        except ValueError as error: fail(422,f"The searches were not saved. {error}")
        if held_searches(c)[0]!=req.revision: fail(409,"The searches changed. Refresh first")
        c.execute("INSERT OR REPLACE INTO job_searches VALUES(1,?,?,?)",(req.revision+1,json.dumps(given),core.now()))
        return dict(revision=req.revision+1)
    return mutate(authorization,"owner","job-search:searches",req,op)
