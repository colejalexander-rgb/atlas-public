"""Until which day each account was read in full, so that the weeks a bank missed are asked for when it answers again. FIN-12.

Nothing here opens a file, asks the network or reads a clock. The days are kept in ledger_about beside the records:
{account ID: {"read": the last day it was answered for in full, "seen": instead of it, how far its rows go while it never was,
"gap": [from, to, the day this was first said], "left": {ID of a row that was not added, as it is held already: [its day, cents,
the day of the held one, the day this was first said]}, "double": {ID of an account with the same rows: [how many, from, to, the
day this was first said]}}}. Days are texts such as 2026-12-31, so they compare as they are.
"""
import json
from datetime import date, timedelta, timezone
import bank_merge
from ledger_shape import RECORDS

USUAL,FARTHEST = bank_merge.USUAL,89      # how many days back a sync asks: first, and at most. SimpleFIN allows 45 and 90 with today
SPARE = 7              # days read twice, because a bank may add a row some days late
SAID = 30              # days for which a gap that cannot be filled, and what was not added, is shown

def back(today,days): return (today-timedelta(days=days)).isoformat()
def real(value):
    """A day as text, or None."""
    try: return date.fromisoformat(value[:10]).isoformat()
    except (TypeError,ValueError): return None
def number(value): return value if type(value) is int else None
def spoken(day): d = date.fromisoformat(day); return f"{d:%b} {d.day}, {d.year}"
def load(text,today):
    """What is kept. A day after today came from a clock that ran ahead."""
    try: given = json.loads(text or "{}")
    except ValueError: given = {}
    out = {}
    for id,entry in given.items() if isinstance(given,dict) else ():
        if not isinstance(entry,dict): continue
        out[id] = {k:min(day,today.isoformat()) for k in ("read","seen") if (day := real(entry.get(k)))}
        gap = entry.get("gap")
        if isinstance(gap,list) and len(gap)==3 and all(map(real,gap)): out[id]["gap"] = [*gap[:2],min(gap[2],today.isoformat())]
        for name,shape in (("left",(real,number,real)),("double",(number,real,real))):
            rows = entry.get(name) if isinstance(entry.get(name),dict) else {}
            good = {k:[*v[:3],min(v[3],today.isoformat())] for k,v in rows.items() if isinstance(v,list) and len(v)==4 and real(v[3]) and all(test(x) is not None for test,x in zip(shape,v))}
            if good: out[id][name] = good
    return out

def full(files,result,start,today,reads,general=True):
    """The IDs of the accounts that this answer gives in full. Without general, a problem of the whole answer does not count:
    asking far back can bring one about the length alone."""
    data = files.get(RECORDS) or {}
    types,held,recent = bank_merge.chosen(files),data.get("accounts") or {},back(today,USUAL)
    errors = [e for e,_ in bank_merge.reported(result) if general or not e["code"].startswith("gen")]
    # Posted ones the bank should send again: the recent, and for an account that is behind also those around its last day.
    due = {id:min(recent,back(date.fromisoformat(e["read"]),SPARE)) for id,e in reads.items() if e.get("read")}
    rows = {r.get("accountId") for r in (data.get("transactions") or {}).values() if r.get("source")=="simplefin" and r.get("status")!="pending"
        and bank_merge.asked(r,start) and r["date"]>=due.get(r.get("accountId"),recent)}
    return {id for id,account,sent in bank_merge.answer(result) if types.get(id)!="ignore" and bank_merge.kind(id,account,types,held)!="other"
        and not bank_merge.failing(errors,account.get("conn_id"),account["id"]) and (sent or id not in rows)}
def general(result): return any(e["code"].startswith("gen") for e,_ in bank_merge.reported(result))
def weaker(files,first,start,second,far,today,reads):
    """Whether the second answer lacks something that the first one gave."""
    if full(files,first,start,today,reads)-full(files,second,far,today,reads,general(first)): return True
    given = lambda result:{id:{r["id"] for r in rows if not bank_merge.truthy(r.get("pending"))} for id,_,rows in bank_merge.answer(result)}
    one,two = given(first),given(second)
    return any(id not in two or rows-two[id] for id,rows in one.items())
def reach(files,result,start,answered):
    """The day the longer answer goes back to. The bank may have shortened it. It says so in a notice about the whole of it, or
    rows from before its oldest one are held here and it lacks them all. Only the accounts in answered count: Atlas does not
    check the rows of one that is left out or of an unknown kind."""
    oldest = min((d for id,_,rows in bank_merge.answer(result) if id in answered for r in rows if (d := bank_merge.day(r.get("posted"),timezone.utc))),default=start)
    if oldest<=back(date.fromisoformat(start),-SPARE): return start
    held = ((files.get(RECORDS) or {}).get("transactions") or {}).values()
    lacks = any(r.get("source")=="simplefin" and r.get("status")!="pending" and r.get("accountId") in answered and start<=(real(r.get("postedAt")) or r["date"])<oldest for r in held)
    return oldest if general(result) or lacks else start
def hole(rows):
    """The days between one account's oldest row in the longer answer and the row Atlas holds before it, as (from, to). None if
    the account has had such a pause before. rows are its posted ones: (day, source, whether the answer has it)."""
    first = min((d for d,_,sent in rows if sent),default=None)
    older,days = [d for d,_,_ in rows if first and d<first],{d for d,_,_ in rows}
    if len(days)<5 or not older: return None
    pauses,far = [10],lambda a,b:(date.fromisoformat(b)-date.fromisoformat(a)).days
    for source in {s for _,s,_ in rows}:      # between the end of an import and the start of the feed is no pause
        mine = sorted({d for d,s,_ in rows if s==source})
        pauses += [far(a,b) for a,b in zip(mine,mine[1:]) if b!=first]
    return (max(older),first) if far(max(older),first)>max(pauses) else None
def missing(last,given,rows,longer):
    """The days that an account now lacks, as [from, to], or None. last is the day it was read before, given the day the answer
    goes back to."""
    none = hole(rows) if longer else None
    if last and last<given:
        # Rows may have come since, with a problem of the bank or in a shorter answer. The longest stretch without one is named.
        begin,since = min((d for d,_,sent in rows if sent),default=given),{d for d,source,_ in rows if source=="simplefin" and d>last}
        end = none[1] if none and none[1]>given else max(given,begin) if none and none[0]<=last or any(d<given for d in since) else given
        days = [last,*sorted(d for d in since if d<end),end]
        return list(max(zip(days,days[1:]),key=lambda p:date.fromisoformat(p[1])-date.fromisoformat(p[0])))
    if none and max(none[0],last or "")<none[1]: return [max(none[0],last or ""),none[1]]
def joins(entry,start,today,given=None):
    """Whether an answer from this day on leaves nothing out that Atlas could still ask for. given is a later day from which
    the bank really answered. An account never read in full, or not for longer than can be asked for, is not asked for again."""
    given,read,oldest = given or start,entry.get("read"),back(today,FARTHEST)
    return start<=oldest and (given<=start or not read or read<oldest) or bool(read) and given<=back(date.fromisoformat(read),SPARE)
def further(answered,start,today,reads):
    """The day to ask from a second time, or None."""
    behind = [reads.get(id,{}) for id in answered if not joins(reads.get(id,{}),start,today)]
    if not behind: return None
    return max(back(today,FARTHEST),min(back(date.fromisoformat(e["read"]),SPARE) if e.get("read") else "" for e in behind))

def left_out(name,rows):
    """What was not added to an account, for the owner to compare."""
    n = len(rows); many = n>1
    return dict(say=f"{name}: {n} bank transaction{'s' if many else ''} left out, as {'they seem' if many else 'it seems'} to be here already. If one is missing from your records, it is in this list",
        rows=[f"{spoken(day)}: ${abs(cents)//100:,}.{abs(cents)%100:02d} {'out' if cents>=0 else 'in'}. Here already on {spoken(held)}" for day,cents,held,_ in sorted(rows,reverse=True)])
def settle(before,after,result,answered,start,today,reads,given,left=(),double=()):
    """The days to keep once an answer is merged, what to tell the owner, and the lists of what was not added."""
    was,now = ((files.get(RECORDS) or {}).get("accounts") or {} for files in (before,after))
    waiting,types = after[RECORDS].get("unsupportedAccounts") or {},bank_merge.chosen(after)
    sent = {id:{f"{id}:{r['id']}" for r in rows} for id,_,rows in bank_merge.answer(result)}
    posted = {}
    for k,r in after[RECORDS]["transactions"].items():
        if r.get("status")!="pending": posted.setdefault(r.get("accountId"),{})[k] = r
    working = {now[id].get("connectionId") for id in answered if id in now}-{None,""}
    this,oldest,kept,said,lists,until = today.isoformat(),back(today,FARTHEST),{},[],[],back(today,SAID)
    for id,account in now.items():
        if account.get("source")!="simplefin": continue
        entry,name = dict(reads.get(id,{})),str(account.get("name") or "An account")[:60]
        last = entry.get("read") or entry.get("seen")
        if types.get(id)=="ignore" or id in waiting: pass
        elif id in answered and joins(entry,start,today,given):
            last = last or real(was.get(id,{}).get("updatedAt"))
            rows = [(r["date"],r.get("source"),k in sent[id]) for k,r in posted.get(id,{}).items()]+[(new["date"],"simplefin",True) for a,_,new,_ in left if a==id]
            if lacks := missing(last,given,rows,start<back(today,USUAL)): entry["gap"] = [*lacks,this]
            entry["read"] = this; entry.pop("seen",None)
        elif id in answered: said.append(f"{name}: transactions from before {spoken(given)} may be missing. Atlas asks for them again, once a day")
        elif not last:
            # Given with a problem and never in full: its newest row is as far as it is known.
            if id in sent: entry["seen"] = min(this,max((r["date"] for r in after[RECORDS]["transactions"].values() if r.get("source")=="simplefin" and r.get("accountId")==id),default=this))
        elif last<oldest and (id in sent or account.get("connectionId") not in working):
            said.append(f"{name}: not read in full since {spoken(last)}. Atlas can ask for {FARTHEST} days only, so some transactions will be missing. If it is closed, leave it out")
        if gap := entry.get("gap"):
            if gap[2]<=until: del entry["gap"]
            elif types.get(id)!="ignore": said.append(f"{name}: transactions from {spoken(gap[0])} to {spoken(gap[1])} may be missing. Atlas can no longer get them from the bank")
        for field,found in (("left",{k:[new["date"],bank_merge.rounded(new["amount"]),held["date"],this] for a,k,new,held in left if a==id}),
                ("double",{other:[n,first,last,this] for a,other,n,first,last in double if a==id})):
            # Said again it keeps the day on which it was first said.
            rows = {**found,**{k:v for k,v in entry.pop(field,{}).items() if v[3]>until and k not in after[RECORDS]["transactions"]}}
            if rows: entry[field] = rows
        if entry.get("left"): lists.append(left_out(name,entry["left"].values()))
        for other,(n,first,last,_) in entry.get("double",{}).items():
            if other in now: said.append(f"{n} transactions from {spoken(first)} to {spoken(last)} are in both {name[:40]} and the statement account {str(now[other].get('name') or 'another account')[:40]}, so they may count twice. Nothing was removed")
        if entry: kept[id] = entry
    return kept,said,lists
