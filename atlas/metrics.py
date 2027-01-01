"""Host history: five-minute and hourly tallies of accepted status readings, for days, weeks and graphs. MON-01.

The store is bounded: one row per host per five minutes for two days, and one per hour for 400 days.
A time nothing reported is missing, not zero. Hours inside a planned shutdown are left out unless the host did report.
Days are UTC days.
"""
from datetime import datetime, timezone
import core
from core import add_columns

KEEP_HOURS = 400*24
SLOT,SLOTS = 300,2*288     # five-minute tallies, kept two days
# A range's name, the seconds in one point of its graphs and how many points it has.
RANGES = {"24h":(SLOT,288),"7d":(3600,168),"30d":(4*3600,180),"1y":(86400,365)}
# Error counts of a drive. Each only ever grows, so a higher one than a day ago is new trouble.
COUNTERS = ("transfer_errors","reallocated","uncorrectable","timeouts","dropouts")
HOST_PLAN = 24*3600   # how long a host's own shutdown message covers, as in alerts

def tables(c):
    c.execute("""CREATE TABLE IF NOT EXISTS metric_hours(source TEXT NOT NULL, hour INTEGER NOT NULL, cpu_sum REAL NOT NULL, cpu_n INTEGER NOT NULL,
        memory_sum REAL NOT NULL, memory_n INTEGER NOT NULL, disk_max REAL, down INTEGER NOT NULL, backup_failed INTEGER, PRIMARY KEY(source,hour))""")
    c.execute("CREATE TABLE IF NOT EXISTS planned_log(source TEXT NOT NULL, began REAL NOT NULL, until REAL NOT NULL, by TEXT NOT NULL)")
    add_columns(c,"metric_hours",simulated="INTEGER",cpu_max="REAL",memory_max="REAL",temp_sum="REAL",temp_n="INTEGER",temp_max="REAL",
        restarts="INTEGER",uptime="INTEGER",**{k:"INTEGER" for k in COUNTERS})
    c.execute("""CREATE TABLE IF NOT EXISTS metric_slots(source TEXT NOT NULL, slot INTEGER NOT NULL, cpu_sum REAL NOT NULL, cpu_n INTEGER NOT NULL, cpu_max REAL,
        memory_sum REAL NOT NULL, memory_n INTEGER NOT NULL, memory_max REAL, temp_sum REAL NOT NULL, temp_n INTEGER NOT NULL, temp_max REAL, disk_max REAL,
        down INTEGER NOT NULL, simulated INTEGER NOT NULL, PRIMARY KEY(source,slot))""")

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
    last = c.execute("SELECT uptime FROM metric_hours WHERE source=? AND uptime IS NOT NULL ORDER BY hour DESC LIMIT 1",(source,)).fetchone()
    up,drive = p.get("uptime_s"),p.get("drive") or {}
    values = dict(s=source,down=int(p["condition"]!="up"),failed=failed,sim=int(reading["simulated"]),disk=p["disk_pct"],uptime=up,
        restarts=int(up is not None and bool(last) and up<last[0]),**{k:drive.get(k) for k in COUNTERS})
    for name,key in (("cpu","cpu_pct"),("mem","memory_pct"),("temp","temp_c")):
        values.update({name:p.get(key) or 0,name+"_n":int(p.get(key) is not None),name+"_max":p.get(key)})
    def add(table,unit,number,columns):
        """One reading into its tally: sums add up, peaks and flags keep the larger, counts the smaller, and a missing one changes nothing."""
        names = ["source",unit,*(x for x,_,_ in columns)]
        same = []
        for column,_,how in columns:
            if how=="sum": same.append(f"{column}=coalesce({column},0)+excluded.{column}")
            elif how=="last": same.append(f"{column}=coalesce(excluded.{column},{column})")
            else: same.append(f"{column}={how}(coalesce({column},excluded.{column}),coalesce(excluded.{column},{column}))")
        c.execute(f"INSERT INTO {table}({','.join(names)}) VALUES(:s,:at,{','.join(':'+v for _,v,_ in columns)}) "
                  f"ON CONFLICT(source,{unit}) DO UPDATE SET {','.join(same)}",dict(values,at=number))
    both = (("cpu_sum","cpu","sum"),("cpu_n","cpu_n","sum"),("cpu_max","cpu_max","max"),("memory_sum","mem","sum"),("memory_n","mem_n","sum"),("memory_max","mem_max","max"),
            ("temp_sum","temp","sum"),("temp_n","temp_n","sum"),("temp_max","temp_max","max"),("disk_max","disk","max"),("down","down","max"),("simulated","sim","max"))
    # Of a drive's counts the hour keeps the lowest, so a rise within it shows.
    add("metric_hours","hour",hour,(*both,("backup_failed","failed","max"),("restarts","restarts","sum"),("uptime","uptime","last"),*((k,k,"min") for k in COUNTERS)))
    add("metric_slots","slot",int(now//SLOT),both)
    c.execute("DELETE FROM metric_hours WHERE hour<?",(hour-KEEP_HOURS,))
    c.execute("DELETE FROM metric_slots WHERE slot<=?",(int(now//SLOT)-SLOTS,))
    c.execute("DELETE FROM planned_log WHERE until<?",(now-KEEP_HOURS*3600,))

def rose(c,source,drive):
    """The drive's error counts that are higher now than anywhere in the day before."""
    if not drive: return []
    out = []
    for name in COUNTERS:
        if drive.get(name) is None: continue
        low, = c.execute(f"SELECT min({name}) FROM metric_hours WHERE source=? AND hour>?",(source,int(core.now()//3600)-24)).fetchone()
        if low is not None and drive[name]>low: out.append(name)
    return out

def history(c,source,name):
    """One host's graphs over one of RANGES: a point for each step, where a step nothing reported in has no figures."""
    step,count = RANGES[name]
    table,unit,size = ("metric_slots","slot",SLOT) if step==SLOT else ("metric_hours","hour",3600)
    now = core.now()
    last = int(now//step)
    first_step = last-count+1
    rows = {}
    for r in c.execute(f"""SELECT {unit}*{size}/{step},sum(cpu_sum),sum(cpu_n),max(cpu_max),sum(memory_sum),sum(memory_n),max(memory_max),sum(temp_sum),sum(temp_n),max(temp_max),
            max(disk_max),max(down) FROM {table} WHERE source=? AND {unit}>=? GROUP BY 1""",(source,first_step*step//size)):
        rows[r[0]] = r[1:]
    oldest, = c.execute(f"SELECT min({unit}) FROM {table} WHERE source=?",(source,)).fetchone()
    plans = c.execute("SELECT began,until FROM planned_log WHERE source=?",(source,)).fetchall()
    def mean(total,n): return round(total/n,1) if n else None
    points,expected,seen,gap,longest = [],0,0,0,0
    for n in range(first_step,last+1):
        r = rows.get(n)
        if r: cpu,cpu_n,cpu_max,mem,mem_n,mem_max,temp,temp_n,temp_max,disk,down = r
        points.append(dict(at=datetime.fromtimestamp(n*step,timezone.utc).isoformat(),
            cpu=r and mean(cpu,cpu_n),memory=r and mean(mem,mem_n),temp=r and mean(temp,temp_n),disk=r and disk,
            cpu_max=r and cpu_max,memory_max=r and mem_max,temp_max=r and temp_max) if r else dict(at=datetime.fromtimestamp(n*step,timezone.utc).isoformat(),
            cpu=None,memory=None,temp=None,disk=None,cpu_max=None,memory_max=None,temp_max=None))
        if oldest is None or (n+1)*step<=oldest*size: continue      # before the first reading nothing was expected
        # The step under way and a planned shutdown are not missing.
        if not r and (n==last or any(b<(n+1)*step and u>n*step for b,u in plans)): gap = 0; continue
        expected += 1
        if r and not down: seen += 1; gap = 0
        else: gap += 1; longest = max(longest,gap)
    restarts, = c.execute("SELECT coalesce(sum(restarts),0) FROM metric_hours WHERE source=? AND hour>=?",(source,first_step*step//3600)).fetchone()
    return dict(source=source,range=name,step=step,points=points,up_pct=1000*seen//expected/10 if expected else None,restarts=restarts,longest_gap_s=longest*step)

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
        since = (today-max(days,14))*24
        rows = {r[0]:dict(zip(NAMES,r)) for r in c.execute(f"SELECT {','.join(NAMES)} FROM metric_hours WHERE source=? AND hour>=?",(source,since))}
        plans = c.execute("SELECT began,until FROM planned_log WHERE source=?",(source,)).fetchall()
        first, = c.execute("SELECT min(hour) FROM metric_hours WHERE source=?",(source,)).fetchone()
        def period(back,length): return span(rows,plans,first,(today-back-length+1)*24,(today-back+1)*24)
        daily = [dict(date=datetime.fromtimestamp((today-n)*86400,timezone.utc).date().isoformat(),**period(n,1))
                 for n in range(days) if (today-n+1)*24>first]
        sample = c.execute("SELECT max(coalesce(simulated,1)) FROM metric_hours WHERE source=?",(source,)).fetchone()[0]
        out.append(dict(source=source,simulated=bool(sample),daily=daily,this_week=period(0,7),last_week=period(7,7)))
    return out
