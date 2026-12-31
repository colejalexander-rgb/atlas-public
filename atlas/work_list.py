"""Which jobs the page and the coordinator get. SPEED-01.

Every open job, always, and of the closed ones only the newest: with years of closed jobs, sending them all made the
page and every save wait. The older ones are read a page at a time, and nothing is ever deleted.
"""
from fastapi import APIRouter, Header, Query
import core, results
from core import acting, authenticate, stringify, store

router = APIRouter(prefix="/v1/tasks")
NEWEST = 50      # closed jobs sent with the overview, and in one page of older ones
RUNS = 5         # and checks of each agent, so that one that works seldom still shows what it did last
LOOK = 5000      # how far back in the log a cancelled job is looked for, so that the search does not grow either
CLOSED = "('accepted','cancelled')"
COLUMNS = ("task","number","provider","model","outcome","evidence","fresh_tokens","cached_tokens","output_tokens","duration_ms","simulated","effort","agent","version","recorded_at","commit_id","command","recorder")
OF = "task IN (SELECT value FROM json_each(?))"

def attempts(c,ids):
    """Every attempt of these jobs."""
    given = (stringify(ids),)
    found = [dict(zip(("commit" if k=="commit_id" else k for k in COLUMNS),r)) for r in c.execute(f"SELECT {','.join(COLUMNS)} FROM attempts WHERE {OF} ORDER BY task,number",given)]
    words = {(t,n):text for t,n,text in c.execute(f"SELECT task,number,text FROM task_returns WHERE {OF}",given)}
    shown = {(t,n):cut for t,n,cut in c.execute(f"SELECT task,number,instr(diff,?)>0 FROM results WHERE {OF}",(results.CUT,*given))}
    for a in found: a["has_result"],a["cut"] = (a["task"],a["number"]) in shown,bool(shown.get((a["task"],a["number"]))); a["sent_back"] = words.get((a["task"],a["number"]))      # the owner's words, or None
    return found
def reviews(c,ids):
    keys = ("task","number","reviewer","verdict","commit","evidence","at","agent","real")
    return [dict(zip(keys,r)) for r in c.execute(f"""SELECT task,number,reviewer,verdict,commit_id,evidence,at,agent,
        coalesce((SELECT real FROM task_checks k WHERE k.task=r.task AND k.number=r.number AND k.agent=r.agent AND k.reviewer=r.reviewer AND k.opinion IS NULL ORDER BY seq DESC LIMIT 1),0) FROM task_reviews r WHERE {OF} ORDER BY task,number""",(stringify(ids),))]
def jobs(c,ids): return dict(tasks=[core.task(c,id) for id in ids],attempts=attempts(c,ids),reviews=reviews(c,ids))

def current(c):
    """The jobs that belong in the overview, in the order they were made."""
    return [id for id, in c.execute(f"""SELECT id FROM tasks WHERE status NOT IN {CLOSED}
        OR rowid IN (SELECT rowid FROM tasks WHERE status IN {CLOSED} ORDER BY rowid DESC LIMIT :n)
        OR rowid IN (SELECT rowid FROM tasks WHERE status='accepted' ORDER BY accepted_at DESC,rowid DESC LIMIT :n)
        OR id IN (SELECT n.needs FROM task_needs n JOIN tasks t ON t.id=n.task WHERE t.status NOT IN {CLOSED})      -- what an open job waits for may have been cancelled
        OR id IN (SELECT task FROM (SELECT task,row_number() OVER (PARTITION BY agent ORDER BY recorded_at DESC) place FROM attempts WHERE agent IS NOT NULL) WHERE place<=:runs)
        OR id IN (SELECT task FROM (SELECT task,row_number() OVER (PARTITION BY agent ORDER BY epoch DESC) place FROM task_reviews WHERE agent IS NOT NULL) WHERE place<=:runs)
        OR id IN (SELECT substr(action,8) FROM audit WHERE seq>(SELECT max(seq) FROM audit)-:look AND action LIKE 'cancel:%' ORDER BY seq DESC LIMIT :n)      -- open for long, cancelled just now
        ORDER BY rowid""",dict(n=NEWEST,runs=RUNS,look=LOOK)).fetchall()]
def counts(c,sent):
    """What the page says about all jobs, whether they were sent or not."""
    total,accepted = c.execute("SELECT count(*),coalesce(sum(status='accepted'),0) FROM tasks").fetchone()
    return dict(accepted=accepted,task_count=total,attempt_count=c.execute("SELECT count(*) FROM attempts").fetchone()[0],older_tasks=total-len(sent))

@router.get("")
def older(before:int|None=Query(None,ge=1,le=2**62),authorization:str|None=Header(None)):
    """Every closed job, the newest first. before is the place the last page ended at.

    Those in the overview come too. Which ones it holds changes from one minute to the next, so leaving them out here
    would lose a job between two answers. The page passes over what it shows already."""
    with store(False) as c, acting(authenticate(c,authorization,"read")):
        rows = c.execute(f"SELECT rowid,id FROM tasks WHERE status IN {CLOSED} AND (:b IS NULL OR rowid<:b) ORDER BY rowid DESC LIMIT :n",
            dict(b=before,n=NEWEST+1)).fetchall()
        page = rows[:NEWEST]
        return dict(jobs(c,[id for _,id in page]),before=page[-1][0] if len(rows)>NEWEST else None)
