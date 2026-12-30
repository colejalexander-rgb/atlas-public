"""Host history: hourly tallies of accepted status readings, summed into days and weeks.

The store is bounded: one row per host per hour, kept for five weeks. An hour nothing reported is
missing, not zero. Hours inside a planned shutdown are left out unless the host did report.
Days are UTC days.
"""
from datetime import datetime, timezone
import core
from core import add_columns

KEEP_HOURS = 35*24
HOST_PLAN = 24*3600   # how long a host's own shutdown message covers, as in alerts

def tables(c):
    c.execute("""CREATE TABLE IF NOT EXISTS metric_hours(source TEXT NOT NULL, hour INTEGER NOT NULL, cpu_sum REAL NOT NULL, cpu_n INTEGER NOT NULL,
        memory_sum REAL NOT NULL, memory_n INTEGER NOT NULL, disk_max REAL, down INTEGER NOT NULL, backup_failed INTEGER, PRIMARY KEY(source,hour))""")
    c.execute("CREATE TABLE IF NOT EXISTS planned_log(source TEXT NOT NULL, began REAL NOT NULL, until REAL NOT NULL, by TEXT NOT NULL)")
    add_columns(c,"metric_hours",simulated="INTEGER")

def planned(c,source,until,by="owner"):
    """Record a planned shutdown, or with no end time, close the ones this side opened."""
    now = core.now()
    if by=="host" and until is not None and c.execute("UPDATE planned_log SET until=? WHERE source=? AND by=? AND until>?",(until,source,by,now)).rowcount: return
    c.execute("UPDATE planned_log SET until=? WHERE source=? AND by=? AND until>?",(now,source,by,now))
    # One row a host an hour is all the history can show, however often a reporter changes its mind.
    if until is not None and not c.execute("UPDATE planned_log SET until=? WHERE source=? AND by=? AND began>=?",(until,source,by,now//3600*3600)).rowcount:
        c.execute("INSERT INTO planned_log VALUES(?,?,?,?)",(source,now,until,by))

def record(c,reading):
    """Add one healthy reading to its hour. Anything else is no measurement."""
    now,p = core.now(),reading["payload"]
    source,hour = reading["id"],int(now//3600)
    planned(c,source,now+HOST_PLAN if p["planned"] else None,"host")
    b = p.get("backup")
    failed = None if not b else int(b["result"]!="success")
    c.execute("""INSERT INTO metric_hours VALUES(:s,:h,:cpu,:cpu_n,:mem,:mem_n,:disk,:down,:failed,:sim)
        ON CONFLICT(source,hour) DO UPDATE SET cpu_sum=cpu_sum+:cpu,cpu_n=cpu_n+:cpu_n,memory_sum=memory_sum+:mem,memory_n=memory_n+:mem_n,
        disk_max=CASE WHEN :disk IS NULL THEN disk_max WHEN disk_max IS NULL THEN :disk ELSE max(disk_max,:disk) END,
        down=max(down,:down),backup_failed=CASE WHEN :failed IS NULL THEN backup_failed ELSE max(coalesce(backup_failed,0),:failed) END,
        simulated=max(coalesce(simulated,0),:sim)""",
        dict(s=source,h=hour,cpu=p["cpu_pct"] or 0,cpu_n=int(p["cpu_pct"] is not None),mem=p["memory_pct"] or 0,
             mem_n=int(p["memory_pct"] is not None),disk=p["disk_pct"],down=int(p["condition"]!="up"),failed=failed,sim=int(reading["simulated"])))
    c.execute("DELETE FROM metric_hours WHERE hour<?",(hour-KEEP_HOURS,))
    c.execute("DELETE FROM planned_log WHERE until<?",(now-KEEP_HOURS*3600,))

def span(rows,plans,first,start,end):
    """One period of hours [start,end), for one host."""
    now_hour = int(core.now()//3600)
    expected,seen = 0,[]
    for h in range(max(start,first),min(end,now_hour+1)):
        row = rows.get(h)
        if row: seen.append(row)
        # The hour still under way is only counted once something has arrived in it.
        elif h==now_hour or any(b<(h+1)*3600 and u>h*3600 for b,u in plans): continue
        expected += 1
    def mean(total,count):
        n = sum(r[count] for r in seen)
        return round(sum(r[total] for r in seen)/n,1) if n else None
    disks = [r["disk_max"] for r in seen if r["disk_max"] is not None]
    backups = [r["backup_failed"] for r in seen if r["backup_failed"] is not None]
    return dict(hours_expected=expected,hours_seen=len(seen),
                up_pct=round(100*sum(not r["down"] for r in seen)/expected) if seen else None,
                cpu_avg=mean("cpu_sum","cpu_n"),memory_avg=mean("memory_sum","memory_n"),
                disk_max=max(disks) if disks else None,backup_failed=bool(max(backups)) if backups else None)

NAMES = ("hour","cpu_sum","cpu_n","memory_sum","memory_n","disk_max","down","backup_failed")
def view(c,days=7):
    today = int(core.now()//86400)
    out = []
    for source, in c.execute("SELECT DISTINCT source FROM metric_hours ORDER BY source").fetchall():
        rows = {r[0]:dict(zip(NAMES,r)) for r in c.execute(f"SELECT {','.join(NAMES)} FROM metric_hours WHERE source=?",(source,))}
        plans = c.execute("SELECT began,until FROM planned_log WHERE source=?",(source,)).fetchall()
        first = min(rows)
        def period(back,length): return span(rows,plans,first,(today-back-length+1)*24,(today-back+1)*24)
        daily = [dict(date=datetime.fromtimestamp((today-n)*86400,timezone.utc).date().isoformat(),**period(n,1))
                 for n in range(days) if (today-n+1)*24>first]
        sample = c.execute("SELECT max(coalesce(simulated,1)) FROM metric_hours WHERE source=?",(source,)).fetchone()[0]
        out.append(dict(source=source,simulated=bool(sample),daily=daily,this_week=period(0,7),last_week=period(7,7)))
    return out
