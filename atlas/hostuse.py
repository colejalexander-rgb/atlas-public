"""What each service and container on a computer uses of its processor, memory, disk and network. SERV-06.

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
FIGURES = ("cpu","memory","disk","net")
# Rows of disk or network can pass the computer's figure: readings are a moment apart, and containers also count what they send
# within the computer. Above it by more than this, what is left for the others is unknown, never zero.
OVER,SLACK = 1.05,100     # times the total, and bytes a second
MOST_SENT = 150          # units in one reading. linux/reporter.py leaves out the smallest beyond this
REST = "rest"   # Everything else
MOST = 200      # names one computer's history takes in a day. Names that come and go cannot fill the database
NAMES = {"docker.service":"Docker","tailscaled.service":"Tailscale","user.slice":"Signed-in users","init.scope":"systemd itself",
         "atlas":"Atlas, with all its apps",REST:"Everything else"}
MOUNTS = Path("/proc/self/mountinfo")

def tables(c):
    c.execute("""CREATE TABLE IF NOT EXISTS metric_units(source TEXT NOT NULL, step INTEGER NOT NULL, n INTEGER NOT NULL, unit TEXT NOT NULL,
        cpu_sum REAL NOT NULL, cpu_n INTEGER NOT NULL, memory_sum REAL NOT NULL, memory_n INTEGER NOT NULL, PRIMARY KEY(source,step,n,unit))""")
    # Disk and network, in bytes a second. A table of their own, so that an older Atlas can still write the one above.
    c.execute("""CREATE TABLE IF NOT EXISTS metric_unit_flows(source TEXT NOT NULL, step INTEGER NOT NULL, n INTEGER NOT NULL, unit TEXT NOT NULL,
        disk_sum REAL NOT NULL, disk_n INTEGER NOT NULL, net_sum REAL NOT NULL, net_n INTEGER NOT NULL, PRIMARY KEY(source,step,n,unit))""")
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
    def since(counter):
        return {(u["name"],u.get("run")):u.get(counter) for u in before["units"]} if fresh else {}
    def rate(now,old):
        # Bytes a second. A lower total means that something counted before is gone, so it says nothing.
        return (now-old)/passed if fresh and now is not None and old is not None and now>=old else None
    was,disk,net = since("cpu_us"),since("disk"),since("net")
    # After a full reading, a unit that was not in it may only have been left out, so what it used is unknown.
    new = None if fresh and len(before["units"])>=MOST_SENT else 0
    total = dict(cpu=share(use["busy_us"],before["busy_us"]) if fresh else None,memory=use["memory_used"],
        disk=rate(use.get("disk_total"),before.get("disk_total")) if fresh else None,
        net=rate(use.get("net_total"),before.get("net_total")) if fresh else None)
    found,mine = {},own()
    for u in use["units"]:
        row,unit = found.setdefault(key(u,mine),dict(count=0,cpu=0.0,memory=0,disk=0.0,net=0.0)),(u["name"],u.get("run"))
        row["count"] += 1
        moved = rate(u.get("disk"),disk.get(unit,new))
        if moved is not None and total["disk"] is not None: moved = min(moved,total["disk"])
        for name,value in (("cpu",share(u["cpu_us"],was.get(unit,new))),("memory",u["memory"]),("disk",moved),("net",rate(u.get("net"),net.get(unit,new)))):
            row[name] = None if value is None or row[name] is None else row[name]+value
    rest = {}
    for k in FIGURES:
        parts = sum(r[k] or 0 for r in found.values())
        over = k in ("disk","net") and total[k] is not None and parts>total[k]*OVER+SLACK
        rest[k] = None if total[k] is None or over else max(0,total[k]-parts)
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
        for figure in FIGURES:
            if rest[figure] is not None: rest[figure] += row[figure] or 0
    for step,keep in KEEP.items():
        n = int(core.now()//step)
        for unit,row in (*kept.items(),(REST,rest)):
            c.execute("""INSERT INTO metric_units VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(source,step,n,unit) DO UPDATE SET cpu_sum=cpu_sum+excluded.cpu_sum,
                cpu_n=cpu_n+excluded.cpu_n,memory_sum=memory_sum+excluded.memory_sum,memory_n=memory_n+excluded.memory_n""",
                (source,step,n,unit,row["cpu"] or 0,int(row["cpu"] is not None),row["memory"] or 0,int(row["memory"] is not None)))
            if row["disk"] is None and row["net"] is None: continue
            c.execute("""INSERT INTO metric_unit_flows VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(source,step,n,unit) DO UPDATE SET disk_sum=disk_sum+excluded.disk_sum,
                disk_n=disk_n+excluded.disk_n,net_sum=net_sum+excluded.net_sum,net_n=net_n+excluded.net_n""",
                (source,step,n,unit,row["disk"] or 0,int(row["disk"] is not None),row["net"] or 0,int(row["net"] is not None)))
        for table in ("metric_units","metric_unit_flows"): c.execute(f"DELETE FROM {table} WHERE source=? AND step=? AND n<=?",(source,step,n-keep))

def current(c,source,at):
    """The rows of the reading with this time, or None where it held no figures per service."""
    row = c.execute("SELECT rows FROM metric_units_now WHERE source=? AND at=?",(source,at)).fetchone()
    if not row: return None
    found = json.loads(row[0])
    # A reading kept by an Atlas from before disk and network holds neither.
    figures = lambda v:{k:v.get(k) for k in FIGURES}
    listed = [dict(unit=k,name=label(k),count=v["count"],**figures(v)) for k,v in found["units"].items()]
    return dict(rows=listed,rest=dict(unit=REST,name=NAMES[REST],**figures(found["rest"])),total=figures(found["total"]))

def ever(c,source): return bool(c.execute("SELECT 1 FROM metric_units_now WHERE source=?",(source,)).fetchone())
def forget(c,source):
    for table in ("metric_units","metric_unit_flows","metric_units_now"): c.execute(f"DELETE FROM {table} WHERE source=?",(source,))

def history(c,source,unit,step,count):
    """A point for each step of the graph. A step nothing was read in has no figures. Memory is in MB, disk and network in
    bytes a second."""
    kept = 300 if step==300 else 86400 if step==86400 else 3600
    last = int(core.now()//step)
    first = last-count+1
    found = {r[0]:r[1:] for r in c.execute("""SELECT n*?/?,sum(cpu_sum),sum(cpu_n),sum(memory_sum),sum(memory_n) FROM metric_units
        WHERE source=? AND step=? AND n>=? AND unit=? GROUP BY 1""",(kept,step,source,kept,first*step//kept,unit))}
    flows = {r[0]:r[1:] for r in c.execute("""SELECT n*?/?,sum(disk_sum),sum(disk_n),sum(net_sum),sum(net_n) FROM metric_unit_flows
        WHERE source=? AND step=? AND n>=? AND unit=? GROUP BY 1""",(kept,step,source,kept,first*step//kept,unit))}
    points = []
    for n in range(first,last+1):
        cpu,cpu_n,memory,memory_n = found.get(n,(0,0,0,0))
        points.append(dict(at=datetime.fromtimestamp(n*step,timezone.utc).isoformat(),cpu=round(cpu/cpu_n,2) if cpu_n else None,
            memory=round(memory/memory_n/1e6,1) if memory_n else None))
        disk,disk_n,net,net_n = flows.get(n,(0,0,0,0))
        points[-1].update(disk=round(disk/disk_n) if disk_n else None,net=round(net/net_n) if net_n else None)
    return dict(source=source,unit=unit,step=step,points=points)
