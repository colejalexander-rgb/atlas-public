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
RANGES = {"12h":(SLOT,144),"24h":(SLOT,288),"7d":(3600,168),"30d":(4*3600,180),"1y":(86400,365)}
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

def drive_news(c,source,drive):
    """What the past day says of this reading: the counts that have risen, whether a count read then is missing now,
    and whether the drive itself, which was read then, no longer is."""
    had = c.execute(f"SELECT {','.join(f'min({k})' for k in COUNTERS)} FROM metric_hours WHERE source=? AND hour>?",(source,int(core.now()//3600)-24)).fetchone()
    now = drive or {}
    rose = [k for k,low in zip(COUNTERS,had) if low is not None and now.get(k) is not None and now[k]>low]
    unsure = not drive or any(low is not None and now.get(k) is None for k,low in zip(COUNTERS,had))
    # Kernel trouble lines are read apart from the drive, so they do not show that the drive still answers.
    lost = any(low is not None for k,low in zip(COUNTERS,had) if k!="dropouts") and not any(now.get(k) is not None for k in COUNTERS if k!="dropouts")
    return dict(rose=rose,unsure=unsure,lost=lost)

SUSTAINED = 30*60     # memory counts as high only by its average over this long, so one busy moment says nothing
def pressure(c,source):
    """What the past says of memory and disk (MON-02). The average memory of the last half hour. Of the disk, what it has
    held at least through the last hour, the lowest of the past day, and the lowest it was more than six hours ago. Each is
    None where too little was read to tell."""
    now = core.now()
    slot,hour = int(now//SLOT),int(now//3600)
    n,total,count = c.execute("SELECT count(*),sum(memory_sum),sum(memory_n) FROM metric_slots WHERE source=? AND slot>=? AND memory_n>0",
        (source,slot-SUSTAINED//SLOT)).fetchone()
    # A file that is there for a few minutes raises the disk and is gone again, so the lowest of the hour counts.
    read,level = c.execute("SELECT count(disk_max),min(disk_max) FROM metric_slots WHERE source=? AND slot>?",(source,slot-3600//SLOT)).fetchone()
    low,before = c.execute("SELECT min(disk_max),min(CASE WHEN hour<=? THEN disk_max END) FROM metric_hours WHERE source=? AND hour>?",(hour-6,source,hour-24)).fetchone()
    return dict(memory_mean=total/count if n>=SUSTAINED//SLOT else None,disk_level=level if read>=3 else None,disk_low=low,disk_before=before)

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
    plans = c.execute("SELECT began,until FROM planned_log WHERE source=?",(source,)).fetchall()
    def mean(total,n): return round(total/n,1) if n else None
    points = []
    for n in range(first_step,last+1):
        r = rows.get(n)
        cpu,cpu_n,cpu_max,mem,mem_n,mem_max,temp,temp_n,temp_max,disk,_ = r or (None,0,None,None,0,None,None,0,None,None,None)
        points.append(dict(at=datetime.fromtimestamp(n*step,timezone.utc).isoformat(),cpu=mean(cpu,cpu_n),memory=mean(mem,mem_n),temp=mean(temp,temp_n),
            disk=disk,cpu_max=cpu_max,memory_max=mem_max,temp_max=temp_max))
    # How long it was up is counted in five-minute steps for a day and in hours for longer, however coarse the graph is.
    fine = min(step,3600) if step==SLOT else 3600
    each = dict(c.execute(f"SELECT {unit},down FROM {table} WHERE source=? AND {unit}>=?",(source,first_step*step//fine)))
    oldest, = c.execute(f"SELECT min({unit}) FROM {table} WHERE source=?",(source,)).fetchone()
    now_unit = int(now//fine)
    expected,seen,gap,longest,days = 0,0,0,0,{}
    for n in range(first_step*step//fine,now_unit+1):
        if oldest is None or n<oldest: continue      # before the first reading nothing was expected
        down = each.get(n)
        # The step under way and a planned shutdown are not missing.
        if down is None and (n==now_unit or any(b<(n+1)*fine and u>n*fine for b,u in plans)): gap = 0; continue
        expected += 1
        day = n*fine//86400
        if down==0: seen += 1; gap = 0; days.setdefault(day,"up")
        else: gap += 1; longest = max(longest,gap); days[day] = "part"
    # A day with readings at all is told apart from one without any.
    with_any = {n*fine//86400 for n in each}
    today = int(now//86400)
    days = [days.get(d,"none") if d in with_any else "none" for d in range(today-29,today+1)]
    restarts, = c.execute("SELECT coalesce(sum(restarts),0) FROM metric_hours WHERE source=? AND hour>=?",(source,first_step*step//3600)).fetchone()
    return dict(source=source,range=name,step=step,points=points,up_pct=1000*seen//expected/10 if expected else None,restarts=restarts,longest_gap_s=longest*fine,days=days)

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
        sample = c.execute("SELECT max(coalesce(simulated,1)) FROM metric_hours WHERE source=? AND hour>=?",(source,since)).fetchone()[0]
        out.append(dict(source=source,simulated=bool(sample),daily=daily,this_week=period(0,7),last_week=period(7,7)))
    return out
