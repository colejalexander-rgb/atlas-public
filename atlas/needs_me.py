"""What waits on the owner, and the phone notice when something starts to. TICK-01 v2.

The list is made from Atlas's own records and from the project's open changes as repo_tickets.py last read them. The owner's
to-do list is kept in a private project, which Atlas has no key for, so it reads as unknown and never as empty.

The notice is off until the owner turns it on. The switch and what already waited are kept beside the phones, in push.json,
which no backup holds, so a restored copy or a second Atlas tells nothing.
"""
import json, sys
from fastapi import APIRouter, Header
import core, sections
from core import Request, authenticate, fail, mutate, store

router = APIRouter(prefix="/v1/needs-me")
BACKGROUND = 30*60      # seconds between readings of GitHub that no open page asked for
TODO = dict(state="unknown",why="Your to-do list is in your private notes. Atlas has no key for them, which needs your yes.")

def item(key,title,line,url=None): return dict(key=key,title=title,line=line,url=url)

def approvals(c,practice):
    import controls
    return [item("approval:"+a["id"],f"Allow {a['action']} {a['target']}","Asked by "+a["actor"]) for a in controls.listing(c,"owner")
            if a["status"]=="waiting" and (practice or a["action"] not in ("restart","dns-pause"))]
def tasks(c,practice):
    """The same cases in which the page says that a task needs the owner (jobState in 120-agent-ways.js)."""
    out = []
    for id, in c.execute("SELECT id FROM tasks WHERE status NOT IN ('accepted','cancelled') ORDER BY rowid").fetchall():
        t = core.task(c,id)
        # Without the practice parts, only what an agent works on counts, as on Today.
        if not practice and not (t.get("agent") or c.execute("SELECT 1 FROM attempts WHERE task=? AND agent IS NOT NULL",(id,)).fetchone()): continue
        gone = any((c.execute("SELECT status FROM tasks WHERE id=?",(x,)).fetchone() or [""])[0]=="cancelled" for x in t.get("blocked_by") or [])
        why = (t["held"] if t.get("held")
            else "Its last try passed. Accept it, send it back or cancel it" if t["status"]=="review" and not (t.get("needs_review") and t.get("review")!="approved")
            else None if t["status"] in ("review","running") or t.get("waits")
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
    if not (said and said["holds"] and said["behind"] and follow.listening(r)): return []
    return [item("update:"+said["newest"],"An update of Atlas needs your yes","Under Development, Atlas version")]

def recorded(c):
    """What Atlas's own records say waits. A part that cannot be read is left out and named, never counted as nothing."""
    practice,out,unread = sections.practice(),[],[]
    parts = (("approvals",lambda:approvals(c,practice)),("tasks",lambda:tasks(c,practice)),("features",lambda:features(c,practice)),
             ("proposals",lambda:proposals(c)),("updates",lambda:update(c)))
    for name,part in parts:
        try: out += part()
        except Exception as error: unread.append(name); print("Needs me, unread:",name,type(error).__name__,file=sys.stderr)
    return out,unread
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
    found,unread = recorded(c); kept = held()
    return dict(waiting=found+waiting_pulls,unread=unread,github=github,todo=TODO,
        notify=dict(on=bool(kept and kept.get("on")),phones=len(push.status()["devices"]) if kept is not None else 0))

def current():
    """What waits now, by source. None for a source that could not be read whole."""
    import repo_tickets
    with store(False) as c: found,unread = recorded(c)
    live = repo_tickets.asking()
    repo_tickets.refresh(live,BACKGROUND)
    with repo_tickets._lock:
        at = repo_tickets._held["read"]
        good = live and not repo_tickets._held["trouble"] and at is not None and 0<=core.now()-at<BACKGROUND+repo_tickets.FRESH
        waiting = pulls(repo_tickets._held["changes"],None) if good else None
    return dict(atlas=None if unread else found,github=waiting)

def tick():
    """Tell once what has started to wait since the last look. The first look of a source only remembers it."""
    import push, services
    if not push.file().is_file() or not (held() or {}).get("on"): return
    now = current()
    with push._lock:
        kept = held()
        if not kept or not kept.get("on"): return      # switched off meanwhile
        seen = dict(kept.get("seen") or {}); new = []
        for source,found in now.items():
            if found is None: continue
            if source in seen: new += [x for x in found if x["key"] not in seen[source]]
            seen[source] = [x["key"] for x in found]
        # Written first: a notice that is lost to a stop here is better than one told every 20 seconds on a full disk.
        keep(seen=seen)
    if new:
        lines = [x["title"] for x in new]
        with store() as c: c.execute("INSERT INTO notices(at,kind,lines) VALUES(?,'needs',?)",(core.now(),json.dumps(lines)))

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
        try: tick()      # what waits at this moment counts as known
        except Exception as error: print("Needs me:",type(error).__name__,file=sys.stderr)
    return result
