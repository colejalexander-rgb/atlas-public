"""What the older finance app does between fetching and saving, over its own files. Nothing here opens a file, asks the
network or reads a clock: merge() is given all of it and returns new files.

This is a port of syncAll() and what it calls, so amounts and signs are that app's (positive is money out) and odd-looking
rules are its rules. It differs on purpose in these ways. What a bank connection says about itself is not stored. A
damaged answer is refused instead of rounded or partly skipped. An account that would lose most of its rows keeps them, and
an answer that numbers known accounts or rows anew is refused. A problem of one connection does not hold up
another, and a posted row older than USUAL days is never removed, nor added when it is held under another number
(FIN-12). A hold that the bank sends without a day gets the owner's day on which it first came and keeps it. That app
took the day in UTC, and a new one at each sync.
"""
import copy, math, re
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import ledger_shape as shape
from ledger_shape import Problem

DATA = shape.RECORDS
# getFinanceData(): the sections that app always writes, and what each is when there is none.
EMPTY = dict(accounts={},transactions={},institutions={},unsupportedAccounts={},providerErrors=[],balanceSnapshots=[],cardBalanceSnapshots=[],
    delayedCardReconciliations={},expectedReimbursements={},manualLoans={},historyImports=[],manualSpendingEstimate=None,historicalBackfill=None,
    lastSync=None,lastSyncAttempt=None)
USUAL = 44       # days back from today in which a posted row that the bank no longer gives goes away
NEAR = 3         # days between two dates of one purchase when the bank numbers it anew
WIDE = 10        # and when an export gives the day of the purchase and the feed the day it was booked
RENUMBERED = "The bank feed gave known accounts new numbers, so nothing was stored"
TYPES = ("checking","savings","credit_card","ignore")
# JavaScript's \s, which is not Python's.
SPACE = "\t\n\v\f\r \xa0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff"
SPACES = re.compile(f"[{SPACE}]+")
NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
LINK = re.compile(r"(?i)\S*(?:://|www\.)\S*|(?<![\w-])(?:(?:[\w-]+\.)+[a-z]{2,}|(?:[0-9]{1,3}\.){3}[0-9]{1,3})(?::[0-9]+)?(?:[/?#]\S*)?")

def truthy(value):
    return bool(value) and value==value if not isinstance(value,(list,dict)) else True
def string(value):
    """JavaScript's String()."""
    if value is None: return "null"
    if isinstance(value,bool): return "true" if value else "false"
    if isinstance(value,float) and value.is_integer() and abs(value)<1e21: return str(int(value))
    if isinstance(value,list): return ",".join("" if v is None else string(v) for v in value)
    return "[object Object]" if isinstance(value,dict) else str(value)
def clean(value,fallback="Unknown error"):
    """sanitizeText(). The limit counts in UTF-16, as that app counts it."""
    text = re.sub("[\x00-\x1f\x7f]"," ",string(value if truthy(value) else fallback))
    text = SPACES.sub(" ",text).strip(" ")
    return text.encode("utf-16-le","surrogatepass")[:600].decode("utf-16-le","surrogatepass") or fallback
def seconds(value):
    """Number() of a time, or 0 where that app would ignore it."""
    if isinstance(value,str): value = value.strip(); value = float(value) if NUMBER.fullmatch(value) else 0
    if not isinstance(value,(int,float,Decimal)): return 0
    try: value = float(value)
    except OverflowError: return 0
    return value if math.isfinite(value) and value>0 else 0
def moment(value): return datetime(1970,1,1,tzinfo=timezone.utc)+timedelta(milliseconds=int(value*1000))
def iso(when): return when.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.")+f"{when.microsecond//1000:03d}Z"
def day(value,zone,fallback=None):
    """epochDate(): the owner's day."""
    if not (value := seconds(value)): return fallback
    try: return moment(value).astimezone(zone).date().isoformat()
    except (OverflowError,ValueError): raise Problem("The bank sent a date that is not a real day") from None
def first_seen(held,now,zone):
    """The day of a row that the bank sends without one, as a hold can be: the day it has here already, or the owner's today."""
    return held["date"] if held and held.get("status")=="pending" else now.astimezone(zone).date().isoformat()
def timestamp(value):
    """simpleFinTimestamp()."""
    value = seconds(value)
    if not value or not (value*1000).is_integer() or value*1000>2**53-1: return None
    try: return iso(moment(value))
    except OverflowError: return None

def cents(value,what):
    if isinstance(value,Decimal): value = format(value,"f") if value.is_finite() else str(value)
    try: n = shape.cents(value)
    except Problem as why: raise Problem(f"The bank sent {what} that {why}") from None
    if n is None: raise Problem(f"The bank sent {what} that is missing")
    return n
def balance(value):
    """As the bank wrote it. A number is written as JavaScript would write it, and nothing given stays nothing."""
    if value is None or value=="": return value
    n = cents(value,"a balance")
    return value if isinstance(value,str) else shape.number(n)
def decimal(value):
    """toNumber() of analysis.js, without floats."""
    text = re.sub(f"[$,{SPACE}]","",string(value)) if value is not None else ""
    return Decimal(text) if NUMBER.fullmatch(text) else Decimal(0)
def plain(n): return int(n) if n==int(n) else float(n)
def rounded(value): return math.floor(decimal(value)*100+Decimal("0.5"))       # Math.round(Number(x)*100)
def blank(value): return value is None or not string(value).strip()

def subtype_of(account):
    """inferAccountSubtype(). That app also knows some cards by their own names, which are not written here. One of those
    keeps the kind it came with."""
    extra = account.get("extra") if isinstance(account.get("extra"),dict) else {}
    hint = " ".join(string(v) for v in (account.get("name"),*(extra.get(k) for k in ("type","account-type","subtype"))) if truthy(v))
    hint = SPACES.sub(" ",hint).strip(" ").lower()
    if any(w in hint for w in ("credit card","credit_card","creditcard","charge card","line of credit","revolving credit")) \
        or re.search(r"\b(?:card|credit)\b",hint,re.ASCII): return "credit_card"
    if "saving" in hint or "money market" in hint: return "savings"
    if any(w in hint for w in ("checking","chequing","cash management")): return "checking"
    return "other"

def kind(id,account,types,held):
    """The account's subtype: the owner's word, then the bank's, then what is held."""
    subtype = types.get(id) or subtype_of(account)
    return held[id]["subtype"] if subtype=="other" and held.get(id,{}).get("subtype") in TYPES else subtype
def chosen(files):
    """The types that the owner gave to accounts."""
    given = (files.get("analysis-settings") or {}).get("accountTypeOverrides") or {}
    return {k[:500]:v for k,v in list(given.items())[:10000] if v in TYPES}

def identity(value,what):
    if not isinstance(value,str) or not value: raise Problem(f"The bank sent {what} without a text ID")
    return value
def answer(result):
    """The answer's accounts as (ID, account, rows), once every ID in it is known to be one of its kind."""
    if not isinstance(result,dict) or not isinstance(result.get("accounts"),list): raise Problem("The bank did not send an account list")
    accounts,seen,rows_seen = [],set(),set()
    for account in result["accounts"]:
        if not isinstance(account,dict): raise Problem("The bank sent a damaged account")
        remote = identity(account.get("id"),"an account")
        connection = account.get("conn_id")
        if connection is not None and not isinstance(connection,str): raise Problem("The bank sent an account without a text ID")
        id = f"simplefin:{connection or ''}:{remote}"
        if id in seen: raise Problem("The bank sent the same account ID twice")
        seen.add(id)
        rows = account["transactions"] if isinstance(account.get("transactions"),list) else []
        for row in rows:
            if not isinstance(row,dict): raise Problem("The bank sent a damaged transaction")
            key = f"{id}:{identity(row.get('id'),'a transaction')}"
            if key in rows_seen: raise Problem("The bank sent the same transaction ID twice")
            rows_seen.add(key)
        accounts.append((id,account,rows))
    return accounts

def check_history(data,accounts,types,zone,recent):
    """Refuses an answer that could count imported checking history a second time. twins() sees to rows from before recent."""
    imported = [r for r in data["transactions"].values() if r.get("source")=="history-csv"]
    history = {(r.get("accountId"),r.get("date"),rounded(r.get("amount"))) for r in imported}
    covered = {r.get("accountId") for r in imported}
    for id,_,rows in accounts:
        if types.get(id)=="ignore" or id not in covered: continue
        for row in rows:
            if not row["id"].strip(): raise Problem("The bank sent an invalid transaction identity for an account with imported history")
            if truthy(row.get("pending")): continue
            key = f"{id}:{row['id']}"
            date = day(row.get("posted"),zone,day(row.get("transacted_at"),zone))
            if date and date<recent: continue
            amount = -cents(row.get("amount"),"a transaction amount")
            prior = data["transactions"].get(key)
            # Only an unchanged row that was already posted is known not to be the imported one.
            if prior and (prior.get("source"),prior.get("id"),prior.get("accountId"),prior.get("status"),prior.get("date"))==("simplefin",key,id,"posted",date) \
                and rounded(prior.get("amount"))==amount: continue
            if (id,date,amount) in history:
                raise Problem("The bank sent a possible duplicate of imported checking history. Review the import and undo or trim the overlapping batch before retrying")

def renumbered(held,answered,id,remote,institution,name,currency):
    """Whether an account Atlas does not hold looks like one it does, as after a new connection. No mapping is guessed."""
    return any(a.get("source")=="simplefin" and (a.get("remoteAccountId")==remote and a.get("connectionId")!=id[10:-len(remote)-1]
        or other not in answered and (a.get("institution"),a.get("name"),a.get("currency"))==(institution,name,currency)) for other,a in held.items())
def rows_renumbered(held,sent):
    """Whether one account's posted rows came back with the same days and amounts and none with the same ID. Both are
    {ID: row}."""
    if held.keys()&sent.keys(): return False
    a,b = ([(r["date"],rounded(r.get("amount"))) for r in rows.values() if r.get("status")=="posted"] for rows in (held,sent))
    if not a or not b: return False
    first,last = max(min(a)[0],min(b)[0]),min(max(a)[0],max(b)[0])
    a,b = ([x for x in rows if first<=x[0]<=last] for rows in (a,b))
    return min(len(a),len(b))>=5 and sum((Counter(a)&Counter(b)).values())*2>min(len(a),len(b))

def asked(row,start_day):
    """Whether a posted row lies in the time asked for. The owner's day can begin before or after the day of the request."""
    at = row.get("postedAt")
    return (at if isinstance(at,str) else row["date"])>=start_day
def twins(held,new,start_day):
    """The new rows that are held already under another ID, as {new ID: held ID}: the same amount within NEAR days, or WIDE
    for an imported one. Both are {ID: row}. One held row stands for one new row.

    An export can be off by the same number of days throughout. That difference needs two rows from the days asked for, and
    more than no difference explains. A new row outside the days of the export, so counted, is not in it, unless one is left
    for it as far away as two rows inside were."""
    ordinal = lambda r:date.fromisoformat(r["date"]).toordinal()
    first,found,groups = date.fromisoformat(start_day).toordinal(),{},defaultdict(dict)
    for k,r in held.items(): groups[r.get("source")][k] = r
    for source,rows in groups.items():
        most = NEAR if source=="simplefin" else WIDE
        there,days = defaultdict(list),[ordinal(r) for r in rows.values()]
        for k,r in rows.items(): there[rounded(r.get("amount")),ordinal(r)].append(k)
        wanted = defaultdict(list)
        for k,r in new.items():
            if k not in found: wanted[rounded(r.get("amount")),ordinal(r)].append(k)
        common = {far:sum(min(len(keys),len(there.get((n,d+far),()))) for (n,d),keys in wanted.items() if d+far>=first) for far in range(-most,most+1)}
        begins,ends = min(days),max(days)
        off = max(common,key=lambda far:(common[far],-abs(far),far))
        if common[off]<2: off = 0
        near,seen = sorted(common,key=lambda far:(abs(far-off),abs(far),far)),Counter()
        for inside in (True,False):
            for far in near:
                if not inside and seen[far]<2: continue
                for (n,d),keys in wanted.items():
                    if inside!=(begins<=d+off<=ends): continue
                    same = there.get((n,d+far),[])
                    while keys and same: found[keys.pop()] = same.pop(); seen[far] += inside
    return found
def both(data,id,new):
    """Accounts that only statements bring and that hold most of the rows which are new in this one, as [ID, how many, first
    day, last day]. Nothing is removed: they could be two accounts."""
    out,rows = [],defaultdict(dict)
    for k,r in data["transactions"].items():
        if r.get("accountId")!=id and data["accounts"].get(r.get("accountId"),{}).get("source","simplefin")!="simplefin": rows[r["accountId"]][k] = r
    for other,held in rows.items():
        days = [r["date"] for r in held.values()]
        near = {k:r for k,r in new.items() if min(days)<=r["date"]<=max(days)}
        seen = sorted(new[k]["date"] for k in twins(held,near,min(days)))
        if len(seen)>=3 and len(seen)*2>len(near): out.append([other,len(seen),seen[0],seen[-1]])
    return out

def reported(result):
    """The problems the answer reports, each with the bank's own words."""
    raw = result["errlist"] if isinstance(result.get("errlist"),list) else [dict(code="gen.",msg=m) for m in result["errors"]] if isinstance(result.get("errors"),list) else []
    found = []
    for e in raw:
        if e is None: raise Problem("The bank sent a damaged warning")
        e = e if isinstance(e,dict) else {}
        found.append((dict(code=clean(e.get("code"),"gen."),
            connectionId=clean(e["conn_id"]) if truthy(e.get("conn_id")) else None,accountId=clean(e["account_id"]) if truthy(e.get("account_id")) else None),
            clean(e.get("msg") if truthy(e.get("msg")) else e.get("message"))))
    return found
def failing(errors,connection,remote):
    """Whether one of these problems is about this account. One that names no connection could be, and so could any
    connection's when the account names none."""
    return any(e["code"].startswith("gen") or e["code"].startswith("con") and (not e["connectionId"] or not connection or e["connectionId"]==clean(connection))
        or e["code"].startswith("act") and e["accountId"]==remote for e in errors)

def reconcile(data,result,start_day,now,zone,types,warnings):
    """reconcileSimpleFin() as a live sync runs it. Returns what was left out as held already, as [account, ID, new row, held
    row], and what both() found, as [account, ...]."""
    left,double = [],[]
    accounts = answer(result)
    errors = []
    for e,words in reported(result):
        errors.append(e)
        said = LINK.sub("(link removed)",words)
        warnings.append("The bank reports a problem, not shown here" if shape.shaped(said) else said)
    recent = max(start_day,(now.astimezone(timezone.utc).date()-timedelta(days=USUAL)).isoformat())
    check_history(data,accounts,types,zone,recent)
    data["providerErrors"] = errors

    institutions = {}
    for c in result["connections"] if isinstance(result.get("connections"),list) else []:
        if c is None: raise Problem("The bank sent a damaged connection")
        c = c if isinstance(c,dict) else {}
        if c.get("conn_id") in (None,""): continue
        id = identity(c["conn_id"],"a connection")
        institutions[id] = dict(id=id,name=clean(c.get("org_name") if truthy(c.get("org_name")) else c.get("name"),"Financial institution"),
            connectionName=clean(c.get("name"),"Financial institution"),source="simplefin")
    data["institutions"] = institutions

    returned,unsupported = set(),{}
    before = dict(data["transactions"])
    held_accounts = dict(data["accounts"])
    known,answered = held_accounts.keys()|data["unsupportedAccounts"].keys(),{id for id,_,_ in accounts}
    for id,account,rows in accounts:
        if types.get(id)=="ignore": continue
        remote,connection = account["id"],account.get("conn_id") or ""
        subtype = kind(id,account,types,held_accounts)
        place = institutions.get(connection,{}).get("name") or clean(account.get("conn_name"),"Financial institution")
        if id not in known and renumbered(held_accounts,answered,id,remote,place,clean(account.get("name"),"Account"),clean(account.get("currency"),"USD")):
            raise Problem(RENUMBERED)
        try: ledger = dict(ledger=balance(account["balance"])) if "balance" in account else {}
        except Problem:
            if subtype!="other": raise
            ledger = {}      # a fund or a coin that Atlas does not count may have more decimals
        if subtype=="other":
            unsupported[id] = dict(id=id,remoteAccountId=remote,connectionId=connection,institution=place,name=clean(account.get("name"),"Unrecognized account"),
                currency=clean(account.get("currency"),"USD"),**ledger,source="simplefin")
            continue
        returned.add(id)
        available = account.get("available-balance")
        available = dict(available=balance(available)) if available is not None else dict(available=ledger["ledger"]) if ledger else {}
        name = clean(account.get("name"),"Account")
        data["accounts"][id] = dict(id=id,remoteAccountId=remote,connectionId=connection,institution=place,name=name,
            type="credit" if subtype=="credit_card" else "depository",subtype=subtype,currency=clean(account.get("currency"),"USD"),**ledger,**available,
            balanceDate=day(account.get("balance-date"),zone),balanceAt=timestamp(account.get("balance-date")),source="simplefin",updatedAt=iso(now))

        sent = {}
        for row in rows:
            key = f"{id}:{row['id']}"
            n = cents(row.get("amount"),"a transaction amount")
            pending = truthy(row.get("pending"))
            extra = row.get("extra") if isinstance(row.get("extra"),dict) else {}
            data["transactions"][key] = sent[key] = dict(id=key,remoteTransactionId=row["id"],accountId=id,accountSubtype=subtype,amount=str(shape.number(-n)),
                date=day(row.get("posted"),zone,day(row.get("transacted_at"),zone,first_seen(before.get(key),now,zone))),
                postedAt=None if pending else timestamp(row.get("posted")),transactedAt=timestamp(row.get("transacted_at")),
                description=clean(row.get("description"),"Transaction"),counterparty=clean(row.get("description"),"Transaction"),
                category=clean(extra.get("category"),"uncategorized"),type="credit" if n>=0 else "debit",status="pending" if pending else "posted",source="simplefin")

        if id in held_accounts and rows_renumbered({k:r for k,r in before.items() if r.get("source")=="simplefin" and r.get("accountId")==id},sent):
            raise Problem(RENUMBERED)
        # A bank may no longer give old rows when it is asked further back, so only a pending one goes away there.
        inside = lambda r:r.get("source")=="simplefin" and r.get("accountId")==id and (r["date"]>=start_day if r.get("status")=="pending" else r["date"]>=recent and asked(r,start_day))
        gone = [] if failing(errors,connection,remote) else [k for k,r in data["transactions"].items() if inside(r) and k not in sent]
        held = sum(map(inside,before.values()))
        if gone and (not sent or held>=10 and len(gone)*2>held):
            why = "no transactions" if not sent else "too few transactions"
            warnings.append(f"The bank sent {why} for {name[:80]}, so {len(gone)} already here were kept")
            gone = []
        for k in gone: del data["transactions"][k]
        # An older row that is new here may be held under another ID: imported from a file, or numbered anew by the bank.
        old = {k:r for k,r in sent.items() if r["status"]=="posted" and r["date"]<recent and (k not in before or before[k].get("status")=="pending")}
        # Not a newer one of the feed: it can still go away, and the row it stood for would be lost with it.
        others = {k:r for k,r in data["transactions"].items() if r.get("accountId")==id and k not in sent and r.get("status")!="pending"
            and (r.get("source")!="simplefin" or asked(r,start_day) and r["date"]<recent)} if old else {}
        for k,twin in twins(others,old,start_day).items():
            left.append([id,k,sent[k],others[twin]]); del data["transactions"][k]
        double += [[id,*found] for found in both(data,id,{k:r for k,r in sent.items() if r["status"]=="posted" and k not in before and k in data["transactions"]})]
    data["unsupportedAccounts"] = unsupported
    # An account the bank left out may only be gone for now. Its history stays and its balance is marked as old.
    for id,account in data["accounts"].items():
        if account.get("source")=="simplefin" and id not in returned: account["syncMissing"] = True
    return left,double

def snapshot(data,today):
    """recordBalanceSnapshot(), summed exactly."""
    def held(a): return decimal(a.get("available") if blank(a.get("ledger")) else a["ledger"])
    accounts = data["accounts"].values()
    def total(field,value): return sum((held(a) for a in accounts if a.get(field)==value),Decimal(0))
    cash,debt = total("type","depository"),sum((abs(held(a)) for a in accounts if a.get("subtype")=="credit_card"),Decimal(0))
    new = dict(date=today,cashBalance=plain(cash),checkingBalance=plain(total("subtype","checking")),savingsBalance=plain(total("subtype","savings")),
        creditCardDebt=plain(debt),netLiquidPosition=plain(cash-debt))
    data["balanceSnapshots"] = [*(s for s in data["balanceSnapshots"] if s.get("date")!=today),new][-3650:]

def observe_cards(data,stamp):
    """recordCardBalanceObservations(), for the cards this answer updated."""
    added = []
    for a in data["accounts"].values():
        if not (a.get("source")=="simplefin" and a.get("subtype")=="credit_card" and (a.get("updatedAt") or "")>=stamp): continue
        raw = a.get("ledger") if a.get("ledger") is not None else a.get("available")
        if blank(raw) or not NUMBER.fullmatch(string(raw).strip()): continue
        added.append(dict(accountId=a["id"],rawBalance=plain(Decimal(string(raw).strip())),providerBalanceDate=a.get("balanceDate") or None,
            providerBalanceAt=a.get("balanceAt") or None,capturedAt=stamp,source="simplefin",coverage="unknown"))
    again = {e["accountId"] for e in added}
    old = [e for e in data["cardBalanceSnapshots"] if not (e.get("capturedAt")==stamp and e.get("accountId") in again)]
    data["cardBalanceSnapshots"] = [*old,*added][-14600:]

def merge(files,result,start_day,now,zone):
    """(new files, summary). Problem means that the answer must not be applied, and nothing was changed.

    delayedCardReconciliations stays as it was imported. Nothing in Atlas reads it."""
    files = copy.deepcopy(files)
    data = files[DATA] = dict(files.get(DATA) or {})
    for section,empty in EMPTY.items():
        if not data.get(section) or isinstance(empty,list) and not isinstance(data[section],list): data[section] = copy.copy(empty)
    types = chosen(files)
    before,warnings = copy.deepcopy(data["transactions"]),[]
    left,double = reconcile(data,result,start_day,now,zone,types,warnings)
    today,stamp = now.astimezone(zone).date().isoformat(),iso(now)
    snapshot(data,today)
    observe_cards(data,stamp)
    after = data["transactions"]
    missing = sum(truthy(a.get("syncMissing")) for id,a in data["accounts"].items() if types.get(id)!="ignore" and id not in data["unsupportedAccounts"])     # one left out or waiting is not missed
    data["lastSync"] = stamp
    data["lastSyncAttempt"] = dict(startedAt=stamp,finishedAt=stamp,status="warnings" if data["providerErrors"] else "complete",
        accountsReturned=len(result["accounts"]),warningCount=len(data["providerErrors"]),missingAccountCount=missing)
    shape.lay(files)       # What cannot be kept exactly, or looks like a secret, is refused here too.
    return files,dict(accounts=len(result["accounts"]),added=len(after.keys()-before.keys()),
        changed=sum(not shape.same(before[k],after[k]) for k in before.keys()&after.keys()),removed=len(before.keys()-after.keys()),
        missing=missing,unsupported=len(data["unsupportedAccounts"]),warnings=[w[:200] for w in warnings[:10]],left=left,double=double)
