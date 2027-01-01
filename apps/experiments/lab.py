"""Income experiments on paper. Reads files in this folder. Never goes online, buys, posts or sends anything.

  python lab.py                 list every experiment, what continues it and what stops it
  python lab.py arbitrage.csv   work out each item and the verdict so far
"""
import csv, io, json, re, sys
from datetime import date, datetime
from decimal import Decimal, ROUND_CEILING, ROUND_HALF_UP
from pathlib import Path

HERE = Path(__file__).resolve().parent
STAGES = ("paper","waiting","parked","stopped")   # no live stage: real money needs a new decision by Cole
# eBay, most categories, seller without a store. Read 29 December 2026, source in IDEAS.md. Check before each test.
FEE_RATE = Decimal("0.136")
ORDER_FEE = lambda total: 30 if total<=1000 else 40
BUYER_TAX = Decimal("0.08")   # assumed. eBay charges its fee on the buyer's sales tax too
LOWER = Decimal("0.85")
MIN_LEFT, MIN_SOLD = 1000, 3
MONEY = ("Buy price","Buy tax","Sale price","Shipping","Packaging","Travel","Return allowance")
COUNTS = ("Lookup minutes","Handling minutes","Sold in 14 days")
WORDS = ("Item","Condition","Where to buy","Sold price evidence")
COLUMNS = ("ID","Date",*WORDS,*MONEY,*COUNTS)


def dollars(cents):
    return f"{'-' if cents<0 else ''}${abs(cents)//100:,}.{abs(cents)%100:02}"


def fees(sale):
    """Seller fees in cents on a sale price that already includes shipping, rounded up."""
    total = sale*(1+BUYER_TAX)
    return int((total*FEE_RATE).to_integral_value(ROUND_CEILING))+ORDER_FEE(total)


def is_date(text):
    """A date as typed, 2026-12-29, or as Excel saves it, 12/29/2026."""
    for shape in ("%Y-%m-%d","%m/%d/%Y"):
        try: return bool(datetime.strptime(text,shape))
        except ValueError: pass
    return False


def work_out(row):
    """One item. Its problems are listed, and an item with a problem is never a pass."""
    problems,v = [],{}
    for name in ("ID","Date",*WORDS):
        if not (row.get(name) or "").strip(): problems.append(f"{name} is empty")
    when = (row.get("Date") or "").strip()
    if when and not is_date(when): problems.append(f"Date must look like 2026-12-29 or 12/29/2026, not {when!r}")
    for name in (*MONEY,*COUNTS):
        text = (row.get(name) or "").strip()
        if not text: problems.append(f"{name} is empty. Type 0 if it is nothing")
        elif not re.fullmatch(r"[0-9]{1,5}(\.[0-9]{1,2})?" if name in MONEY else r"[0-9]{1,5}",text):
            problems.append(f"{name} must be a plain number, not {text!r}")
        else: v[name] = int(Decimal(text)*100) if name in MONEY else int(text)
    if v.get("Sale price")==0: problems.append("Sale price must be more than 0")
    if v.get("Sale price",0)>750000: problems.append("Sale price is over $7,500, where the fee changes")
    out = dict(id=(row.get("ID") or "").strip(),item=(row.get("Item") or "").strip(),problems=problems,
               lookup=v.get("Lookup minutes"),passed=False)
    if problems: return out
    costs = sum(v[n] for n in MONEY if n!="Sale price")
    low = int((v["Sale price"]*LOWER).to_integral_value(ROUND_HALF_UP))
    out.update(fees=fees(v["Sale price"]),handling=v["Handling minutes"],sold=v["Sold in 14 days"],
               left=v["Sale price"]-fees(v["Sale price"])-costs,left_low=low-fees(low)-costs)
    out["passed"] = out["left"]>=MIN_LEFT and out["left_low"]>0 and out["sold"]>=MIN_SOLD
    return out


def read(path):
    data = Path(path).read_bytes()
    try: text = data.decode("utf-8-sig")
    except UnicodeDecodeError: text = data.decode("cp1252",errors="replace")   # Excel's plain CSV on Windows
    rows = csv.DictReader(io.StringIO(text,newline=""))
    if missing := [c for c in COLUMNS if c not in (rows.fieldnames or [])]:
        raise ValueError(f"The sheet has no column called {', '.join(missing)}")
    items = [work_out(r) for r in rows if any(isinstance(v,str) and v.strip() for v in r.values())]
    ids = [i["id"] for i in items if i["id"]]
    if twice := sorted({i for i in ids if ids.count(i)>1}):
        raise ValueError(f"The same ID is used twice: {', '.join(twice)}")
    return items


def verdict(items,limits,today):
    """keep going, stop or promising, with the reason."""
    # Only the first 20 finished items count, so a failed test cannot be rescued by adding more.
    done = [i for i in items if not i["problems"]][:limits["items"]]
    good = [i for i in done if i["passed"]]
    # Every lookup counts, also for rejected items. Handling counts only for items worth handling.
    lookup = sum(i["lookup"] or 0 for i in items)
    unknown = [i["id"] or "an item without an ID" for i in items if i["lookup"] is None]
    minutes = lookup+sum(i["handling"] for i in good)
    hourly = sum(i["left"] for i in good)*60//max(minutes,1)      # no time at all counts as a minute: money made in none is not $0 an hour
    out = dict(done=len(done),passes=len(good),lookup=lookup,hourly=hourly)
    def say(answer,why): return dict(out,answer=answer,why=why)
    need,enough = limits["items"],limits["passes"]
    if len(good)+max(0,need-len(done))<enough:
        return say("stop",f"{enough} passes can no longer be reached")
    if len(done)<need:
        if out["lookup"]>=limits["lookup_minutes"]: return say("stop",f"the {limits['lookup_minutes']} lookup minutes are used up")
        if today>date.fromisoformat(limits["end_date"]): return say("stop",f"the end date, {limits['end_date']}, has passed")
        return say("keep going",f"{need-len(done)} more items to finish")
    target = limits["hourly_dollars"]*100
    if hourly<target: return say("stop",f"{dollars(hourly)} an hour is below {dollars(target)}")
    if unknown: return say("keep going",f"the lookup minutes are missing for {', '.join(unknown)}")
    return say("promising","every rule is met. Only Cole can decide to buy anything")


def check(register):
    """What is wrong with the register, in words. An empty list means nothing."""
    out,ids = [],[e.get("id") for e in register]
    for e in register:
        name = e.get("id") or "An experiment without an id"
        if not e.get("id"): out.append(f"{name}: give it one")
        if not isinstance(e.get("results"),list): out.append(f"{name}: results must be a list, empty at first")
        if ids.count(e.get("id"))>1: out.append(f"{name}: the id is used twice")
        if e.get("stage") not in STAGES: out.append(f"{name}: the stage must be one of {', '.join(STAGES)}")
        if type(e.get("budget_dollars")) is not int or e["budget_dollars"]!=0: out.append(f"{name}: the budget must be 0")
        for key in ("name","question","continue_if","stop_if","next_step"):
            if not str(e.get(key) or "").strip(): out.append(f"{name}: {key} is empty")
        if e.get("stage")=="stopped" and not e.get("results"): out.append(f"{name}: a stopped experiment needs a result")
    if len([e for e in register if e.get("stage")=="paper"])>1: out.append("Only one experiment can be in the paper stage")
    return out


def main(args):
    register = json.loads((HERE/"register.json").read_text("utf8"))
    if wrong := check(register): sys.exit("\n".join(wrong))
    if not args:
        for e in register:
            print(f"{e['name']} ({e['id']})\n  Stage: {e['stage']}\n  Question: {e['question']}\n  Continue if: {e['continue_if']}\n"
                  f"  Stop if: {e['stop_if']}\n  Next: {e['next_step']}")
            for r in e["results"]: print(f"  Result {r['date']}: {r['text']}")
            print()
        return
    try: items = read(args[0])
    except (OSError,ValueError,csv.Error) as error: sys.exit(str(error))
    for i in items:
        if i["problems"]: print(f"{i['id'] or '?'} {i['item']}: not finished. {'. '.join(i['problems'])}"); continue
        print(f"{i['id']} {i['item']}: {'PASS' if i['passed'] else 'no'}. {dollars(i['left'])} left after {dollars(i['fees'])} fees, "
              f"{dollars(i['left_low'])} if it sells for 15% less, {i['sold']} sold in 14 days")
    limits = next(e["limits"] for e in register if e["id"]=="arbitrage-01")
    v = verdict(items,limits,date.today())
    print(f"\n{v['done']} of {limits['items']} finished, {v['passes']} passed, {v['lookup']} lookup minutes, {dollars(v['hourly'])} an hour"
          f"\nVerdict: {v['answer']}, because {v['why']}.")


if __name__=="__main__":
    main(sys.argv[1:])
