"""The desktop's power rules (roadmap B and E2). Simulated only: nothing here reaches a plug or a computer.

An action is allowed only on current readings. One runs at a time. It ends when a fresh Windows reading
confirms it, and otherwise times out. Nothing retries or escalates by itself.
The Windows reading is core's device state. The network and smart plug readings are kept here.
"""
from datetime import datetime, timezone
import core

SIGNALS = dict(network=("up","down"),plug=("on","off"))
# action: seconds to wait, the Windows reading that confirms it, what Windows shows meanwhile
ACTIONS = {"start":(300,"running","starting"),"restart":(300,"running","starting"),
    "shutdown":(180,"off","stopping"),"sleep":(120,"asleep","stopping"),
    "off-wait-on":(360,"running","starting"),"emergency-cycle":(360,"running","starting")}
OWNER_ONLY = ("shutdown","sleep","off-wait-on","emergency-cycle")
PLUG_ACTIONS = ("start","off-wait-on","emergency-cycle")
SHOWN = 10

def tables(c):
    c.execute("CREATE TABLE IF NOT EXISTS power_signals(name TEXT PRIMARY KEY, value TEXT NOT NULL, observed REAL)")
    c.execute("""CREATE TABLE IF NOT EXISTS power_ops(id INTEGER PRIMARY KEY, action TEXT NOT NULL, actor TEXT NOT NULL,
        status TEXT NOT NULL, started REAL NOT NULL, deadline REAL NOT NULL, ended REAL)""")
    c.execute("CREATE UNIQUE INDEX IF NOT EXISTS one_power_operation ON power_ops(status) WHERE status='active'")

def iso(t): return None if t is None else datetime.fromtimestamp(t,timezone.utc).isoformat()

def signals(c):
    """Each reading as it may be shown or acted on. `fitted` says it has been read at some time."""
    rows = {n:(v,o) for n,v,o in c.execute("SELECT name,value,observed FROM power_signals")}
    out = {}
    for name in SIGNALS:
        value,seen = rows.get(name,("unknown",None))
        fresh = seen is not None and 0<=core.now()-seen<=core.DEVICE_MAX_AGE
        out[name] = dict(value=value if fresh else "unknown",stale=value!="unknown" and not fresh,
                         fitted=name in rows,observed_at=iso(seen))
    return out

def observe(c,name,value):
    c.execute("INSERT OR REPLACE INTO power_signals VALUES(?,?,?)",(name,value,core.now()))

def refusal(action,windows,network,plug,fitted):
    """Why these readings do not allow the action, or None. `fitted` means a plug has been read before."""
    if network=="down": return "The network reading says down. A lost connection never changes power"
    if windows in ("starting","stopping"): return f"The desktop was last seen {windows}. Take a new reading first"
    if action in ("restart","shutdown","sleep"):
        if windows!="running": return f"{action.title()} needs a current reading that Windows is running"
    elif action=="start":
        if windows=="running": return "The desktop already answers"
        if not fitted:
            if windows!="off": return "Start needs a current reading that Windows is off"
        elif plug=="unknown": return "The plug reading is not current"
        elif plug=="on":
            return "The plug is already on. Use off, wait, on" if windows=="off" else "The plug is on and shutdown is not confirmed"
        elif windows in ("asleep","frozen"): return "The readings disagree. The plug is off but Windows was seen powered"
    elif action=="off-wait-on":
        if plug!="on" or windows!="off": return "Off, wait, on needs the plug read as on and shutdown confirmed"
    elif action=="emergency-cycle":
        if plug!="on" or windows!="frozen": return "Emergency use needs a confirmed freeze and the plug read as on"
    return None

def expire(c):
    c.execute("UPDATE power_ops SET status='timed_out',ended=deadline WHERE status='active' AND deadline<?",(core.now(),))
def busy(c):
    """The action still being waited for, or None. A late one no longer counts."""
    row = c.execute("SELECT action FROM power_ops WHERE status='active' AND deadline>=?",(core.now(),)).fetchone()
    return row and row[0]

def begin(c,action,actor,windows):
    """Start the one operation, inside the caller's transaction. Returns what Windows shows while it runs."""
    expire(c)
    if busy(c): core.fail(409,f"A {busy(c)} is still in progress")
    s = signals(c)
    why = refusal(action,windows,s["network"]["value"],s["plug"]["value"],s["plug"]["fitted"])
    if why: core.fail(409,why)
    seconds,_,meanwhile = ACTIONS[action]
    now = core.now()
    c.execute("INSERT INTO power_ops(action,actor,status,started,deadline) VALUES(?,?,'active',?,?)",(action,actor,now,now+seconds))
    # Never assume the plug did as it was told. It has to be read again.
    if action in PLUG_ACTIONS and s["plug"]["fitted"]: observe(c,"plug","unknown")
    return meanwhile

def end(c,status):
    expire(c)
    return c.execute("UPDATE power_ops SET status=?,ended=? WHERE status='active'",(status,core.now())).rowcount
def seen(c,windows):
    """A new Windows reading may confirm the running operation, or show that it failed."""
    expire(c)
    action = busy(c)
    if not action: return
    if windows==ACTIONS[action][1]: end(c,"done")
    elif windows=="frozen": end(c,"failed")

def view(c,windows):
    s,now = signals(c),core.now()
    history = [dict(action=a,actor=who,status="timed_out" if st=="active" and now>d else st,started_at=iso(b),deadline=iso(d),ended_at=iso(e))
               for a,who,st,b,d,e in c.execute("SELECT action,actor,status,started,deadline,ended FROM power_ops ORDER BY id DESC LIMIT ?",(SHOWN,))]
    active = next((h for h in history if h["status"]=="active"),None)
    waiting = active and f"A {active['action']} is still in progress"
    return dict(signals=s,active=active,history=history,
        refused={a:waiting or refusal(a,windows,s["network"]["value"],s["plug"]["value"],s["plug"]["fitted"]) for a in ACTIONS})
