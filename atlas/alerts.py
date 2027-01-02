"""Turns status problems into as few notices as possible. They are stored and shown here, and push.py sends them to the owner's phone.

One notice covers every problem found by the same check, and a problem is told once however often it repeats.
Recovery is told after ten clear minutes, so a service that comes and goes causes two notices, not twenty.
After a start, a silence that began before it is not told for a quarter of an hour: a computer that was off for the night has
not had time to send its first reading (SAFE-5). Waking from sleep counts as a start, as Atlas did not run meanwhile.

A service that vanishes from the readings has not recovered. Its alert stays open, unchecked, until the service is seen
running for ten minutes, or has been missing for a day (it was removed), or the owner removes the host.
"""
import asyncio, functools, json, sys
from datetime import datetime, timezone
from fastapi import APIRouter, Header
import core, metrics, monitor
from core import Request, fail, mutate, store

router = APIRouter(prefix="/v1/alerts")
EVERY = 30           # seconds between checks while the server runs
GRACE = 2*60         # an unknown state must last this long before it is told
SETTLE = 10*60       # a problem must stay away this long to count as over
MISSING = 24*3600    # a service left out of the readings this long is taken as removed
SELF_PLANNED = 24*3600   # how long a host's own shutdown message keeps it quiet
LONGEST_PLAN = 7*24*3600
KEPT,SHOWN = 200,20
PER_SOURCE = 50      # open alerts kept for one host, so a faulty reporter cannot fill the list
SILENCE = ("contact","condition")
QUIET = 15*60        # after Atlas starts, a silence that began before the start waits this long
started = core.now()     # when this Atlas started, which is when the server loaded this module, or when it last woke
ASLEEP = 5*60            # a longer pause between two looks of the running server means that the computer slept
looked = None            # when the running server last looked. None while no server runs

def tables(c):
    c.execute("""CREATE TABLE IF NOT EXISTS alerts(source TEXT NOT NULL, key TEXT NOT NULL, text TEXT NOT NULL, opened REAL NOT NULL,
        told TEXT, clear_since REAL, times INTEGER NOT NULL DEFAULT 1, held INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(source,key))""")
    core.add_columns(c,"alerts",missing_since="REAL")
    c.execute("CREATE TABLE IF NOT EXISTS notices(id INTEGER PRIMARY KEY, at REAL NOT NULL, kind TEXT NOT NULL, lines TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS planned(source TEXT PRIMARY KEY, until REAL NOT NULL)")

def woke(now):
    """A computer that sleeps pauses Atlas and does not restart it. The long gap is taken as a start.
    Every check asks, because a reading can arrive before the server's own next look."""
    global started,looked
    if looked is not None and now-looked>ASLEEP: started = looked = now
def check(c):
    """Compare the latest readings with what has already been told."""
    now = core.now()
    woke(now)
    # Nothing is written where nothing changes: an open page reads again at every write it is told of (LIVE-6).
    if c.execute("SELECT 1 FROM planned WHERE until<=?",(now,)).fetchone(): c.execute("DELETE FROM planned WHERE until<=?",(now,))
    plans = {s for s, in c.execute("SELECT source FROM planned")}
    old = {(s,k):dict(told=t,clear=x,held=h,opened=o,text=text,times=n,missing=m) for s,k,t,x,h,o,text,n,m in
           c.execute("SELECT source,key,told,clear_since,held,opened,text,times,missing_since FROM alerts")}
    problem,recovery,unchecked,readable,seen = [],[],[],{},set()
    hold = {}   # per source, whether an open problem could not be checked this time
    fixed = {}  # per source, how an open problem that is over is told
    absent = {} # per host, whether an open problem is about a service the reading leaves out
    found = []
    heard = {}   # per source, when it last reported, while the start is recent
    starting = started<=now<started+QUIET
    for envelope, in c.execute("SELECT envelope FROM readings ORDER BY source").fetchall():
        r = json.loads(envelope); s = monitor.show(r); name = s["id"]
        s.update(metrics.drive_news(c,name,s["drive"]),**metrics.pressure(c,name))
        heard[name] = monitor.epoch(r["last_attempt_at"])
        last = monitor.epoch(r["last_success_at"])
        away = name in plans or (r["payload"]["planned"] and last is not None and now-last<SELF_PLANNED)
        found.append((name,s["feed"],s["planned"],away,monitor.problems(s)))
        hold[name] = functools.partial(monitor.unread,s); absent[name] = functools.partial(monitor.missing,s); fixed[name] = functools.partial(monitor.over,s)
    # A home DNS resolver is watched the same way, but has no planned shutdown: the house depends on it.
    # So are the listed services, which are quiet while their host is off.
    import follow, resolver, services
    if starting:
        heard.update(("dns:"+n,at) for n,at in c.execute("SELECT name,at FROM resolvers"))
        heard.update(("service:"+i,at) for i,at in c.execute("SELECT service,at FROM service_latest"))
        heard.update(("updates",at) for at, in c.execute("SELECT heard FROM updates WHERE heard IS NOT NULL"))
    for name,feed,problems,unread in resolver.alerting(c)+services.alerting(c)+follow.alerting(c):
        found.append((name,feed,False,False,problems)); hold[name] = unread.__contains__
        kind,_,own = name.partition(":"); fixed[name] = functools.partial(dict(dns=resolver,updates=follow).get(kind,services).over,c,own)
    for name,feed,planned,away,problems in found:
        readable[name] = feed,planned
        for a in problems:
            key,level = a["key"],a["level"]; seen.add((name,key))
            row,held = old.get((name,key)),away and key in SILENCE
            if not row and sum(s==name for s,_ in old.keys()|seen)>PER_SOURCE: continue
            if not row:
                c.execute("INSERT INTO alerts(source,key,text,opened,held) VALUES(?,?,?,?,?)",(name,key,a["text"],now,held)); row = dict(told=None,clear=None,opened=now)
            else:
                # Not knowing any more is neither a new problem nor what was told, so the told words stay for the recovery.
                fainter = (row["told"],level)==("problem","unknown")
                text = row["text"] if fainter else a["text"]
                if (text,held,None,None)!=(row["text"],row["held"],row["clear"],row["missing"]):
                    c.execute("UPDATE alerts SET text=?,held=?,times=times+?,clear_since=NULL,missing_since=NULL WHERE source=? AND key=?",
                        (text,held,row["clear"] is not None and not fainter,name,key))
            waited = level=="problem" or now-row["opened"]>=a.get("grace",GRACE)
            quiet = starting and key=="contact" and heard.get(name,now)<started
            if not held and not quiet and waited and (row["told"] is None or (row["told"],level)==("unknown","problem")):
                c.execute("UPDATE alerts SET told=? WHERE source=? AND key=?",(level,name,key)); problem.append(a["text"])
    for (name,key),row in old.items():
        if (name,key) in seen: continue
        feed,planned = readable.get(name,(None,False))
        gone = feed is None
        # A silent, paused or departing host says nothing about its other problems, so they stay open.
        if not gone and (feed!="healthy" or (planned and key!="contact")):
            # Not told before its host went off, so its waiting time starts again when the host is back.
            if feed=="covered" and row["told"] is None: c.execute("DELETE FROM alerts WHERE source=? AND key=?",(name,key))
            continue
        if not gone and name in absent and absent[name](key):
            if row["missing"] is None: c.execute("UPDATE alerts SET missing_since=?,clear_since=NULL WHERE source=? AND key=?",(now,name,key))
            elif now-row["missing"]>=MISSING:
                c.execute("DELETE FROM alerts WHERE source=? AND key=?",(name,key))
                if row["told"]: unchecked.append("Missing from the readings for 24 hours, so no longer checked. Last alert: "+row["text"])
            continue
        if not gone and hold[name](key): continue
        if row["held"]:   # It came back, so the plan is over.
            c.execute("DELETE FROM planned WHERE source=?",(name,))
            metrics.planned(c,name,None)
        if gone or row["told"] is None: c.execute("DELETE FROM alerts WHERE source=? AND key=?",(name,key))
        elif row["clear"] is None: c.execute("UPDATE alerts SET clear_since=?,missing_since=NULL WHERE source=? AND key=?",(now,name,key))
        elif now-row["clear"]>=SETTLE:
            c.execute("DELETE FROM alerts WHERE source=? AND key=?",(name,key))
            recovery.append((fixed[name](key) or "No longer a problem: "+row["text"])+(f" (happened {row['times']} times)" if row["times"]>1 else ""))
    for kind,lines in (("problem",problem),("recovery",recovery),("unchecked",unchecked)):
        if lines: c.execute("INSERT INTO notices(at,kind,lines) VALUES(?,?,?)",(now,kind,json.dumps(services.brief(lines))))
    if problem or recovery or unchecked: c.execute("DELETE FROM notices WHERE id<=(SELECT max(id) FROM notices)-?",(KEPT,))

def tick():
    with store() as c: check(c)
async def forever():
    global looked
    looked = core.now()
    try:
        while True:
            await asyncio.sleep(EVERY)
            woke(core.now())      # before the check, so that a check that fails does not lose the gap
            looked = core.now()
            try: await asyncio.to_thread(tick)
            except Exception as error: print("Alert check failed:",error,file=sys.stderr)
    finally: looked = None

def iso(t): return datetime.fromtimestamp(t,timezone.utc).isoformat()
def shown(rows):
    """Notices as the page gets them. Each says whether it went to a phone or is only shown on the page."""
    import push
    sent = push.sent()
    return [dict(at=iso(at),kind=kind,lines=lines,delivery="phone" if (id,at) in sent else "page",phones=sent.get((id,at),0)) for id,at,kind,lines in rows]
def view(c):
    import push
    return dict(delivery="phone" if push.on() else "page",
        open=[dict(source=s,text=t,held=bool(h),clearing=x is not None) for s,t,h,x in c.execute("SELECT source,text,held,clear_since FROM alerts ORDER BY source,key")],
        notices=shown((i,a,k,json.loads(l)) for i,a,k,l in c.execute("SELECT id,at,kind,lines FROM notices ORDER BY id DESC LIMIT ?",(SHOWN,))),
        planned=[dict(source=s,until=iso(u)) for s,u in c.execute("SELECT source,until FROM planned WHERE until>? ORDER BY source",(core.now(),))])

class Planned(Request):
    source:monitor.Name
    until:core.When|None   # None ends the plan now
@router.post("/planned")
def planned(req:Planned,authorization:str|None=Header(None)):
    until = req.until and req.until.timestamp()
    def op(c,actor):
        if not c.execute("SELECT 1 FROM readings WHERE source=?",(req.source,)).fetchone(): fail(404,"Unknown source")
        c.execute("DELETE FROM planned WHERE source=?",(req.source,))
        if until is not None:
            if not core.now()<until<=core.now()+LONGEST_PLAN: fail(422,"A planned shutdown ends in the future, at most seven days away")
            c.execute("INSERT INTO planned VALUES(?,?)",(req.source,until))
        import metrics
        metrics.planned(c,req.source,until)
        return dict(source=req.source,until=until and iso(until))
    return mutate(authorization,"owner","planned",req,op)
