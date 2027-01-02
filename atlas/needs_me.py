"""What waits on the owner, and the phone notice when something starts to. TICK-01 v2.

The list is made from Atlas's own records and from the project's open changes as repo_tickets.py last read them. The owner's
to-do list is kept in a private project, which Atlas has no key for, so it reads as unknown and never as empty.

The notice is off until the owner turns it on. The switch and what already waited are kept beside the phones, in push.json,
which no backup holds, so a restored copy or a second Atlas tells nothing.
"""
import contextlib, json, sys, threading
from fastapi import APIRouter, Header
import core, sections
from core import Request, authenticate, fail, mutate, store

router = APIRouter(prefix="/v1/needs-me")
BACKGROUND = 30*60      # seconds between readings of GitHub that no open page asked for
_looking = threading.Lock()      # one look at a time, or an older one could forget what a newer one told
_unread = set()
# The notice names the kind only: a lock screen and a sign-in that may only read see it.
KINDS = dict(approval="an approval",task="a task",feature="a feature",proposal="a proposal",update="an update",pr="a pull request")
TODO = dict(state="unknown",why="Your to-do list is in your private notes. Atlas has no key for them, which needs your yes.")

def item(key,title,line,url=None): return dict(key=key,title=title,line=line,url=url)

def approvals(c,practice):
    import controls
    return [item("approval:"+a["id"],f"Allow {a['action']} {a['target']}","Asked by "+a["actor"]) for a in controls.listing(c,"owner")
            if a["status"]=="waiting" and (practice or a["action"] not in ("restart","dns-pause"))]
def tasks(c,practice):
    """The cases in which the page says that a task needs the owner (jobState in 120-agent-ways.js), also while it is held back."""
    out = []
    for id, in c.execute("SELECT id FROM tasks WHERE status NOT IN ('accepted','cancelled') ORDER BY rowid").fetchall():
        t = core.task(c,id)
        # Without the practice parts, only what an agent works on counts, as on Today.
        if not practice and not (t.get("agent") or c.execute("SELECT 1 FROM attempts WHERE task=? AND agent IS NOT NULL",(id,)).fetchone()): continue
        gone = any((c.execute("SELECT status FROM tasks WHERE id=?",(x,)).fetchone() or [""])[0]=="cancelled" for x in t.get("blocked_by") or [])
        # What lasts counts also while a mode holds the job back for a while, or it would be told anew each time.
        why = (t["held"] if t.get("held")
            else None if t["status"]=="running"
            else ("Its last try passed. Accept it, send it back or cancel it" if not (t.get("needs_review") and t.get("review")!="approved") else None) if t["status"]=="review"
            else "A job it waits for was cancelled" if gone
            else "Out of tries" if t.get("max_attempts") is not None and t["attempts"]>=t["max_attempts"]
            else "It cannot start where it should" if t.get("missing") else None)
        if why: out.append(item("task:"+id,t["title"],why))
    return out
def features(c,practice):
    import features as f
    out = []
    for id, in c.execute("SELECT id FROM features ORDER BY id").fetchall():
        history = f.events(c,id); r = f.record(history)
        agreed = next(e for e in reversed(history) if e["kind"]=="agreed")
        if (practice or not agreed.get("simulated",True)) and f.stage(r,history,f.judge(r))=="waiting for the owner" and not f.outdated(c,r,history):
            out.append(item("feature:"+id,agreed["title"],"Waits for your decision"))
    return out
def proposals(c):
    return [item(f"proposal:{seq}",json.loads(body).get("title","A proposal"),"An agent proposes it. Approve or turn it down under Agents")
            for seq,body in c.execute("SELECT seq,body FROM tickets WHERE state='proposed' ORDER BY seq").fetchall()]
def update(c):
    import follow
    r = follow.row(c)
    said = r["report"]
    if not said: return []
    if not follow.listening(r):
        # Every sign-in of the updater revoked: the owner switched it off.
        signins,working = c.execute("SELECT count(*),sum(revoked=0) FROM identities WHERE name GLOB 'updater-*'").fetchone()
        if signins and not working: return []
        raise LookupError("the updater is silent")
    holds = sorted(said["holds"])
    if not (holds and said["behind"]) or r["pull"] and set(holds)<=set(r["pull"]["accept"]): return []
    # Named by what it asks, so that each further merge is not a new thing.
    return [item("update:"+",".join(holds),"An update of Atlas needs your yes","Under Development, Atlas version")]

def recorded(c):
    """What Atlas's own records say waits, by part. None for a part that cannot be read, which is never counted as nothing."""
    practice,out = sections.practice(),{}
    parts = (("approvals",lambda:approvals(c,practice)),("tasks",lambda:tasks(c,practice)),("features",lambda:features(c,practice)),
             ("proposals",lambda:proposals(c)),("updates",lambda:update(c)))
    for name,part in parts:
        try: out[name] = part(); _unread.discard(name)
        except Exception as error:
            out[name] = None
            if name not in _unread: print("Needs me, unread:",name,type(error).__name__,file=sys.stderr)      # said once, not at every look
            _unread.add(name)
    return out
def pulls(changes,state):
    """The open changes whose title says that they wait for the owner."""
    import repo_tickets
    return [item(f"pr:{x['number']}",x["title"],f"Pull request #{x['number']}",x["url"]) for x in changes
            if x["state"] in ("open","draft") and repo_tickets.WAITS_TITLE.search(x["title"])]

def held():
    import push
    try: kept = push.load().get("needs")
    except OSError: return None
    return kept if isinstance(kept,dict) else {}
def keep(**values):
    import push
    with push._lock:
        data = push.load(); kept = data.get("needs")
        push.save({**data,"needs":{**(kept if isinstance(kept,dict) else {}),**values}})
def view(c,waiting_pulls,github):
    import push
    parts = recorded(c); kept = held()
    found,unread = [x for part in parts.values() for x in part or []],[k for k,v in parts.items() if v is None]
    return dict(waiting=found+waiting_pulls,unread=unread,github=github,todo=TODO,
        notify=dict(on=bool(kept and kept.get("on")),phones=len(push.status()["devices"]) if kept is not None else 0))

def current(fresh=False):
    """What waits now, by source. None for a source that could not be read whole. fresh: do not go by an earlier reading."""
    import repo_tickets
    with store(False) as c: parts = recorded(c)
    live,asked = repo_tickets.asking(),core.now()
    repo_tickets.refresh(live,0 if fresh else BACKGROUND,fresh)
    with repo_tickets._lock:
        at = repo_tickets._held["read"]
        good = live and not repo_tickets._held["trouble"] and not repo_tickets._held["more"] and at is not None and 0<=core.now()-at<BACKGROUND+repo_tickets.FRESH
        if fresh: good = good and at>=asked      # only a reading made now says what already waits
        waiting = pulls(repo_tickets._held["changes"],None) if good else None
    return dict(parts,github=waiting)

def words(new):
    """One line for each kind of what is new, with how many."""
    kinds = [x["key"].split(":",1)[0] for x in new]
    return [f"Started waiting for you: {KINDS[k] if kinds.count(k)==1 else f'{kinds.count(k)} of the kind '+KINDS[k].split(' ',1)[1]}. See Development" for k in dict.fromkeys(kinds)]
def compared(kept,now):
    """What was seen before, what is seen now and what of that is new."""
    before = dict(kept.get("seen") or {}); seen,new = dict(before),[]
    for source,found in now.items():
        if found is None: continue
        if source in seen: new += [x for x in found if x["key"] not in seen[source]]
        seen[source] = [x["key"] for x in found]
    return before,seen,new
def tick(fresh=False):
    """Tell once what has started to wait since the last look. The first look of a source only remembers it."""
    import push
    if not push.file().is_file() or not (held() or {}).get("on"): return
    with _looking:
        now = current(fresh)
        with push._lock:
            kept = held()
            if not kept or not kept.get("on"): return      # switched off meanwhile
            before,seen,new = compared(kept,now)
            if seen==before: return
            if not new: return keep(seen=seen)
        # Both or neither: a notice that is not stored is tried again, and one that is stored is not repeated. The database
        # comes before the phones' lock, as in the switch, and the lock is never held while waiting for another write.
        before = None
        try:
            with store() as c:
                with push._lock:
                    kept = held()
                    if not kept or not kept.get("on"): return
                    before,seen,new = compared(kept,now)
                    # The switch may have started anew meanwhile, and then nothing is new.
                    if new: c.execute("INSERT INTO notices(at,kind,lines) VALUES(?,'needs',?)",(core.now(),json.dumps(words(new))))
                    keep(seen=seen)
        except Exception:
            if before is not None:
                with contextlib.suppress(Exception): keep(seen=before)
            raise

class Notify(Request):
    on:bool
@router.post("/notify")
def notify(req:Notify,authorization:str|None=Header(None)):
    import push
    def op(c,actor):
        # Off and on again starts anew, so what waits by then is not told.
        try: keep(on=req.on,seen={})
        except OSError: fail(503,"Atlas cannot write to its disk, so nothing was changed")
        return dict(on=req.on)
    result = mutate(authorization,"owner","needs-me:notify",req,op)
    if req.on:
        try: tick(fresh=True)      # what waits at this moment counts as known
        except Exception as error: print("Needs me:",type(error).__name__,file=sys.stderr)
    return result
