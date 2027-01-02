"""Host status under the monitoring contract. Only a current, successful reading looks healthy.

The latest envelope is kept per source. The request ID is the contract's observation ID.
Readings write no audit rows, so a reporter that sends every minute cannot fill the database.
"""
import json
from datetime import datetime, timezone
from typing import Annotated, Literal
from fastapi import APIRouter, Header
from pydantic import Field, model_validator
import core
from settings import setting
from core import Request, Strict, authenticate, acting, fail, mutate, store, stringify

router = APIRouter(prefix="/v1/status")
MAX_SOURCES = 20
CLOCK_SLACK = 60
Name = Annotated[str,Field(min_length=1,max_length=64,pattern=r'^[A-Za-z0-9_.-]+$')]
Percent = Annotated[float,Field(ge=0,le=100)]

class Backup(Strict):
    result:Literal["success","error"]
    completed_at:core.When|None=None
    target_hours:float=Field(default=48,gt=0,le=24*60)
    restore_verified:bool=False
    restore_at:core.When|None=None
    sign_in_ends:core.When|None=None    # when the sign-in that the copies are sent with stops working
    sign_in_ended:bool=False            # copies have stopped for that reason
class Service(Strict):
    name:Name
    state:Literal["running","unhealthy","stopped","unknown"]
Count = Annotated[int,Field(ge=0,le=10**15)]
class Drive(Strict):
    """What the drive says of itself. No name or serial number of it is taken."""
    healthy:bool|None=None
    temp_c:float|None=Field(default=None,ge=-50,le=150)
    transfer_errors:Count|None=None
    reallocated:Count|None=None
    uncorrectable:Count|None=None
    timeouts:Count|None=None
    dropouts:Count|None=None   # kernel lines about trouble with the drive or its USB link, since the last start
class Unit(Strict):
    """A systemd unit's running total of processor time, in millionths of a second, and the bytes it holds without the file cache."""
    name:str = Field(min_length=1,max_length=200,pattern=r'^[A-Za-z0-9_.@:\\-]+$')
    run:Count|None=None     # a number that changes when the unit starts again
    cpu_us:Count|None=None
    memory:Count|None=None
    program:str|None=Field(default=None,max_length=32,pattern=r'^[A-Za-z0-9_.:+-]+$')   # of a container, what it mainly runs
    disk:Count|None=None    # bytes read from and written to the real drives since the unit started
    net:Count|None=None     # of a container with a network of its own, bytes received and sent
class Usage(Strict):
    at:float = Field(ge=0,le=10**10)      # the computer's seconds since it started, when the totals were read
    cores:int = Field(ge=1,le=4096)
    busy_us:Count|None=None
    memory_used:Count|None=None
    units:list[Unit] = Field(max_length=150)   # hostuse.MOST_SENT
    disk_total:Count|None=None   # the whole computer's, on its drives and through its network cards
    net_total:Count|None=None
class Payload(Strict):
    condition:Literal["up","down","unknown"]="unknown"
    planned:bool=False
    cpu_pct:Percent|None=None
    memory_pct:Percent|None=None
    disk_pct:Percent|None=None
    temp_c:float|None=Field(default=None,ge=-50,le=150)
    uptime_s:int|None=Field(default=None,ge=0)
    services:list[Service]=Field(default=[],max_length=30)
    drive:Drive|None=None
    power:Literal["mains","battery"]|None=None
    usage:Usage|None=None
    backup:Backup|None=None
    backup_off:bool=False   # the owner has chosen to run without backups for now
    reporter_old:bool=False # the copy of the reporter that sends this differs from the one in Atlas's folder
    @model_validator(mode="after")
    def one_answer(self):
        if self.backup and self.backup_off: raise ValueError("A host either has backups or has them off")
        return self
class Reading(Strict):
    id:Name
    kind:Literal["host"]
    simulated:bool=True
    mode:Literal["active","paused"]
    last_attempt:Literal["success","error","running"]
    last_attempt_at:core.When
    last_success_at:core.When|None=None
    max_age_minutes:float=Field(gt=0,le=24*60)
    payload:Payload=Payload()
class Report(Request):
    reading:Reading

def tables(c):
    c.execute("""CREATE TABLE IF NOT EXISTS readings(source TEXT PRIMARY KEY, actor TEXT NOT NULL,
        request_id TEXT NOT NULL, attempted REAL NOT NULL, envelope TEXT NOT NULL)""")

def epoch(text): return None if text is None else datetime.fromisoformat(text).timestamp()
def hours(text): return None if text is None else (core.now()-epoch(text))/3600

def classify(r):
    """The contract's feed state: healthy, stale, error, paused or unknown."""
    if r["mode"]=="paused": return "paused"
    if r["last_attempt"]=="error": return "error"
    last,attempt,now = epoch(r["last_success_at"]),epoch(r["last_attempt_at"]),core.now()
    if r["last_attempt"]!="success" or last is None or attempt<last or attempt>now+CLOCK_SLACK: return "unknown"
    return "stale" if now-last>r["max_age_minutes"]*60 else "healthy"

RESTORE_DAYS = 30
DRIVE_HOT = 65     # °C. Above what an SSD sees at work
BACKUP_MAX_HOURS = 48   # roadmap C7: a reporter may ask for less, never more
MEMORY_HIGH,MEMORY_CLEAR = 90,85   # average percent of the last half hour. An open alert stays until it is clearly lower
DISK_RISE,DISK_DAYS,DISK_HELD = 5,7,3   # points in a day before a pace means anything, how soon full at it is told, and what keeps that open
SIGN_IN_WARN_HOURS = 24 # a sign-in that is about to end is told this long before
def recent(at):
    """Whether a restore was tested lately. Without a date, or with one still to come, nobody can tell."""
    return at is not None and -CLOCK_SLACK/3600<=hours(at)<=RESTORE_DAYS*24
def backup(b,feed):
    age = b and hours(b["completed_at"])
    if age is not None and age<-CLOCK_SLACK/3600: age = None
    if feed!="healthy": state = feed
    elif not b: state = "unknown"
    elif b["result"]!="success" or b.get("sign_in_ended"): state = "error"
    elif age is None: state = "unknown"
    else: state = "stale" if age>min(b["target_hours"],BACKUP_MAX_HOURS) else "healthy"
    return dict(status=state,completed_at=b and b["completed_at"],age_hours=None if age is None else round(max(0,age),1),
                restore_verified=bool(b and b["restore_verified"] and recent(b["restore_at"])),restore_at=b and b["restore_at"],
                sign_in_ends=b and b.get("sign_in_ends"),sign_in_ended=bool(b and b.get("sign_in_ended")))

METRICS = ("cpu_pct","memory_pct","disk_pct","temp_c","uptime_s")
def show(r):
    feed,p = classify(r),r["payload"]
    ok = feed=="healthy"
    return dict(id=r["id"],simulated=r["simulated"],feed=feed,last_contact=r["last_success_at"],
                condition=p["condition"] if ok else "unknown",planned=ok and p["planned"],reporter_old=ok and bool(p.get("reporter_old")),
                **{k:p[k] if ok else None for k in METRICS},
                drive=p.get("drive") if ok else None,power=p.get("power") if ok else None,
                services=[dict(name=s["name"],state=s["state"] if ok else "unknown") for s in p["services"]],
                backup={**backup(p["backup"],feed),**({"status":"off"} if feed=="healthy" and p.get("backup_off") else {})})

def problems(s):
    """What needs attention for one source. An unread source has one line, not one per field."""
    name = s["id"]
    def alert(key,text,level="problem"): return dict(source=name,key=key,level=level,text=text)
    if s["feed"]=="paused": return []
    if s["feed"]!="healthy": return [alert("contact",f"No current reading from {name}","unknown")]
    if s["planned"]: return []
    out = []
    if s["condition"]=="down": return [alert("condition",f"{name} is down")]
    if s["condition"]=="unknown": out.append(alert("condition",f"{name} has not confirmed that it is up","unknown"))
    if s["reporter_old"]: out.append(alert("reporter",f"{name}: the program that sends this is an old copy. Copy linux/reporter.py to it again"))
    out += [alert("service:"+x["name"],f"{name}: {x['name']} is {x['state']}","unknown" if x["state"]=="unknown" else "problem")
            for x in s["services"] if x["state"]!="running"]
    if (s["disk_pct"] or 0)>=90: out.append(alert("disk",f"{name}: disk is {s['disk_pct']:.0f}% full"))
    elif filling(s): out.append(alert("disk-filling",f"{name}: the disk is filling fast. It is {s['disk_pct']:.0f}% full and at the past day's pace is full within a week"))
    if (s.get("memory_mean") or 0)>=MEMORY_HIGH: out.append(alert("memory",f"{name}: memory has been {MEMORY_HIGH}% full or more on average for half an hour"))
    if (s["temp_c"] or 0)>=90: out.append(alert("temperature",f"{name}: temperature is {s['temp_c']:.0f} °C"))
    d = s.get("drive") or {}
    if d.get("healthy") is False: out.append(alert("drive",f"{name}: the drive says it is failing"))
    if s.get("lost"): out.append(alert("drive-unread",f"{name}: the drive is no longer being read","unknown"))
    if s.get("rose"): out.append(alert("drive-errors",f"{name}: the drive's error count has risen"))
    if (d.get("temp_c") or 0)>DRIVE_HOT: out.append(alert("drive-temperature",f"{name}: the drive is at {d['temp_c']:.0f} °C"))
    if s.get("power")=="battery": out.append(alert("power",f"{name} is running on battery"))
    b = s["backup"]
    if b["status"]=="off": return out
    if b["sign_in_ended"]: out.append(alert("signin-ended",f"{name}: copies to Google Drive stopped when the Google sign-in ended, and none has arrived since. Sign in again if you have not"))
    elif b["sign_in_ends"] and (late := hours(b["sign_in_ends"]))>=-SIGN_IN_WARN_HOURS:
        when = "was due to end" if late>=0 else "ends within a day"
        out.append(alert("signin",f"{name}: the Google sign-in {when}. Sign in again, or copies to Google Drive stop"))
    if b["status"]!="healthy" and not b["sign_in_ended"]:
        failed = "the last backup failed"
        # A failure must not hide how old the newest good copy has become.
        if (b["age_hours"] or 0)>BACKUP_MAX_HOURS: failed += f" and the newest good copy is {b['age_hours']:.0f} hours old"
        out.append(alert("backup",f"{name}: "+{"stale":f"backup is {b['age_hours'] or 0:.0f} hours old","error":failed}.get(b["status"],"backup age is unknown")))
    if not b["restore_verified"]: out.append(alert("restore",f"{name}: a restore has not been tested"))
    return out

def filling(s):
    """Higher than six hours ago, and risen enough in the past day to be full within a week. One step up that holds is told once."""
    level,low,before = s.get("disk_level"),s.get("disk_low"),s.get("disk_before")
    if s["disk_pct"] is None or None in (level,low,before): return False
    rise = level-low
    return rise>=DISK_RISE and level>before and level+DISK_DAYS*rise>100

def unread(s,key):
    """Whether this reading says nothing about an open problem, so it must not be taken as fixed."""
    if s["condition"]=="down": return key not in ("condition","contact")
    # The ended sign-in is told in place of these, which are not thereby fixed. Without a backup reading nothing is known.
    if s["backup"]["sign_in_ended"] and key in ("signin","backup"): return True
    if key.startswith("signin") and s["backup"]["status"]=="unknown": return True
    if key=="memory": return s.get("memory_mean") is None or s["memory_mean"]>=MEMORY_CLEAR
    # Past 90% the disk is told as full in place of filling, which is not thereby over.
    # It stays open while the past day still shows a fair part of the rise, so that a pace near the line does not ring again and again.
    if key=="disk-filling": return s["disk_pct"] is None or s["disk_pct"]>=90 or None in (s.get("disk_level"),s.get("disk_low")) or s["disk_level"]-s["disk_low"]>=DISK_HELD
    d = s.get("drive") or {}
    unsaid = dict(disk=s["disk_pct"],temperature=s["temp_c"],power=s.get("power"),**{"drive":d.get("healthy"),"drive-errors":None if s.get("unsure") else d,"drive-temperature":d.get("temp_c")})
    return key in unsaid and unsaid[key] is None

def missing(s,key):
    """Whether an open problem is about a service that this current reading leaves out, which is not proof that it is fixed."""
    return s["feed"]=="healthy" and not s["planned"] and s["condition"]!="down" and key.startswith("service:") and key[8:] not in {x["name"] for x in s["services"]}

KNOWN = {"docker":"Docker","tailscale":"Tailscale","google-drive":"Google Drive"}      # as install/desktop_reporter.py calls them
def over(s,key):
    """How a problem that this reading shows as fixed is told. It says how things are now, so that it does not read as a new one."""
    # The name HOST.md gives the computer Atlas runs on. A sample one keeps its name, which is what tells that it is one.
    own = s["id"]=="desktop" and not s["simulated"]
    name = "Your PC" if own else s["id"]
    if key.startswith("service:"): return f"{KNOWN.get(key[8:],key[8:])} is running again" if own else f"{name}: {key[8:]} is running again"
    if key in ("backup","restore","signin","signin-ended") and s["backup"]["status"]=="off": return f"{name}: backups are switched off, so they are no longer checked"
    return {"contact":f"{name} is reporting again","condition":f"{name} is up again","disk":f"{name}: disk is below 90% full again","temperature":f"{name}: temperature is below 90 °C again",
            "memory":f"{name}: memory is no longer staying high","disk-filling":f"{name}: the disk is no longer filling fast",
            "drive":f"{name}: the drive says it is healthy again","drive-errors":f"{name}: the drive's error count has held for a day",
            "drive-temperature":f"{name}: the drive is no longer too hot","drive-unread":f"{name}: the drive is read again, or has not been for a day","power":f"{name} is on mains power again",
            "backup":f"{name}: backup is up to date again","restore":f"{name}: a restore has been tested",
            "reporter":f"{name}: the reporter is up to date again",
            "signin":f"{name}: the Google sign-in is no longer about to end","signin-ended":f"{name}: copies to Google Drive run again"}.get(key)

def left_out(c,sources):
    """Open service alerts that nothing checks now. The alert code decides when each one ends."""
    keys = c.execute("SELECT source,key FROM alerts ORDER BY source,key").fetchall()
    return [dict(source=s["id"],key=k,level="unknown",text=f"{s['id']}: {k[8:]} had an alert and is now missing from the readings. "
                 "This clears once it is seen running for 10 minutes, or after 24 hours missing if it was removed")
            for s in sources for name,k in keys if name==s["id"] and missing(s,k)]

def view(c,real=False):
    """The status. real leaves out sample hosts, resolvers and services, for a page without practice parts (PAGE-01 REAL-4)."""
    sources = [show(json.loads(x[0])) for x in c.execute("SELECT envelope FROM readings ORDER BY source")]
    import metrics, resolver, services
    for s in sources: s.update(metrics.drive_news(c,s["id"],s["drive"]),**metrics.pressure(c,s["id"]))
    made_up = set()
    if real:
        sources = [s for s in sources if not s["simulated"]]
        made_up = {"dns:"+n for n, in c.execute("SELECT name FROM resolvers WHERE simulated=1")}|{"service:"+i for i, in c.execute("SELECT id FROM services WHERE simulated=1")}
    alerts = [a for s in sources for a in problems(s)]+left_out(c,sources)+[a for source,_,found,_ in resolver.alerting(c) if source not in made_up for a in found]+services.attention(c,made_up)
    if any(a["level"]=="problem" for a in alerts): overall = "attention"
    elif not sources or alerts or any(s["feed"]!="healthy" for s in sources): overall = "unknown"
    else: overall = "ok"
    return dict(overall=overall,sources=sources,alerts=alerts)

def live(c):
    """Whether any reading Atlas holds came from a real device, so the page never calls it sample data."""
    # A service that was only listed has no reading yet. The report tables of the others hold nothing else.
    return any(not s["simulated"] for s in view(c)["sources"]) or c.execute("""SELECT
        EXISTS(SELECT 1 FROM resolvers WHERE simulated=0) OR EXISTS(SELECT 1 FROM receivers WHERE simulated=0) OR
        EXISTS(SELECT 1 FROM services s JOIN service_latest l ON l.service=s.id WHERE s.simulated=0 AND s.retired IS NULL)""").fetchone()[0]==1

def here(c,source):
    """Whether a source is the computer Atlas runs on: its reporter and Atlas then agree on when that started.
    None when there is no current reading to tell by."""
    import live
    row = c.execute("SELECT attempted,envelope FROM readings WHERE source=?",(source,)).fetchone()
    r,mine = row and json.loads(row[1]),live.booted()
    up = r and classify(r)=="healthy" and r["payload"].get("uptime_s")
    if mine is None or up is None or up is False: return None
    return abs(row[0]-up-mine)<=live.SAME_BOOT

@router.get("/history")
def history(source:str,range:str="24h",authorization:str|None=Header(None)):
    import live, metrics
    with store(False) as c:
        authenticate(c,authorization,"read")
        names = [*live.RANGES,*metrics.RANGES]
        if range not in names: fail(422,"Ranges are "+", ".join(names))
        if not c.execute("SELECT 1 FROM metric_hours WHERE source=? LIMIT 1",(source,)).fetchone(): fail(404,"No history for this source")
        if range in metrics.RANGES: return metrics.history(c,source,range)
        # Only this computer is read finely enough for the last minutes. Another one's figures are never passed off as its own.
        same = here(c,source)
        if not same: return dict(source=source,range=range,points=[],**({"unsure":True} if same is None else {"elsewhere":True}))
        return dict(live.recent(range),source=source,here=True)

@router.get("/units")
def units(authorization:str|None=Header(None)):
    """What each service uses, for the owner only: the names say what runs on the computer. SERV-06."""
    import hostuse, sections
    with store(False) as c:
        authenticate(c,authorization,"owner")
        out = []
        for source,envelope in c.execute("SELECT source,envelope FROM readings ORDER BY source").fetchall():
            r = json.loads(envelope)
            if r["simulated"] and not sections.practice(): continue     # PAGE-01 REAL-4
            # A computer that never sent figures is listed only where it is the one Atlas runs on, to say what is missing.
            if not (r["payload"].get("usage") or hostuse.ever(c,source) or here(c,source)): continue
            found = hostuse.current(c,source,r["last_attempt_at"]) if classify(r)=="healthy" else None
            state = "ok" if found else "stale" if classify(r)!="healthy" else "unsent"
            out.append(dict(source=source,simulated=r["simulated"],state=state,**(found or {})))
        return dict(computers=out)

@router.get("/units/history")
def unit_history(source:str,unit:str,range:str="24h",authorization:str|None=Header(None)):
    import hostuse, metrics
    with store(False) as c:
        authenticate(c,authorization,"owner")
        if range not in metrics.RANGES: fail(422,"Ranges are "+", ".join(metrics.RANGES))
        return dict(hostuse.history(c,source,unit,*metrics.RANGES[range]),range=range)

@router.post("/report")
def report(req:Report,authorization:str|None=Header(None)):
    r = req.reading
    attempted = r.last_attempt_at.timestamp()
    if attempted>core.now()+CLOCK_SLACK or (r.last_success_at and r.last_success_at>r.last_attempt_at):
        fail(422,"The reading's times are in the future or out of order")
    with store() as c, acting(authenticate(c,authorization,"report")) as actor:
        if not r.simulated and setting("LIVE_STATUS")!="on": fail(403,"Live readings are switched off")
        envelope = stringify(r.model_dump(mode="json"))
        old = c.execute("SELECT actor,request_id,attempted,envelope FROM readings WHERE source=?",(r.id,)).fetchone()
        if old:
            if old[0]!=actor and not c.execute("SELECT 1 FROM identities WHERE name=? AND revoked=1",(old[0],)).fetchone():
                fail(403,"Another reporter owns this source")
            if old[1]==req.request_id and old[0]==actor:
                if old[3]!=envelope: fail(409,"Request ID reused with different input")
                return dict(id=r.id,accepted=True)
            if attempted<=old[2]: fail(409,"A newer reading is already stored")
        elif c.execute("SELECT count(*) FROM readings").fetchone()[0]>=MAX_SOURCES: fail(409,"Too many sources")
        # The sample computer had another name until 30 December 2026. Nothing else would ever clear the old one.
        if r.simulated and r.id=="sample-computer": c.execute("DELETE FROM readings WHERE source='sample-laptop' AND json_extract(envelope,'$.simulated')=1")
        c.execute("INSERT OR REPLACE INTO readings VALUES(?,?,?,?,?)",(r.id,actor,req.request_id,attempted,envelope))
        import alerts, hostuse, metrics
        said = r.model_dump(mode="json")
        if classify(said)=="healthy":
            metrics.record(c,said)
            if said["payload"]["usage"]:
                was = old and json.loads(old[3])["payload"].get("usage")
                hostuse.record(c,r.id,said["last_attempt_at"],said["payload"]["usage"],was,old and attempted-old[2])
        alerts.check(c)
        return dict(id=r.id,accepted=True)

@router.post("/{source}/remove")
def remove(source:str,req:Request,authorization:str|None=Header(None)):
    def op(c,actor):
        if not c.execute("DELETE FROM readings WHERE source=?",(source,)).rowcount: fail(404,"Unknown source")
        import alerts, hostuse
        hostuse.forget(c,source)
        alerts.check(c)   # now, or a report before the next check would keep the old alerts open
        return dict(id=source,removed=True)
    return mutate(authorization,"owner",f"status-remove:{source}",req,op)

@router.get("")
def status(authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"read")
        return dict(view(c),checked_at=datetime.fromtimestamp(core.now(),timezone.utc).isoformat())
