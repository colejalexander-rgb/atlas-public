"""The strategy lab's sums (INCOME-07). No storage, no network: trades and results go in, verdicts come out.

A rule is settings: how long before the end, which side, which price band, which city. Money is in cents a contract.
"""
import hashlib, math
from statistics import NormalDist

WINDOWS = ((0,4),(4,8),(8,12),(12,18),(18,24),(24,36),(36,60))      # hours before the end
BANDS = ((0,5),(5,10),(10,20),(20,30),(30,40),(40,50),(50,60),(60,70),(70,80),(80,90),(90,95),(95,98))      # price paid
COST = 2                   # charged on every contract, over the price seen
ONE_SIDED = 1.645          # the 5% level for a single try
DAYS,TRADES = 20,20        # a rule with less in the older part is not scored, and so not counted
LOCKED_TRADES = 8
MOST_CHECKED,MOST_LIVE = 100,20

def fills(trades,since=0):
    """The first trade after `since` of each contract in each window: what a rule would have paid.
    trades: (contract, city, day, ends, at, yes_cents), oldest first."""
    seen = set()
    for contract,city,day,ends,at,yes in trades:
        if at<=since: continue
        left = (ends-at)/3600
        for w,(a,b) in enumerate(WINDOWS):
            if a<left<=b:
                if (contract,w) not in seen:
                    seen.add((contract,w)); yield contract,w,city,day,at,yes
                break

def trade(yes,side,won):
    """(price band, cents gained) of buying one side, or None when it costs too much to matter."""
    price = yes if side=="yes" else 100-yes
    for b,(a,top) in enumerate(BANDS):
        if a<=price<top or b==0 and price<top: return b,(100 if won==(side=="yes") else 0)-price-COST

def tally(found,outcome):
    """rule -> day -> [cents, contracts]. outcome(contract, yes_cents) says whether Yes won, or None."""
    out = {}
    for contract,w,city,day,_,yes in found:
        won = outcome(contract,yes)
        if won is None: continue
        for side in ("yes","no"):
            if not (t := trade(yes,side,won)): continue
            for where in (city,"ALL"):
                cell = out.setdefault(f"{w}|{side}|{t[0]}|{where}",{}).setdefault(day,[0,0]); cell[0] += t[1]; cell[1] += 1
    return out

def figures(days,band):
    """Contracts, days, mean gain and how sure. Outcomes on one day move together, so a day is one sample. days: [cents, contracts] of each.
    Never surer than a fair price in this band would allow: a short run of wins shows hardly any spread by itself."""
    n = sum(c for _,c in days); D = len(days)
    if not n: return dict(n=0,days=0,mean=0.0,t=None)
    mean = sum(s for s,_ in days)/n
    if D<2: return dict(n=n,days=D,mean=round(mean,2),t=None)
    se = math.sqrt(sum((s-mean*c)**2 for s,c in days)*D/(D-1))/n
    p = sum(BANDS[band])/200
    return dict(n=n,days=D,mean=round(mean,2),t=round(mean/max(se,100*math.sqrt(p*(1-p)/n)),2))

def bar(count): return NormalDist().inv_cdf(1-.05/max(count,1))
def good(f,at=ONE_SIDED): return f["mean"]>0 and f["t"] is not None and f["t"]>at

def batch(table,cut,end):
    """Every rule with enough in the days before cut, scored. The newest days, cut to end, are looked at only for the
    best MOST_CHECKED, once. rule -> dict(stage, why, older, locked, whole); stage is screen, locked or live."""
    out = {}
    for rule,days in table.items():
        band = int(rule.split("|")[2])
        older = figures([v for d,v in days.items() if d<cut],band)
        if older["days"]>=DAYS and older["n"]>=TRADES: out[rule] = dict(stage="screen",why="No profit that stands out on the older days",older=older,locked=None,whole=None)
    strict = bar(len(out))
    ahead = sorted((r for r in out if good(out[r]["older"])),key=lambda r:(-out[r]["older"]["t"],r))
    for place,rule in enumerate(ahead):
        x = out[rule]
        if place>=MOST_CHECKED: x["why"] = "Not among the best 100 on the older days"; continue
        x["stage"] = "locked"
        x["locked"] = figures([v for d,v in table[rule].items() if cut<=d<=end],int(rule.split("|")[2]))
        x["whole"] = figures([v for d,v in table[rule].items() if d<=end],int(rule.split("|")[2]))
        if x["locked"]["n"]<LOCKED_TRADES: x["why"] = "Too few trades on the locked days"
        elif not good(x["locked"]): x["why"] = "Did not hold up on the locked days"
        elif not good(x["whole"],strict): x["why"] = "Below the bar raised for the number of rules tried"
        else: x["stage"],x["why"] = "live",""
    live = sorted((r for r in out if out[r]["stage"]=="live"),key=lambda r:(-out[r]["whole"]["t"],r))
    for rule in live[MOST_LIVE:]: out[rule].update(stage="locked",why="Only 20 can be live at once")
    return out

def made_up(contract,yes):
    """A market with no edge: Yes wins as often as its price says. The same draw for a contract at every price."""
    return int.from_bytes(hashlib.sha256(contract.encode()).digest()[:4],"big")/2**32 < yes/100

def describe(rule):
    w,side,b,city = rule.split("|"); a,z = WINDOWS[int(w)]; low,high = BANDS[int(b)]
    where = "all cities" if city=="ALL" else f"{ {'UH':'highs','UL':'lows'}.get(city[:2],city[:2])} in {city[2:]}"
    return f"Buy {side.title()} at {low} to {high} cents, {a} to {z} hours before the end, {where}"
