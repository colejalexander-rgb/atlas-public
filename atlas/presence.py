"""Holds heavy work back by itself while a game runs, and lets it return slowly. The owner has to turn this on.

A sensor says only that a game runs, that none runs, or that it does not know. It never says which: program names stay on the
computer, and a report that carries more is refused. All of this can only add a hold. It never changes the mode that the
owner chose, a stop, Maintenance, an allowance or an identity.

Each sensor speaks for itself. Only the one that saw a game can say that it ended, and one that falls silent or is signed
out holds heavy work back until it is heard again or the owner turns this off.
"""
import time
from typing import Literal
from fastapi import APIRouter, Header
import core
from core import Request, Rev, acting, authenticate, fail, mutate, note, store, stringify

router = APIRouter(prefix="/v1/presence")
FRESH = 60       # seconds a report counts for. A longer silence means that nothing is known
QUIET = 300      # seconds without a game, reported without a break, before heavy work returns
STEP = 60        # seconds between two heavy jobs that return, until every heavy slot is in use again
AHEAD = 5        # seconds a sensor's clock may be fast

def tables(c):
    c.execute("CREATE TABLE IF NOT EXISTS presence(id INTEGER PRIMARY KEY, revision INTEGER NOT NULL, enabled INTEGER NOT NULL, slow INTEGER NOT NULL)")
    c.execute("INSERT OR IGNORE INTO presence(id,revision,enabled,slow) VALUES(1,1,0,0)")
    # observed: when it last looked. quiet: the first look of this quiet. heard and up: when that arrived, on two clocks.
    c.execute("CREATE TABLE IF NOT EXISTS presence_sensors(actor TEXT PRIMARY KEY, seen TEXT NOT NULL, observed REAL NOT NULL, quiet REAL, heard REAL NOT NULL, up REAL NOT NULL, request_id TEXT NOT NULL, payload TEXT NOT NULL)")

def steady():
    """A clock that nobody can set. It starts again with the computer."""
    return time.monotonic()
def row(c): return dict(zip(("revision","enabled","slow"),c.execute("SELECT revision,enabled,slow FROM presence WHERE id=1").fetchone()))
def sensors(c):
    rows = c.execute("""SELECT p.actor,p.seen,p.observed,p.quiet,p.heard,p.up,p.request_id,p.payload,p.actor<>'owner' AND coalesce(i.revoked,1)
        FROM presence_sensors p LEFT JOIN identities i ON i.name=p.actor ORDER BY p.rowid""").fetchall()
    return [dict(zip(("name","seen","observed","quiet","heard","up","request_id","payload","gone"),r)) for r in rows]
def fresh(s):
    """Whether its last report still counts. Both clocks must agree, so that one set back cannot make an old report new."""
    return not s["gone"] and core.now()-s["observed"]<=FRESH and 0<=core.now()-s["heard"]<=FRESH and 0<=steady()-s["up"]<=FRESH
def game(c):
    """Whether running heavy work should come to a stop. A sensor that fell silent during a game has not seen it end."""
    return bool(row(c)["enabled"]) and any(s["seen"]=="game" for s in sensors(c))
def holding(c):
    """Why no heavy job may start now and who can end that: the owner, the sensor, the game or time. Or None."""
    import modes
    p,heard = row(c),sensors(c)
    if not p["enabled"]: return None
    if any(s["seen"]=="game" and fresh(s) for s in heard): return "A game is running","game"
    for s in heard:
        if s["gone"]: return f"The sensor {s['name']} is signed out, so it cannot say whether a game runs. The owner can turn the automatic hold off and on again to leave it out","owner"
    for s in heard:
        if s["seen"]=="game": return f"A game was running when {s['name']} was last heard","sensor"
    for s in heard:
        if not fresh(s): return f"It is not known whether a game runs. The sensor {s['name']} is silent","sensor"
    if not heard or any(s["seen"]=="unknown" for s in heard): return "It is not known whether a game runs","sensor"
    if any(s["observed"]-s["quiet"]<QUIET for s in heard): return "Heavy jobs return after five quiet minutes","time"
    if p["slow"] and modes.lately(c): return "Heavy jobs return one at a time","time"
def holds(c): return (holding(c) or (None,))[0]

def claimed(c,heavy,running,slots):
    """A job just started. Once every heavy slot is in use, work has returned and the pace is normal again."""
    if heavy and running>=slots: c.execute("UPDATE presence SET slow=0 WHERE id=1")
def view(c):
    p,heard = row(c),sensors(c); on = bool(p["enabled"]); said = [s["seen"] if fresh(s) else "unknown" for s in heard]
    seen = "game" if "game" in said else "clear" if said and set(said)=={"clear"} else "unknown"
    quiet = max(s["quiet"] for s in heard) if on and seen=="clear" else None
    return dict(revision=p["revision"],enabled=on,seen=seen,sensors=[dict(name=s["name"],seen=now,last_report_epoch=s["observed"],signed_out=bool(s["gone"])) for s,now in zip(heard,said)],
        holds=holds(c),quiet_since_epoch=quiet,returns_epoch=quiet+QUIET if quiet is not None and core.now()<quiet+QUIET else None,simulated=True)

class Switch(Rev):
    enabled:bool
class Seen(Request):
    seen:Literal["game","clear","unknown"]
    observed_at:core.When
@router.post("")
def switch(req:Switch,authorization:str|None=Header(None)):
    """Turning it on forgets every sensor and what it saw, so heavy work waits for a report and then five quiet minutes."""
    def op(c,actor):
        if row(c)["revision"]!=req.revision: fail(409,"This setting changed. Refresh first")
        c.execute("DELETE FROM presence_sensors"); c.execute("UPDATE presence SET revision=revision+1,enabled=?,slow=1 WHERE id=1",(req.enabled,))
        return view(c)
    return mutate(authorization,"owner","presence",req,op)
@router.post("/report")
def report(req:Seen,authorization:str|None=Header(None)):
    """Taken during a stop too, like every status reading. Only a clear can be refused for its time: the others only hold."""
    with store() as c, acting(authenticate(c,authorization,"report")) as actor:
        s = next((s for s in sensors(c) if s["name"]==actor),None); payload = stringify(req.model_dump(mode="json"))
        if s and s["request_id"]==req.request_id:
            if s["payload"]!=payload: fail(409,"Request ID reused with different input")
            return dict(accepted=True)
        if not row(c)["enabled"]: fail(409,"The owner has not turned this on")
        now,at,clear = core.now(),req.observed_at.timestamp(),req.seen=="clear"
        if clear and at>now+AHEAD: fail(422,"This report is from the future. Check the clock")
        if clear and now-at>FRESH: fail(409,"This report is too old to count")
        if at>now+AHEAD: at = now
        back = bool(s) and s["heard"]>now      # the clock was set back, so the times before do not compare with these
        if s and not back and (at<s["observed"] or clear and at==s["observed"]):
            if clear: fail(409,"A newer report is already here")
            # Something was seen before the last clear, so the quiet starts at that clear and no earlier.
            if s["seen"]=="clear" and s["quiet"]<s["observed"]:
                c.execute("UPDATE presence_sensors SET quiet=observed WHERE actor=?",(actor,)); c.execute("UPDATE presence SET slow=1 WHERE id=1"); note(c,actor,f"presence-report:{req.seen}",dict(late=True))
            return dict(accepted=True)
        unbroken = clear and s and not back and s["seen"]=="clear" and fresh(s) and at-s["observed"]<=FRESH
        quiet = None if not clear else s["quiet"] if unbroken else max(at,now) if back else at
        c.execute("INSERT INTO presence_sensors VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(actor) DO UPDATE SET seen=excluded.seen,observed=excluded.observed,quiet=excluded.quiet,heard=excluded.heard,up=excluded.up,request_id=excluded.request_id,payload=excluded.payload",(actor,req.seen,at,quiet,now,steady(),req.request_id,payload))
        if not unbroken: c.execute("UPDATE presence SET slow=1 WHERE id=1")
        # Only a change is noted. A report every 30 seconds would push everything else out of the audit view.
        if not s or s["seen"]!=req.seen or clear and not unbroken: note(c,actor,f"presence-report:{req.seen}",dict(late=False))
        return dict(accepted=True)
