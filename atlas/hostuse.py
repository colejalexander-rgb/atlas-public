"""What each service and container on a computer uses of its processor and memory. SERV-06.

linux/reporter.py sends the kernel's running totals. Atlas takes the difference between two readings, so a share is the
average over the whole time between them, and the rows with Everything else add up to the computer. A figure that cannot
be worked out is None, never zero.
"""
import json, re
from datetime import datetime, timezone
from pathlib import Path
import core

GAP = 5*60      # seconds. Two readings further apart than this say nothing about the time between
KEEP = {300:2*288, 3600:31*24, 86400:400}     # the seconds in a step, and how many steps are kept
REST = "rest"   # Everything else
MOST = 200      # names one computer's history takes in a day. Names that come and go cannot fill the database
NAMES = {"docker.service":"Docker","tailscaled.service":"Tailscale","user.slice":"Signed-in users","init.scope":"systemd itself",
         "atlas":"Atlas, with all its apps",REST:"Everything else"}
MOUNTS = Path("/proc/self/mountinfo")

def tables(c):
    c.execute("""CREATE TABLE IF NOT EXISTS metric_units(source TEXT NOT NULL, step INTEGER NOT NULL, n INTEGER NOT NULL, unit TEXT NOT NULL,
        cpu_sum REAL NOT NULL, cpu_n INTEGER NOT NULL, memory_sum REAL NOT NULL, memory_n INTEGER NOT NULL, PRIMARY KEY(source,step,n,unit))""")
    # The newest reading, worked out. at is that reading's own time, so rows of an older one are never shown as current.
    c.execute("CREATE TABLE IF NOT EXISTS metric_units_now(source TEXT PRIMARY KEY, at TEXT NOT NULL, rows TEXT NOT NULL)")

def own():
    """The ID of the container Atlas runs in, which the files Docker mounts into it name. None outside one."""
    try: found = re.search(r"/containers/([0-9a-f]{64})/",MOUNTS.read_text())
    except OSError: return None
    return found and found[1]

def key(unit,mine):
    """Where a unit's figures are counted. A container gets a new ID with each update, so it is not counted by that."""
    found = re.fullmatch(r"docker-([0-9a-f]{64})\.scope",unit["name"])
    if not found: return unit["name"]
    return "atlas" if found[1]==mine else "container:"+(unit.get("program") or "unknown")

def label(unit):
    if unit.startswith("container:"): return "Other container running "+unit[10:]
    return NAMES.get(unit) or unit.removesuffix(".service").removesuffix("@")

def rows(use,before,apart=None):
    """The rows of a reading, by the one before it. Memory needs no earlier reading. apart is the seconds between the two
    by the reporter's clock."""
    passed = before and use["at"]-before["at"]
    # Far less counted by the computer than went by means that it started again in between.
    fresh = bool(before) and 0<passed<=GAP and (apart is None or apart-passed<=30)
    def share(now,old):
        if not fresh or now is None or old is None: return None
        # A total below the last one means that it started over since, so all of it was used since then.
        return min(100.0,100*(now-old if now>=old else now)/(passed*1e6*use["cores"]))
    # A unit that was not there before, or has started again, has used all its total since. One whose total was not read
    # stays unknown.
    was = {(u["name"],u.get("run")):u["cpu_us"] for u in before["units"]} if fresh else {}
    found,mine = {},own()
    for u in use["units"]:
        row = found.setdefault(key(u,mine),dict(count=0,cpu=0.0,memory=0))
        row["count"] += 1
        for name,value in (("cpu",share(u["cpu_us"],was.get((u["name"],u.get("run")),0))),("memory",u["memory"])):
            row[name] = None if value is None or row[name] is None else row[name]+value
    total = dict(cpu=share(use["busy_us"],before["busy_us"]) if fresh else None,memory=use["memory_used"])
    rest = {k:None if total[k] is None else max(0,total[k]-sum(r[k] or 0 for r in found.values())) for k in total}
    return dict(units=found,rest=rest,total=total)

def record(c,source,at,use,before,apart=None):
    """Keep one healthy reading. before is what the reading before it held, or None."""
    now = rows(use,before,apart)
    c.execute("INSERT OR REPLACE INTO metric_units_now VALUES(?,?,?)",(source,at,json.dumps(now,separators=(",",":"))))
    # The table shows every name. History keeps so many a day, and counts the rest under Everything else.
    today = int(core.now()//86400)
    known = {n for n, in c.execute("SELECT unit FROM metric_units WHERE source=? AND step=86400 AND n=?",(source,today))}
    kept,rest = {},dict(now["rest"])
    for unit,row in now["units"].items():
        if unit in known or len(known)<MOST: known.add(unit); kept[unit] = row; continue
        for figure in ("cpu","memory"):
            if rest[figure] is not None: rest[figure] += row[figure] or 0
    for step,keep in KEEP.items():
        n = int(core.now()//step)
        for unit,row in (*kept.items(),(REST,rest)):
            c.execute("""INSERT INTO metric_units VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(source,step,n,unit) DO UPDATE SET cpu_sum=cpu_sum+excluded.cpu_sum,
                cpu_n=cpu_n+excluded.cpu_n,memory_sum=memory_sum+excluded.memory_sum,memory_n=memory_n+excluded.memory_n""",
                (source,step,n,unit,row["cpu"] or 0,int(row["cpu"] is not None),row["memory"] or 0,int(row["memory"] is not None)))
        c.execute("DELETE FROM metric_units WHERE source=? AND step=? AND n<=?",(source,step,n-keep))

def current(c,source,at):
    """The rows of the reading with this time, or None where it held no figures per service."""
    row = c.execute("SELECT rows FROM metric_units_now WHERE source=? AND at=?",(source,at)).fetchone()
    if not row: return None
    found = json.loads(row[0])
    listed = [dict(unit=k,name=label(k),count=v["count"],cpu=v["cpu"],memory=v["memory"]) for k,v in found["units"].items()]
    return dict(rows=listed,rest=dict(unit=REST,name=NAMES[REST],**found["rest"]),total=found["total"])

def ever(c,source): return bool(c.execute("SELECT 1 FROM metric_units_now WHERE source=?",(source,)).fetchone())
def forget(c,source):
    for table in ("metric_units","metric_units_now"): c.execute(f"DELETE FROM {table} WHERE source=?",(source,))

def history(c,source,unit,step,count):
    """A point for each step of the graph. A step nothing was read in has no figures. Memory is in MB."""
    kept = 300 if step==300 else 86400 if step==86400 else 3600
    last = int(core.now()//step)
    first = last-count+1
    found = {r[0]:r[1:] for r in c.execute("""SELECT n*?/?,sum(cpu_sum),sum(cpu_n),sum(memory_sum),sum(memory_n) FROM metric_units
        WHERE source=? AND step=? AND n>=? AND unit=? GROUP BY 1""",(kept,step,source,kept,first*step//kept,unit))}
    points = []
    for n in range(first,last+1):
        cpu,cpu_n,memory,memory_n = found.get(n,(0,0,0,0))
        points.append(dict(at=datetime.fromtimestamp(n*step,timezone.utc).isoformat(),cpu=round(cpu/cpu_n,2) if cpu_n else None,
            memory=round(memory/memory_n/1e6,1) if memory_n else None))
    return dict(source=source,unit=unit,step=step,points=points)
