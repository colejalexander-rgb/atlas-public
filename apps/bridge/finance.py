"""Standalone offline finance reference module. Amounts are decimal USD, persisted as integer cents."""
import csv, sqlite3, hashlib, io, html, json, re
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

def cents(x):
    try:
        text=str(x).strip()
        # Accept 1,234.56 only when every comma is a true thousands separator.
        if re.fullmatch(r"[+-]?[0-9]{1,3}(,[0-9]{3})+([.][0-9]*)?",text): text=text.replace(",","")
        if "_" in text: raise ValueError("unexpected separator")
        d=Decimal(text)
        if not d.is_finite() or d != d.quantize(Decimal(".01")): raise ValueError("amount must be finite USD cents")
        return int(d*100)
    except (InvalidOperation, ValueError): raise ValueError("invalid USD amount")

def day(s): return date.fromisoformat(s).isoformat()

def db(path=":memory:"):
    c=sqlite3.connect(path)
    c.executescript("""
      CREATE TABLE IF NOT EXISTS batches(account TEXT,source TEXT,digest TEXT,lo TEXT,hi TEXT,with_ids INTEGER, PRIMARY KEY(account,source,digest));
      CREATE TABLE IF NOT EXISTS tx(account TEXT,source TEXT,identity TEXT,posted TEXT,amount INTEGER,description TEXT,PRIMARY KEY(account,source,identity));
      CREATE TABLE IF NOT EXISTS shifts(shift_id TEXT PRIMARY KEY,posted TEXT,platform TEXT,minutes INTEGER,miles TEXT,gross INTEGER,incentives INTEGER,tips INTEGER,tolls INTEGER,rate TEXT,reserve TEXT);
    """)
    return c

def import_csv(c, account, source, content, statement_start, statement_end):
    """Atomic; identical file replay is no-op. Stable IDs dedupe overlaps; no-ID overlapping windows rejected."""
    if not account or not source: raise ValueError("explicit account/source required")
    lo,hi=day(statement_start),day(statement_end)
    if lo>hi: raise ValueError("invalid statement window")
    content=content.removeprefix("\ufeff")  # Excel and some banks add a byte order mark.
    digest=hashlib.sha256(content.encode("utf-8")).hexdigest()
    reader=csv.DictReader(io.StringIO(content))
    if not {"date","amount","description"}.issubset(reader.fieldnames or []): raise ValueError("CSV requires date,amount,description")
    rows=list(reader)
    if not rows: raise ValueError("empty CSV")
    parsed=[]
    for i,r in enumerate(rows):
        p=day(r["date"])
        if not lo<=p<=hi: raise ValueError("date outside statement window")
        parsed.append((str(r.get("transaction_id") or "").strip(),p,cents(r["amount"]),r["description"]))
    ids=all(x[0] for x in parsed)
    if not ids and any(x[0] for x in parsed): raise ValueError("mixed ID and no-ID rows")
    if ids and len({x[0] for x in parsed})!=len(parsed): raise ValueError("duplicate IDs within export")
    with c:
        c.execute("BEGIN IMMEDIATE")
        if c.execute("SELECT 1 FROM batches WHERE account=? AND source=? AND digest=?", (account,source,digest)).fetchone():
            return {"added":0,"duplicates":len(parsed),"replay":True}
        overlaps = c.execute("SELECT source,with_ids FROM batches WHERE account=? AND lo<=? AND hi>=?",(account,hi,lo)).fetchall()
        if any(s!=source or not stable or not ids for s,stable in overlaps):
            raise ValueError("overlapping statement with unstable or different source IDs; reconcile manually")
        n=0
        for i,(external,p,a,desc) in enumerate(parsed):
            key="id:"+external if ids else f"file:{digest}:{i}"
            old=c.execute("SELECT posted,amount,description FROM tx WHERE account=? AND source=? AND identity=?",(account,source,key)).fetchone()
            if old:
                if old!=(p,a,desc): raise ValueError("conflicting existing transaction ID; no changes made")
                continue
            c.execute("INSERT INTO tx VALUES(?,?,?,?,?,?)",(account,source,key,p,a,desc)); n+=1
        c.execute("INSERT INTO batches VALUES(?,?,?,?,?,?)",(account,source,digest,lo,hi,int(ids)))
        return {"added":n,"duplicates":len(parsed)-n,"replay":False}

def reconcile(c,account,start,end,opening,reported_ending):
    opening=cents(opening); expected=cents(reported_ending)
    start,end=day(start),day(end)
    if start>end: raise ValueError("invalid reconciliation window")
    incoming,outgoing,n=c.execute("SELECT coalesce(sum(case when amount>0 then amount else 0 end),0),coalesce(sum(case when amount<0 then -amount else 0 end),0),count(*) FROM tx WHERE account=? AND posted BETWEEN ? AND ?",(account,start,end)).fetchone()
    calculated=opening+incoming-outgoing
    return dict(opening=opening,incoming=incoming,outgoing=outgoing,calculated_ending=calculated,reported_ending=expected,difference=calculated-expected,count=n)

def import_shift(c,r):
    """One settled actual shift. Gross is base only; tips and incentives separate. Never creates bank transactions."""
    if not r["shift_id"] or not r["platform"]: raise ValueError("shift identity required")
    mins=int(r["minutes"])
    miles=Decimal(str(r["miles"])); rate=Decimal(str(r["vehicle_cost_per_mile"])); reserve=Decimal(str(r["reserve"]))
    if mins<=0 or not all(v.is_finite() for v in (miles,rate,reserve)) or min(miles,rate,reserve)<0 or reserve>1: raise ValueError("invalid shift")
    nums=[cents(r[k]) for k in ("gross_base","incentives","tips","tolls")]
    if min(nums)<0: raise ValueError("negative amounts not permitted")
    row=(r["shift_id"],day(r["date"]),r["platform"],mins,str(miles.normalize()),*nums,str(rate.normalize()),str(reserve.normalize()))
    with c:
        c.execute("BEGIN IMMEDIATE")
        old=c.execute("SELECT * FROM shifts WHERE shift_id=?",(row[0],)).fetchone()
        if old:
            if old!=row: raise ValueError("conflicting shift ID")
            return False
        c.execute("INSERT INTO shifts VALUES(?,?,?,?,?,?,?,?,?,?,?)",row)
        return True

def rounded(x): return int(Decimal(x).quantize(Decimal("1"),rounding=ROUND_HALF_UP))
def shift_summary(c):
    gross,expense,net,spend,mins=0,0,0,0,0
    for _,_,_,m,miles,b,i,t,toll,rate,reserve in c.execute("SELECT * FROM shifts"):
        g=b+i+t; e=toll+rounded(Decimal(miles)*Decimal(rate)*100); n=g-e
        gross+=g; expense+=e; net+=n; spend+=n-rounded(max(n,0)*Decimal(reserve)); mins+=m
    return dict(gross=gross,vehicle_and_tolls=expense,net_before_reserve=net,spendable=spend,minutes=mins,net_hourly=rounded(Decimal(net)*60/mins) if mins else None)

def scenario(opening,salary_annual,tax_reserve,other_monthly_income,monthly_costs,move_cost=0,horizon=12):
    """Flat monthly scenario, no taxes calculated; salary reserve is illustrative, other income must already be spendable."""
    cash=cents(opening)-cents(move_cost); annual=cents(salary_annual); reserve=Decimal(str(tax_reserve))
    other=cents(other_monthly_income); bills=sum(cents(x) for x in monthly_costs.values())
    if not reserve.is_finite() or not 0<=reserve<=1 or min(annual,other,bills,cents(move_cost))<0 or any(cents(x)<0 for x in monthly_costs.values()) or horizon<1: raise ValueError("invalid assumptions")
    income=rounded(Decimal(annual)*(1-reserve)/12)+other
    net=income-bills
    balances=[cash+net*i for i in range(horizon+1)]
    return dict(monthly_income=income,monthly_costs=bills,monthly_net=net,opening_after_move=cash,runway_months=round(cash/(-net),2) if net<0 and cash>=0 else (0 if cash<0 else None),first_negative_month=next((i for i,v in enumerate(balances) if v<0),None),month_end=balances)

def loan(balance,apr,monthly_payment,extra=0,max_months=600):
    bal=cents(balance); p=cents(monthly_payment)+cents(extra); rate=Decimal(str(apr))/12
    if bal<0 or p<=0 or not rate.is_finite() or rate<0: raise ValueError("invalid loan assumptions")
    interest=0
    for month in range(1,max_months+1):
        if bal==0:return dict(months=month-1,interest=interest,remaining=0)
        charge=rounded(bal*rate)
        if p<=charge:return dict(months=None,interest=interest,remaining=bal,reason="payment does not cover monthly interest")
        interest+=charge;bal=max(0,bal+charge-p)
    return dict(months=max_months if bal==0 else None,interest=interest,remaining=bal)
