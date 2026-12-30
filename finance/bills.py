"""Scheduled bills against the ledger, how far the cash reaches and progress to a monthly target.

Amounts are integer cents. Nothing is stored here. A bill counts as paid only when one transaction
has the same amount, names it and falls within a few days of the due date.

In the runway a bill is settled once its payment is at least its amount. Anything less leaves the rest
owed: on the due date, or at once if that has passed. An overpayment is not carried to another bill. One
payment is matched to one bill, so a bill paid in two parts shows the second part as still owed.
"""
import calendar, datetime as dt
from collections import Counter

WINDOW = 4   # days either side of the due date

def due_dates(bill,start,end):
    """A bill has either one date, or a day of the month (the last day in shorter months)."""
    if "date" in bill:
        d = dt.date.fromisoformat(bill["date"])
        return [d] if start<=d<=end else []
    if not 1<=bill["day"]<=31: raise ValueError("a bill day is from 1 to 31")
    out,year,month = [],start.year,start.month
    while (year,month)<=(end.year,end.month):
        d = dt.date(year,month,min(bill["day"],calendar.monthrange(year,month)[1]))
        if start<=d<=end: out.append(d)
        year,month = year+month//12,month%12+1
    return out

def occurrences(bills,start,end):
    for bill in bills:
        if not bill.get("name") or bill.get("cents",0)<=0: raise ValueError("a bill needs a name and a positive amount")
    return sorted((d,b["name"],b["cents"]) for b in bills for d in due_dates(b,start,end))

def match(c,account,bills,start,end,asof):
    """Each due bill as paid, differs (named, but another amount), missing or upcoming."""
    start,end,asof = map(dt.date.fromisoformat,(start,end,asof))
    free = c.execute("SELECT identity,posted,amount,description FROM tx WHERE account=? AND amount<0 ORDER BY posted,identity",(account,)).fetchall()
    out,used,exacts = [],set(),{}
    wanted = occurrences(bills,start,end)
    def near(due,name): return [t for t in free if t[0] not in used and name.lower() in t[3].lower() and abs((dt.date.fromisoformat(t[1])-due).days)<=WINDOW]
    # Every exact amount first, so a near match cannot take another bill's payment.
    for i,(due,name,cents) in enumerate(wanted):
        if found := next((t for t in near(due,name) if -t[2]==cents),None): exacts[i] = found; used.add(found[0])
    for i,(due,name,cents) in enumerate(wanted):
        exact = exacts.get(i)
        found = exact or next(iter(near(due,name)),None)
        if found: used.add(found[0])
        status = "paid" if exact else "differs" if found else "missing" if due+dt.timedelta(days=WINDOW)<asof else "upcoming"
        out.append(dict(name=name,due=due.isoformat(),cents=cents,status=status,paid_cents=-found[2] if found else None,paid_on=found[1] if found else None))
    return out

def runway(balance,bills,income,asof,days=180,matched=()):
    """Walk forward a day at a time. On a shared day, bills leave before income arrives.

    `matched` is what match() returned. Each of its bills replaces its scheduled one with what is still unpaid
    (see above). `runway_days` is None when the cash lasts past the horizon.
    """
    start = dt.date.fromisoformat(asof)
    end = start+dt.timedelta(days=days)
    known = [(dt.date.fromisoformat(m["due"]),m["name"],m["cents"],m["paid_cents"] or 0) for m in matched]
    planned = Counter(occurrences(bills,start,end))-Counter(k[:3] for k in known)
    events = [(d,0,n,-v) for d,n,v in planned.elements()]
    events += [(max(d,start),0,n,already-v) for d,n,v,already in known if already<v and d<=end]
    events += [(d,1,n,v) for d,n,v in occurrences(income,start,end)]
    lowest,short = balance,None
    for d,_,name,amount in sorted(events):
        balance += amount
        lowest = min(lowest,balance)
        if balance<0 and short is None: short = dict(date=d.isoformat(),bill=name,balance_cents=balance)
    return dict(horizon_days=days,lowest_cents=lowest,ending_cents=balance,first_shortfall=short,
                runway_days=None if short is None else (dt.date.fromisoformat(short["date"])-start).days)

def target(actual,monthly_target):
    if monthly_target<=0: raise ValueError("a target is positive")
    return dict(target_cents=monthly_target,actual_cents=actual,gap_cents=max(0,monthly_target-actual),pct=max(0,actual*100//monthly_target))
