"""The home DNS page: a Pi-hole's health and counts, NextDNS's counts, and changes that are only ever simulated.

Readings come from linux/dns_reporter.py, which holds the Pi-hole password, and install/nextdns_reporter.py, which holds the
NextDNS key; Atlas never does. Nothing here contacts either. A pause or a list change is recorded as asked for and goes through
the same scopes, approvals, revision check and stop switch as other actions.
"""
from datetime import datetime, timezone
from typing import Literal
from fastapi import APIRouter, Header
from pydantic import Field
import controls, core
from settings import setting
from core import Request, Rev, acting, add_columns, authenticate, fail, mutate, store

router = APIRouter(prefix="/v1/dns")
MAX_AGE = 5*60
COUNTS_AGE = 3*3600   # NextDNS works without its reader, which only counts, once an hour
RESUMES = 2*60   # after a pause runs out, the next reading has this long to say whether blocking came back
RESOLVERS = 5
RULES = 200
KEEP_DAYS = 35
LONGEST = 60   # minutes blocking may be paused
NAME = r'^[A-Za-z0-9_.-]{1,32}$'
DOMAIN = r'^([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{0,61}[a-z0-9]$'
COUNTS = ("queries_total","queries_blocked","domains_blocked","clients_active","queries_month")

def tables(c):
    c.execute("""CREATE TABLE IF NOT EXISTS resolvers(name TEXT PRIMARY KEY, actor TEXT NOT NULL, at REAL NOT NULL, simulated INTEGER NOT NULL,
        answering INTEGER NOT NULL, api_ok INTEGER NOT NULL, blocking TEXT NOT NULL, timer REAL,
        queries_total INTEGER, queries_blocked INTEGER, domains_blocked INTEGER, clients_active INTEGER)""")
    add_columns(c,"resolvers",kind="TEXT NOT NULL DEFAULT 'pihole'",queries_month="INTEGER")
    c.execute("CREATE TABLE IF NOT EXISTS dns_control(id INTEGER PRIMARY KEY, revision INTEGER NOT NULL, paused_until REAL)")
    c.execute("INSERT OR IGNORE INTO dns_control VALUES(1,1,NULL)")
    # One row a day. Sample and real days are apart, so a name can go from one to the other without mixing them.
    c.execute("""CREATE TABLE IF NOT EXISTS dns_days(resolver TEXT NOT NULL, day INTEGER NOT NULL, simulated INTEGER NOT NULL, checks INTEGER NOT NULL,
        answered INTEGER NOT NULL, queries_total INTEGER, queries_blocked INTEGER, clients_active INTEGER, PRIMARY KEY(resolver,day,simulated))""")
    c.execute("CREATE TABLE IF NOT EXISTS dns_rules(domain TEXT PRIMARY KEY, list TEXT NOT NULL, by TEXT NOT NULL, at REAL NOT NULL)")

Count = Field(default=None,ge=0,le=10**12)
class Report(Request):
    resolver:str=Field(pattern=NAME)
    kind:Literal["pihole","nextdns"]="pihole"
    simulated:bool=True
    answering:bool
    api_ok:bool
    blocking:Literal["enabled","disabled","failed","unknown"]="unknown"
    timer:float|None=Field(default=None,ge=0,le=10**7)
    queries_total:int|None=Count
    queries_blocked:int|None=Count
    domains_blocked:int|None=Count
    clients_active:int|None=Count
    queries_month:int|None=Count   # since the first of the month, UTC. NextDNS only

def share(part,whole): return round(100*part/whole,1) if whole and part is not None and part<=whole else None
def record(c,req):
    """Add one check to its UTC day. Pi-hole counts the 24 hours before a reading, so the day keeps the last known counts, both of one reading, and never a sum."""
    day = int(core.now()//86400)
    c.execute("""INSERT INTO dns_days VALUES(:r,:d,:s,1,:up,:total,:blocked,:clients) ON CONFLICT(resolver,day,simulated) DO UPDATE SET
        checks=checks+1,answered=answered+:up,
        queries_total=CASE WHEN :total IS NULL THEN queries_total ELSE :total END,queries_blocked=CASE WHEN :total IS NULL THEN queries_blocked ELSE :blocked END,
        clients_active=CASE WHEN :ok THEN :clients ELSE clients_active END""",
        dict(r=req.resolver,d=day,s=req.simulated,up=req.answering,ok=req.api_ok,**{k:v if req.api_ok else None for k,v in
             dict(total=req.queries_total,blocked=req.queries_blocked,clients=req.clients_active).items()}))
    c.execute("DELETE FROM dns_days WHERE day<=?",(day-KEEP_DAYS,))
def days(c,name,simulated):
    """Newest first. A day without a reading is listed too: a gap is part of the history."""
    rows = {r[0]:r[1:] for r in c.execute("SELECT day,checks,answered,queries_total,queries_blocked,clients_active FROM dns_days WHERE resolver=? AND simulated=?",(name,simulated))}
    today,out = int(core.now()//86400),[]
    for d in range(today,max(min(rows,default=today+1),today-KEEP_DAYS+1)-1,-1):
        checks,answered,total,blocked,clients = rows.get(d,(0,0,None,None,None))
        # Rounded down, so a failure never reads as 100%.
        out.append(dict(date=iso(d*86400)[:10],checks=checks,answered_pct=1000*answered//checks/10 if checks else None,
            queries_total=total,queries_blocked=blocked,blocked_pct=share(blocked,total),clients_active=clients))
    return out

def iso(t): return None if t is None else datetime.fromtimestamp(t,timezone.utc).isoformat()
def readings(c,history=False):
    """Each resolver as it may be shown. Anything from an old or failed reading is unknown, not zero."""
    out = []
    names = ("name","kind","actor","at","simulated","answering","api_ok","blocking","timer",*COUNTS)
    for row in c.execute(f"SELECT {','.join(names)} FROM resolvers ORDER BY name"):
        r = dict(zip(names,row))
        fresh = 0<=core.now()-r["at"]<=(COUNTS_AGE if r["kind"]=="nextdns" else MAX_AGE)
        api = fresh and r["api_ok"]
        left = None if not api or r["timer"] is None else r["timer"]-(core.now()-r["at"])
        blocking = r["blocking"] if api else "unknown"
        ended = None
        if left is not None and left<=0:   # The timer ran out since the reading.
            if r["timer"]: ended = -left
            blocking,left = "unknown",None
        counts = {k:r[k] if api else None for k in COUNTS}
        total,blocked = counts["queries_total"],counts["queries_blocked"]
        out.append(dict(name=r["name"],kind=r["kind"],simulated=bool(r["simulated"]),heard_at=iso(r["at"]),fresh=fresh,
            state="unknown" if not fresh else "answering" if r["answering"] else "not answering",
            api="unknown" if not fresh else "ok" if r["api_ok"] else "error",
            blocking=blocking,timer_seconds=left,pause_ended_seconds=ended,
            blocked_pct=share(blocked,total),**counts,**(dict(days=days(c,r["name"],r["simulated"])) if history else {})))
    return out

def alerting(c):
    """For the alert and status code: (source, feed, problems, unread). Source names cannot collide with hosts.
    `unread` names the problems this reading could not check, so an open one stays open."""
    out = []
    # A reader whose sign-in was revoked is switched off (MON-02).
    off = {n for n, in c.execute("SELECT r.name FROM resolvers r JOIN identities i ON i.name=r.actor AND i.revoked=1 WHERE r.kind='nextdns'")}
    for r in readings(c):
        if r["name"] in off: continue
        source = "dns:"+r["name"]
        def alert(key,text,level="problem",**more): return dict(source=source,key=key,level=level,text=text,**more)
        found = []
        if r["kind"]=="nextdns":      # Lookups at home do not depend on its reader. Only the counts do, so nothing else of it rings
            # It runs once an hour. A missed turn after a start, and one failed read, must pass before anything rings.
            if not r["fresh"]: found.append(alert("contact",f"{r['name']}: the lookup counts are no longer being read","unknown",grace=75*60))
            elif r["api"]=="error": found.append(alert("api",f"{r['name']}: the lookup counts cannot be read","unknown",grace=COUNTS_AGE))
        elif not r["fresh"]: found.append(alert("contact",f"No current DNS reading from {r['name']}","unknown"))
        elif r["state"]=="not answering": found.append(alert("answer",f"DNS on {r['name']} is not answering. Devices using it cannot look up addresses"))
        else:
            if r["api"]=="error": found.append(alert("api",f"{r['name']}: Pi-hole's figures cannot be read","unknown"))
            if r["blocking"]=="failed": found.append(alert("blocking",f"{r['name']}: blocking has failed"))
            # A timed pause ends by itself. Off with no timer stays off until someone notices.
            if r["blocking"]=="disabled" and r["timer_seconds"] is None: found.append(alert("blocking",f"{r['name']}: blocking is switched off"))
            # Between a pause running out and the next reading, unknown is expected and is not worth an alert.
            if r["api"]=="ok" and r["blocking"]=="unknown" and (r["pause_ended_seconds"] is None or r["pause_ended_seconds"]>RESUMES):
                found.append(alert("blocking",f"{r['name']}: whether blocking is on is not known","unknown"))
        unread = set()
        if r["state"]=="not answering": unread |= {"api","blocking"}
        if r["blocking"]=="unknown" and r["kind"]!="nextdns": unread.add("blocking")
        out.append((source,"healthy" if r["fresh"] else "stale",found,unread))
    return out
def over(c,name,key):
    """How a problem that is fixed is told, like monitor.over."""
    # A pause with a timer ends the alert too, and blocking is not back yet then.
    row = c.execute("SELECT blocking,kind FROM resolvers WHERE name=?",(name,)).fetchone()
    if row and row[1]=="nextdns": return {"contact":f"{name}: the lookup counts are read again","api":f"{name}: the lookup counts can be read again"}.get(key)
    paused = bool(row) and row[0]=="disabled"
    return {"contact":f"DNS on {name} is reporting again","answer":f"DNS on {name} is answering again","api":f"{name}: Pi-hole's figures can be read again",
            "blocking":f"{name}: blocking is paused and comes back by itself" if paused else f"{name}: blocking is on again"}.get(key)

def view(c,owner=False):
    """How much is looked up and blocked can show when people are home, so only the owner gets the figures."""
    shown = readings(c,owner)
    if not owner:
        for r in shown:
            for k in (*COUNTS,"blocked_pct"): del r[k]
    revision,until = c.execute("SELECT revision,paused_until FROM dns_control WHERE id=1").fetchone()
    return dict(resolvers=shown,simulated_changes=dict(revision=revision,paused_until=iso(until) if until and until>core.now() else None,
        rules=[dict(domain=d,list=l,by=b,at=iso(a)) for d,l,b,a in c.execute("SELECT domain,list,by,at FROM dns_rules ORDER BY domain")]))

@router.post("/report")
def report(req:Report,authorization:str|None=Header(None)):
    with store() as c, acting(authenticate(c,authorization,"report")) as actor:
        if not req.simulated and setting("LIVE_STATUS")!="on": fail(403,"Live readings are switched off")
        old = c.execute("SELECT actor,kind FROM resolvers WHERE name=?",(req.resolver,)).fetchone()
        if old:
            if old[0]!=actor and not c.execute("SELECT 1 FROM identities WHERE name=? AND revoked=1",(old[0],)).fetchone(): fail(403,"Another reporter owns this resolver")
            if old[1]!=req.kind: fail(409,"This name belongs to another kind of resolver")
        elif c.execute("SELECT count(*) FROM resolvers").fetchone()[0]>=RESOLVERS: fail(409,"Too many resolvers")
        c.execute(f"INSERT OR REPLACE INTO resolvers(name,kind,actor,at,simulated,answering,api_ok,blocking,timer,{','.join(COUNTS)}) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (req.resolver,req.kind,actor,core.now(),req.simulated,req.answering,req.api_ok,req.blocking,req.timer,*(getattr(req,k) for k in COUNTS)))
        record(c,req)
        import alerts
        alerts.check(c)
        return dict(accepted=True)

class Forget(Request):
    resolver:str=Field(pattern=NAME)
@router.post("/forget")
def forget(req:Forget,authorization:str|None=Header(None)):
    def op(c,actor):
        # A restored copy has the days without the resolver, so either one is enough to forget.
        gone = [c.execute(f"DELETE FROM {t} WHERE {k}=?",(req.resolver,)).rowcount for t,k in (("resolvers","name"),("dns_days","resolver"))]
        if not any(gone): fail(404,"Unknown resolver")
        import alerts
        alerts.check(c)
        return dict(forgotten=req.resolver)
    return mutate(authorization,"owner","dns-forget",req,op)

class Wanted(Rev):
    action:Literal["pause","resume","allow","deny","remove"]
    minutes:int|None=Field(default=None,ge=1,le=LONGEST)
    domain:str|None=Field(default=None,max_length=253,pattern=DOMAIN)
    approval:str|None=Field(default=None,max_length=64)

def target(req):
    """Exactly what is being asked for, so an approval cannot be spent on anything else."""
    if req.action=="pause":
        if req.minutes is None or req.domain: fail(422,"A pause needs its minutes and nothing else")
        return f"{req.minutes} minutes"
    if req.action=="resume":
        if req.minutes or req.domain: fail(422,"Resume takes no other value")
        return "blocking"
    if not req.domain or req.minutes: fail(422,"A list change needs one domain and nothing else")
    return req.domain
def current(c,revision):
    if c.execute("SELECT revision FROM dns_control WHERE id=1").fetchone()[0]!=revision: fail(409,"The DNS settings changed. Refresh first")

@router.post("/ask")
def ask(req:Wanted,authorization:str|None=Header(None)):
    wanted = target(req)
    if req.action=="resume": fail(422,"Resuming blocking needs no approval")
    def op(c,actor):
        current(c,req.revision)
        return controls.request(c,actor,"dns-"+req.action,wanted,req.revision)
    return mutate(authorization,"home","dns-ask",req,op)

@router.post("/change")
def change(req:Wanted,authorization:str|None=Header(None)):
    wanted = target(req)
    def op(c,actor):
        current(c,req.revision)
        # Turning blocking back on is safe. Everything that lets more through, or changes a list, is the owner's.
        if actor!="owner" and req.action!="resume":
            if not req.approval: fail(403,"Owner approval required")
            controls.use(c,actor,req.approval,"dns-"+req.action,wanted,req.revision)
        if req.action=="pause": c.execute("UPDATE dns_control SET paused_until=? WHERE id=1",(core.now()+req.minutes*60,))
        elif req.action=="resume": c.execute("UPDATE dns_control SET paused_until=NULL WHERE id=1")
        elif req.action=="remove":
            if not c.execute("DELETE FROM dns_rules WHERE domain=?",(req.domain,)).rowcount: fail(404,"That domain is on no list")
        else:
            if not c.execute("SELECT 1 FROM dns_rules WHERE domain=?",(req.domain,)).fetchone() and c.execute("SELECT count(*) FROM dns_rules").fetchone()[0]>=RULES: fail(409,"Too many list entries")
            c.execute("INSERT OR REPLACE INTO dns_rules VALUES(?,?,?,?)",(req.domain,req.action,actor,core.now()))
        c.execute("UPDATE dns_control SET revision=revision+1 WHERE id=1")
        return dict(action=req.action,target=wanted,revision=req.revision+1,simulated=True)
    return mutate(authorization,"home","dns-change",req,op)

@router.get("")
def dns(authorization:str|None=Header(None)):
    with store(False) as c:
        return view(c,authenticate(c,authorization,"read")=="owner")
