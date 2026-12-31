"""Cole's services: one entry each, whether it runs now, and a year of daily history.

Atlas never calls a service. Something outside sends one reading per service, so a broken one cannot hold up the rest.
Opens and errors arrive as running totals. Atlas adds up the differences, so a lost or repeated reading loses and
doubles nothing. A lower total means the service restarted. Days are UTC days.
"""
import json, re
from datetime import datetime, timezone
from typing import Annotated, Literal
from urllib.parse import urlsplit
from fastapi import APIRouter, Header
from pydantic import AfterValidator, Field
import core, screen
from settings import setting
from core import Request, Rev, acting, authenticate, fail, mutate, store, stringify

router = APIRouter(prefix="/v1/services")
MAX_SERVICES = 50
MAX_AGE = 5*60        # seconds before a reading says nothing about now
KEEP_DAYS = 366
SLOT,SLOTS = 1800,48   # the last 24 hours in half-hours
GROUPS = ("Apps","House","Agents","Experiments")
KEEP_CHANGES = 500    # per service, so one that flaps cannot fill the database
SLACK = 60
SAMPLE = "sample-"
Id = Annotated[str,Field(min_length=1,max_length=64,pattern=r'^[a-z0-9][a-z0-9-]*$')]
Total = Annotated[int,Field(ge=0,le=10**12)]
Size = Annotated[float,Field(ge=0,le=10**9)]

def tables(c):
    c.execute("""CREATE TABLE IF NOT EXISTS services(id TEXT PRIMARY KEY, revision INTEGER NOT NULL, name TEXT NOT NULL, address TEXT, host TEXT,
        simulated INTEGER NOT NULL, added REAL NOT NULL, retired REAL, kind TEXT NOT NULL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS service_latest(service TEXT PRIMARY KEY, actor TEXT NOT NULL, request_id TEXT NOT NULL, payload TEXT NOT NULL,
        at REAL NOT NULL, state TEXT NOT NULL, opens_total INTEGER, errors_total INTEGER, reason TEXT)""")
    # hours has one bit for each hour of the day in which a check arrived.
    c.execute("""CREATE TABLE IF NOT EXISTS service_days(service TEXT NOT NULL, day INTEGER NOT NULL, hours INTEGER NOT NULL, checks INTEGER NOT NULL,
        up INTEGER NOT NULL, opens INTEGER, errors INTEGER, memory_sum REAL NOT NULL, memory_n INTEGER NOT NULL, storage_mb REAL, PRIMARY KEY(service,day))""")
    c.execute("CREATE TABLE IF NOT EXISTS service_slots(service TEXT NOT NULL, slot INTEGER NOT NULL, checks INTEGER NOT NULL, up INTEGER NOT NULL, opens INTEGER, PRIMARY KEY(service,slot))")
    c.execute("CREATE TABLE IF NOT EXISTS service_changes(id INTEGER PRIMARY KEY, service TEXT NOT NULL, at REAL NOT NULL, state TEXT NOT NULL)")
    c.execute("CREATE INDEX IF NOT EXISTS service_changes_by ON service_changes(service,id)")

def iso(t): return None if t is None else datetime.fromtimestamp(t,timezone.utc).isoformat()
def plain(text):
    if any(ord(x)<32 for x in text): raise ValueError("Use one line of plain text")
    if screen.secret(text): raise ValueError(screen.MESSAGE)
    return text
def web(text):
    """An address the page may link to. It is shown to anyone who can read the list, so it may not carry a sign-in."""
    plain(text)
    parts = urlsplit(text)
    try: parts.port
    except ValueError: raise ValueError("The address has a bad port")
    if parts.scheme not in ("http","https") or not parts.hostname or any(x.isspace() for x in text): raise ValueError("Use a full http or https address")
    if "@" in parts.netloc or parts.query or parts.fragment: raise ValueError("Leave sign-ins, ? and # out of the address")
    return text
Label = Annotated[str,Field(min_length=1,max_length=80),AfterValidator(plain)]
Reason = Annotated[str,Field(min_length=1,max_length=200),AfterValidator(plain)]
Address = Annotated[str,Field(min_length=1,max_length=300),AfterValidator(web)]

class New(Request):
    id:Id
    name:Label
    group:Literal[GROUPS]="Apps"
    address:Address|None=None
    host:Label|None=None
class Change(Rev):
    name:Label
    group:Literal[GROUPS]="Apps"
    address:Address|None=None
    host:Label|None=None
class Retire(Rev):
    retired:bool
class Report(Request):
    service:Id
    simulated:bool=True
    observed_at:core.When
    state:Literal["running","unhealthy","stopped","unknown"]
    reason:Reason|None=None   # why it is not running, in a few words
    opens_total:Total|None=None
    errors_total:Total|None=None
    memory_mb:Size|None=None
    storage_mb:Size|None=None

COLUMNS = ("id","revision","name","address","host","simulated","added","retired","kind")
def find(c,id):
    row = c.execute(f"SELECT {','.join(COLUMNS)} FROM services WHERE id=?",(id,)).fetchone()
    if not row: fail(404,"Unknown service")
    return dict(zip(COLUMNS,row))
def match(c,id,revision):
    s = find(c,id)
    if s["revision"]!=revision: fail(409,"Stale revision")
    return s
def entry(s): return dict({k:v for k,v in s.items() if k!="kind"},group=s["kind"],simulated=bool(s["simulated"]),added=iso(s["added"]),retired=iso(s["retired"]))
def add(c,id,name,address,host,simulated,group="Apps"):
    if c.execute("SELECT 1 FROM services WHERE id=?",(id,)).fetchone(): fail(409,"Service exists")
    if c.execute("SELECT count(*) FROM services").fetchone()[0]>=MAX_SERVICES: fail(409,"Too many services")
    c.execute("INSERT INTO services VALUES(?,1,?,?,?,?,?,NULL,?)",(id,name,address,host,simulated,core.now(),group))

def grown(total,before):
    """What a running total added since the last one known. None when there is nothing to compare."""
    if total is None or before is None: return None
    return total-before if total>=before else total
def record(c,service,at,state,opens=None,errors=None,memory=None,storage=None):
    """Add one check to its day. A check that could not tell is no check, but what was counted still counts."""
    day,hour = int(at//86400),int(at%86400//3600)
    known = state!="unknown"
    c.execute("""INSERT INTO service_days VALUES(:s,:d,:hours,:checks,:up,:opens,:errors,:mem,:mem_n,:storage)
        ON CONFLICT(service,day) DO UPDATE SET hours=hours|:hours,checks=checks+:checks,up=up+:up,
        opens=CASE WHEN :opens IS NULL THEN opens ELSE coalesce(opens,0)+:opens END,errors=CASE WHEN :errors IS NULL THEN errors ELSE coalesce(errors,0)+:errors END,
        memory_sum=memory_sum+:mem,memory_n=memory_n+:mem_n,storage_mb=coalesce(:storage,storage_mb)""",
        dict(s=service,d=day,hours=1<<hour if known else 0,checks=int(known),up=int(state=="running"),opens=opens,errors=errors,
             mem=memory or 0,mem_n=int(memory is not None),storage=storage))
    c.execute("""INSERT INTO service_slots VALUES(:s,:slot,:checks,:up,:opens) ON CONFLICT(service,slot) DO UPDATE SET checks=checks+:checks,up=up+:up,
        opens=CASE WHEN :opens IS NULL THEN opens ELSE coalesce(opens,0)+:opens END""",dict(s=service,slot=int(at//SLOT),checks=int(known),up=int(state=="running"),opens=opens))
def changed(c,service,at,state):
    c.execute("INSERT INTO service_changes(service,at,state) VALUES(?,?,?)",(service,at,state))
def noticed(c):
    import alerts
    alerts.check(c)
def prune(c,service):
    now = core.now()
    c.execute("DELETE FROM service_days WHERE service=? AND day<=?",(service,int(now//86400)-KEEP_DAYS))
    c.execute("DELETE FROM service_slots WHERE service=? AND slot<=?",(service,int(now//SLOT)-SLOTS))
    # The newest change says since when the state holds, so it stays however old it is.
    c.execute("""DELETE FROM service_changes WHERE service=:s AND id<(SELECT max(id) FROM service_changes WHERE service=:s) AND (at<:old OR id<=
        (SELECT id FROM service_changes WHERE service=:s ORDER BY id DESC LIMIT 1 OFFSET :keep))""",dict(s=service,old=now-KEEP_DAYS*86400,keep=KEEP_CHANGES))

def period(rows,first,start,days):
    """Sums over whole days [start,start+days). Hours before the first check, and the hour under way, are not expected."""
    now_hour = int(core.now()//3600)
    found = [rows[d] for d in range(start,start+days) if d in rows]
    seen = sum(r["hours"].bit_count() for r in found)
    expected = 0
    if first is not None:
        expected = max(0,min((start+days)*24,now_hour)-max(start*24,first))
        today = rows.get(now_hour//24)
        if start<=now_hour//24<start+days and today and today["hours"]>>now_hour%24&1: expected += 1
    def total(key):
        known = [r[key] for r in found if r[key] is not None]
        return sum(known) if known else None
    checks,up,n = (sum(r[k] for r in found) for k in ("checks","up","memory_n"))
    storage = [r["storage_mb"] for r in found if r["storage_mb"] is not None]
    # Rounded down, so a failure never reads as 100%.
    return dict(checks=checks,up_pct=1000*up//checks/10 if checks else None,hours_seen=seen,hours_expected=expected,opens=total("opens"),errors=total("errors"),
                memory_mb=round(sum(r["memory_sum"] for r in found)/n,1) if n else None,storage_mb=storage[-1] if storage else None)

DAY = ("day","hours","checks","up","opens","errors","memory_sum","memory_n","storage_mb")
def daily(c,id):
    rows = {r[0]:dict(zip(DAY,r)) for r in c.execute(f"SELECT {','.join(DAY)} FROM service_days WHERE service=? ORDER BY day",(id,))}
    checked = [r for r in rows.values() if r["hours"]]
    # The lowest bit is the first hour of that day with a check.
    first = checked[0]["day"]*24+(checked[0]["hours"]&-checked[0]["hours"]).bit_length()-1 if checked else None
    return rows,first
def last_day(c,id):
    """The last 24 hours, oldest first. "none" is no check at all. One failed check makes a half-hour "down"."""
    rows = {r[0]:r[1:] for r in c.execute("SELECT slot,checks,up,opens FROM service_slots WHERE service=?",(id,))}
    now,out = int(core.now()//SLOT),[]
    for n in range(now-SLOTS+1,now+1):
        checks,up,opens = rows.get(n,(0,0,None))
        out.append(dict(start=iso(n*SLOT),state="none" if not checks else "up" if up==checks else "down",opens=opens))
    return out
def show(c,s):
    last = c.execute("SELECT at,state,reason FROM service_latest WHERE service=?",(s["id"],)).fetchone()
    fresh = bool(last) and -SLACK<=core.now()-last[0]<=MAX_AGE
    rows,first = daily(c,s["id"])
    since = c.execute("SELECT at FROM service_changes WHERE service=? ORDER BY id DESC LIMIT 1",(s["id"],)).fetchone()
    if last and not fresh: since = (last[0]+MAX_AGE,)   # it stopped being known then
    today = int(core.now()//86400)
    return dict(entry(s),state=last[1] if fresh else "unknown",last_state=last and last[1],stale=bool(last) and not fresh,heard_at=iso(last and last[0]),state_since=iso(since and since[0]),
                reason=last[2] if fresh and last[1]!="running" else None,last_day=last_day(c,s["id"]),
                this_week=period(rows,first,today-6,7),last_week=period(rows,first,today-13,7))

SILENT,BACK = "No current reading for "," is reporting again"
def alerting(c):
    """For the alert and status code, like resolver.alerting: (source, feed, problems, unread).
    "covered" is a service whose host is off: its open problems stay, and nothing new is raised."""
    import monitor
    now = core.now()
    quiet,hosts = set(),set()
    for envelope, in c.execute("SELECT envelope FROM readings"):
        host = monitor.show(json.loads(envelope)); hosts.add(host["id"])
        if host["feed"] not in ("healthy","paused") or host["planned"] or host["condition"]=="down": quiet.add(host["id"])
    quiet |= hosts & {s for s, in c.execute("SELECT source FROM planned WHERE until>?",(now,))}
    told = dict(c.execute("SELECT source,told FROM alerts WHERE key='state' AND told IS NOT NULL"))
    out = []
    for id,name,host,at,state,reason in c.execute("""SELECT id,name,host,at,state,reason FROM services JOIN service_latest ON service=id
            WHERE retired IS NULL ORDER BY name,id""").fetchall():
        fresh,covered,found,source = -SLACK<=now-at<=MAX_AGE,host in quiet,[],"service:"+id
        def alert(key,text,level): found.append(dict(source=source,key=key,level=level,text=text))
        if not fresh:
            if not covered: alert("contact",SILENT+name,"unknown")
        elif state!="running" and (not covered or told.get(source) in ("problem",state)):
            alert("state",(f"{name} cannot be checked" if state=="unknown" else f"{name} is {state}")+(f": {reason}" if reason else ""),"unknown" if state=="unknown" else "problem")
        out.append((source,"healthy" if fresh and (state=="running" or not covered) else "covered" if covered else "stale",found,set()))
    return out
def over(c,id,key):
    """How a problem that is fixed is told, like monitor.over."""
    row = c.execute("SELECT name FROM services WHERE id=?",(id,)).fetchone()
    return row and {"contact":row[0]+BACK,"state":f"{row[0]} is running again"}.get(key)
def brief(lines):
    """Many services usually go silent for one reason, so they share a line that names three and counts the rest. So they do when they are back."""
    def few(names): return ", ".join(names[:3])+(f" and {len(names)-3} more" if len(names)>3 else "")
    silent,back = [l for l in lines if l.startswith(SILENT)],[l for l in lines if re.search(re.escape(BACK)+r"( \(happened \d+ times\))?$",l)]
    if silent: lines = [l for l in lines if l not in silent]+[SILENT+few([l[len(SILENT):] for l in silent])]
    if len(back)>1: lines = [l for l in lines if l not in back]+[few(["".join(l.rsplit(BACK,1)) for l in back])+" are reporting again"]
    return lines
def attention(c,skip=()):
    """The same problems as lines for the status box. A source named in skip is left out."""
    found = []
    for source,feed,x,_ in alerting(c):
        if source in skip: continue
        # Its host is off and nothing newer is known, so what was told still stands.
        if feed=="covered" and not x: x = [dict(source=source,key=k,level=l,text=t) for k,l,t in
            c.execute("SELECT key,told,text FROM alerts WHERE source=? AND told IS NOT NULL AND clear_since IS NULL ORDER BY key",(source,))]
        found += x
    silent = [a["text"] for a in found if a["key"]=="contact"]
    return [a for a in found if a["key"]!="contact"]+[dict(source="services",key="contact",level="unknown",text=t) for t in brief(silent)]

@router.get("")
def listing(authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"read")
        found = [dict(zip(COLUMNS,r)) for r in c.execute(f"SELECT {','.join(COLUMNS)} FROM services ORDER BY name,id").fetchall()]
        return dict(services=[show(c,s) for s in found if s["retired"] is None],retired=[entry(s) for s in found if s["retired"] is not None])
@router.get("/{id}/history")
def history(id:str,authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"read")
        s = find(c,id)
        rows,first = daily(c,id)
        today = int(core.now()//86400)
        # A day without a row is listed too: a gap is part of the history.
        start = min(rows,default=today+1)
        days = [dict(date=iso(d*86400)[:10],**period(rows,first,d,1)) for d in range(today,max(start,today-KEEP_DAYS+1)-1,-1)]
        return dict(entry(s),days=days,year=period(rows,first,today-KEEP_DAYS+1,KEEP_DAYS),
            changes=[dict(at=iso(a),state=x) for a,x in c.execute("SELECT at,state FROM service_changes WHERE service=? ORDER BY id DESC LIMIT 100",(id,))])

@router.post("")
def new(req:New,authorization:str|None=Header(None)):
    def op(c,actor):
        if req.id.startswith(SAMPLE): fail(422,"IDs that start with sample- are kept for sample data")
        add(c,req.id,req.name,req.address,req.host,0,req.group)
        return entry(find(c,req.id))
    return mutate(authorization,"owner","service-add",req,op)
@router.post("/{id}/change")
def change(id:str,req:Change,authorization:str|None=Header(None)):
    def op(c,actor):
        match(c,id,req.revision)
        c.execute("UPDATE services SET revision=revision+1,name=?,kind=?,address=?,host=? WHERE id=?",(req.name,req.group,req.address,req.host,id))
        return entry(find(c,id))
    return mutate(authorization,"owner",f"service-change:{id}",req,op)
@router.post("/{id}/retire")
def retire(id:str,req:Retire,authorization:str|None=Header(None)):
    def op(c,actor):
        if (match(c,id,req.revision)["retired"] is not None)==req.retired: fail(409,"Nothing to change")
        c.execute("UPDATE services SET revision=revision+1,retired=? WHERE id=?",(core.now() if req.retired else None,id))
        noticed(c)
        return entry(find(c,id))
    return mutate(authorization,"owner",f"service-retire:{id}",req,op)

@router.post("/report")
def report(req:Report,authorization:str|None=Header(None)):
    at = req.observed_at.timestamp()
    if at>core.now()+SLACK: fail(422,"The reading's time is in the future")
    with store() as c, acting(authenticate(c,authorization,"report")) as actor:
        return take(c,actor,req)

def take(c,actor,req,notice=True):
    """One reading, checked and stored inside a write. Atlas sends the readings on its own jobs through here too (upkeep.py).
    Those leave the notices to the next check, so jobs that stop together are told together."""
    at = req.observed_at.timestamp()
    if not req.simulated and setting("LIVE_STATUS")!="on": fail(403,"Live readings are switched off")
    s = find(c,req.service)
    if s["retired"] is not None: fail(409,"This service is retired")
    if bool(s["simulated"])!=req.simulated: fail(409,"Sample and real readings cannot share a history")
    payload = stringify(req.model_dump(mode="json"))
    old = c.execute("SELECT actor,request_id,payload,at,state,opens_total,errors_total FROM service_latest WHERE service=?",(req.service,)).fetchone()
    if old:
        # The owner may try a service out without keeping its real reporter away.
        if old[0] not in (actor,"owner") and not c.execute("SELECT 1 FROM identities WHERE name=? AND revoked=1",(old[0],)).fetchone(): fail(403,"Another reporter owns this service")
        if old[:2]==(actor,req.request_id):
            if old[2]!=payload: fail(409,"Request ID reused with different input")
            return dict(service=req.service,accepted=True)
        if at<=old[3]: fail(409,"A newer reading is already stored")
    before = old or (None,)*7
    record(c,req.service,at,req.state,grown(req.opens_total,before[5]),grown(req.errors_total,before[6]),req.memory_mb,req.storage_mb)
    # Silence is part of what happened, and is only known to have ended now.
    silent = old and at-old[3]>MAX_AGE
    if silent: changed(c,req.service,old[3]+MAX_AGE,"silent")
    if not old or silent or old[4]!=req.state: changed(c,req.service,at,req.state)
    # A total left out this time does not lose the last one known.
    c.execute("INSERT OR REPLACE INTO service_latest VALUES(?,?,?,?,?,?,?,?,?)",(req.service,actor,req.request_id,payload,at,req.state,
        before[5] if req.opens_total is None else req.opens_total,before[6] if req.errors_total is None else req.errors_total,req.reason))
    prune(c,req.service)
    # The check every 30 seconds does the rest, so services that come back together share one notice.
    if notice and (not old or silent or old[4]!=req.state): noticed(c)
    return dict(service=req.service,accepted=True)

# Made up. Each shows one thing the page must tell apart: fine, failed once, stopped now, gone silent and never heard from.
# An ID, a name, its group, times opened a day and what happened to it.
SAMPLES = (("sample-job-search","Sample Job Search","Apps",9,""),("sample-gigcheck","Sample GigCheck","Apps",4,"failed"),("sample-finance","Sample Finance","Apps",5,"stopped"),
    ("sample-network","Sample Network","House",2,"silent"),("sample-new","Sample new service","Agents",0,"new"))
@router.post("/sample")
def sample(req:Request,authorization:str|None=Header(None)):
    def op(c,actor):
        now = core.now()
        today = int(now//86400)
        for id,name,group,opens,story in SAMPLES:
            add(c,id,name,"https://example.com/"+id,"sample-computer",1,group)
            if story=="new": continue
            last = now-2*86400 if story=="silent" else now
            t,was = (now//SLOT-20*48)*SLOT,None
            while True:
                hour = int(t%86400//3600)
                down = story=="failed" and int(t//86400)==today-3 and hour in (13,14) or story=="stopped" and t>now-6*3600
                state = "stopped" if down else "running"
                record(c,id,t,state,0 if down else int(8<=hour<8+opens and t%3600==0),int(down and was!=state),None if down else 90+opens*10+hour%5,200+opens*20-(now-t)//86400)
                if state!=was: changed(c,id,t,state); was = state
                if t==last: break
                t = min(t+SLOT,last)
            c.execute("INSERT INTO service_latest VALUES(?,?,?,?,?,?,NULL,NULL,?)",(id,actor,req.request_id,"",last,was,"Ran out of memory" if story=="stopped" else None))
        noticed(c)
        return dict(added=[x[0] for x in SAMPLES])
    return mutate(authorization,"owner","service-sample",req,op)
@router.post("/sample/clear")
def clear(req:Request,authorization:str|None=Header(None)):
    """Only made-up services are ever deleted. A real one is retired, which keeps its history."""
    def op(c,actor):
        gone = [x for x, in c.execute("SELECT id FROM services WHERE simulated=1")]
        for id in gone:
            for table in ("service_latest","service_days","service_slots","service_changes"): c.execute(f"DELETE FROM {table} WHERE service=?",(id,))
            c.execute("DELETE FROM services WHERE id=?",(id,))
        noticed(c)
        return dict(removed=gone)
    return mutate(authorization,"owner","service-sample-clear",req,op)
