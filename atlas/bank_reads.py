"""Until which day each account was read in full, so that the weeks a bank missed are asked for when it answers again. FIN-09.

Nothing here opens a file, asks the network or reads a clock. The days are kept in ledger_about beside the records:
{account ID: {"read": the last day it was answered for in full, "seen": instead of it, how far its rows go while it never was,
"gap": [from, to, the day this was first said]}}. Days are texts such as 2026-12-31, so they compare as they are.
"""
import json
from datetime import date, timedelta, timezone
import bank_merge
from ledger_shape import RECORDS

USUAL,FARTHEST = bank_merge.USUAL,89      # how many days back a sync asks: first, and at most. SimpleFIN allows 45 and 90 with today
SPARE = 7              # days read twice, because a bank may add a row some days late
SAID = 30              # days for which a gap that cannot be filled is shown

def back(today,days): return (today-timedelta(days=days)).isoformat()
def real(value):
    """A day as text, or None."""
    try: return date.fromisoformat(value[:10]).isoformat()
    except (TypeError,ValueError): return None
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
def reach(result,start):
    """The day this answer goes back to. One with a notice about the whole of it may have been shortened by the bank."""
    if not general(result): return start
    days = [d for _,_,rows in bank_merge.answer(result) for r in rows if (d := bank_merge.day(r.get("posted"),timezone.utc))]
    oldest = min(days,default=start)
    return oldest if oldest>back(date.fromisoformat(start),-SPARE) else start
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

def settle(before,after,result,answered,start,today,reads,given):
    """The days to keep once an answer is merged, and what to tell the owner."""
    was,now = ((files.get(RECORDS) or {}).get("accounts") or {} for files in (before,after))
    waiting,types = after[RECORDS].get("unsupportedAccounts") or {},bank_merge.chosen(after)
    sent = {id for id,_,_ in bank_merge.answer(result)}
    working = {now[id].get("connectionId") for id in answered if id in now}-{None,""}
    this,oldest,kept,said = today.isoformat(),back(today,FARTHEST),{},[]
    for id,account in now.items():
        if account.get("source")!="simplefin": continue
        entry,name = dict(reads.get(id,{})),str(account.get("name") or "An account")[:60]
        last = entry.get("read") or entry.get("seen")
        if types.get(id)=="ignore" or id in waiting: pass
        elif id in answered and joins(entry,start,today,given):
            last = last or real(was.get(id,{}).get("updatedAt"))
            if last and last<given: entry["gap"] = [last,given,this]
            entry["read"] = this; entry.pop("seen",None)
        elif id in answered: said.append(f"{name}: transactions from before {spoken(given)} may be missing. Atlas asks for them again, once a day")
        elif not last:
            # Given with a problem and never in full: its newest row is as far as it is known.
            if id in sent: entry["seen"] = min(this,max((r["date"] for r in after[RECORDS]["transactions"].values() if r.get("source")=="simplefin" and r.get("accountId")==id),default=this))
        elif last<oldest and (id in sent or account.get("connectionId") not in working):
            said.append(f"{name}: not read in full since {spoken(last)}. Atlas can ask for {FARTHEST} days only, so some transactions will be missing. If it is closed, leave it out")
        if gap := entry.get("gap"):
            if gap[2]<=back(today,SAID): del entry["gap"]
            elif types.get(id)!="ignore": said.append(f"{name}: transactions from {spoken(gap[0])} to {spoken(gap[1])} may be missing. Atlas can no longer get them from the bank")
        if entry: kept[id] = entry
    return kept,said
