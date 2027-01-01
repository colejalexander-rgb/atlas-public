"""Bridge for actual GigCheck CSV export. Isolated analytical tables only."""
import csv, io, re, json, hashlib
from decimal import Decimal, ROUND_HALF_UP, ROUND_FLOOR
from datetime import date

FIELDS=("date","app","settled","bonus","miles","minutes","cost","toll","reserve")
METRICS=("payCents","bonusCents","vehicleCents","tollCents","preTaxCents","hourlyCents","hourlyWithoutBonusCents","reserveCents","spendableCents")
def fixed(v):
    s=str(v).strip()
    if not re.fullmatch(r"\d{1,7}(?:\.\d{1,2})?",s): raise ValueError("invalid nonnegative decimal")
    return int(Decimal(s)*100)
def rounded(n,d=1):
    return int((Decimal(n)/Decimal(d)).quantize(Decimal(1),rounding=ROUND_HALF_UP))
def normalize(row):
    d=date.fromisoformat(row["date"]).isoformat()
    app=str(row["app"]).strip()
    if not app:raise ValueError("platform blank")
    p,b,m,t,c,tl,r=[fixed(row[k]) for k in FIELDS[2:]]
    if t<=0 or b>p or r>=10000:raise ValueError("invalid shift values")
    vehicle=m*c; net=p*100-vehicle-tl*100; tax=p*r
    metrics=dict(payCents=p,bonusCents=b,vehicleCents=rounded(vehicle,100),tollCents=tl,preTaxCents=rounded(net,100),hourlyCents=rounded(net*60,t),hourlyWithoutBonusCents=rounded((net-b*100)*60,t),reserveCents=rounded(tax,10000),spendableCents=rounded(net*100-tax,10000))
    for k,v in metrics.items():
        if k not in row or not re.fullmatch(r"-?\d+",str(row[k])) or int(row[k])!=v: raise ValueError("computed/export mismatch: "+k)
    return dict(date=d,app=app,pay=p,bonus=b,miles100=m,minutes100=t,cost100=c,toll=tl,reserve100=r,**metrics)
def setup(c):
    c.executescript("""
    CREATE TABLE IF NOT EXISTS gc_bridge_batches(digest TEXT PRIMARY KEY,lo TEXT NOT NULL,hi TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS gc_bridge_shifts(digest TEXT NOT NULL, ordinal INTEGER NOT NULL, payload TEXT NOT NULL,PRIMARY KEY(digest,ordinal));
    """)
    # Tables from before shift IDs gain the columns. Their rows keep an empty ID.
    for table,column in (("gc_bridge_batches","with_ids INTEGER NOT NULL DEFAULT 0"),("gc_bridge_shifts","shift_id TEXT")):
        if column.split()[0] not in {r[1] for r in c.execute(f"PRAGMA table_info({table})")}: c.execute(f"ALTER TABLE {table} ADD COLUMN {column}")
    c.execute("CREATE UNIQUE INDEX IF NOT EXISTS gc_bridge_shift_id ON gc_bridge_shifts(shift_id)")
def import_csv(c,body):
    reader=csv.DictReader(io.StringIO(body.lstrip("\ufeff")))
    if not set(FIELDS+METRICS).issubset(reader.fieldnames or []):raise ValueError("not a GigCheck shift export")
    raw=list(reader)
    rows=[normalize(r) for r in raw]
    if not rows: raise ValueError("empty export")
    ids=[(r["shift_id"] or "").strip() for r in raw] if "shift_id" in reader.fieldnames else None
    if ids is not None and (not all(re.fullmatch(r"[A-Za-z0-9_-]{8,64}",i) for i in ids) or len(set(ids))!=len(ids)):
        raise ValueError("every shift needs its own shift ID")
    canonical=json.dumps(rows,sort_keys=True,separators=(",",":"));digest=hashlib.sha256(canonical.encode()).hexdigest()
    lo=min(r["date"] for r in rows);hi=max(r["date"] for r in rows)
    with c:
        c.execute("BEGIN IMMEDIATE")
        if ids is not None:
            # The ID says which shift a row is, so order, overlap and equal shifts on one day do not matter.
            if c.execute("SELECT 1 FROM gc_bridge_batches WHERE with_ids=0 AND lo<=? AND hi>=?",(hi,lo)).fetchone():
                raise ValueError("these dates were already imported from an export without shift IDs; manual review required")
            new=[]
            for i,(key,r) in enumerate(zip(ids,rows)):
                payload=json.dumps(r,sort_keys=True)
                old=c.execute("SELECT payload FROM gc_bridge_shifts WHERE shift_id=?",(key,)).fetchone()
                if not old: new.append(("id:"+digest,i,payload,key))
                elif old[0]!=payload: raise ValueError(f"shift {key} differs from the one already imported; nothing was changed")
            if new:
                c.execute("INSERT INTO gc_bridge_batches VALUES(?,?,?,1)",("id:"+digest,lo,hi))
                c.executemany("INSERT INTO gc_bridge_shifts VALUES(?,?,?,?)",new)
            return {"added":len(new),"duplicates":len(rows)-len(new),"replay":not new}
        if c.execute("SELECT 1 FROM gc_bridge_batches WHERE digest=?",(digest,)).fetchone():return {"added":0,"replay":True}
        if c.execute("SELECT 1 FROM gc_bridge_batches WHERE lo<=? AND hi>=?",(hi,lo)).fetchone():
            raise ValueError("overlapping date window: export lacks stable shift IDs; manual review required")
        c.execute("INSERT INTO gc_bridge_batches VALUES(?,?,?,0)",(digest,lo,hi))
        for i,r in enumerate(rows):c.execute("INSERT INTO gc_bridge_shifts VALUES(?,?,?,NULL)",(digest,i,json.dumps(r,sort_keys=True)))
    return {"added":len(rows),"replay":False}
def summarize(c):
    rows=[json.loads(p) for (p,) in c.execute("SELECT payload FROM gc_bridge_shifts")]
    keys=("payCents","bonusCents","vehicleCents","tollCents","preTaxCents","reserveCents","spendableCents","miles100","minutes100")
    total={k:sum(r[k] for r in rows) for k in keys}
    total["hourlyCents"]=int((Decimal(total["preTaxCents"]*6000)/Decimal(total["minutes100"])+Decimal(".5")).to_integral_value(rounding=ROUND_FLOOR)) if total["minutes100"] else None # JS Math.round
    return total
