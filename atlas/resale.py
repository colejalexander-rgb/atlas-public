"""The retail arbitrage test on the owner's page, one item at a time (INCOME-02).

The rules, fees and limits are apps/experiments/lab.py and register.json, used unchanged, so the page and `python lab.py`
give one answer. Atlas asks no marketplace or shop for anything: the owner looks each sold price up and types it.
Only the owner's sign-in reads or writes these records. What was typed is kept as typed, and lab.py reads it.
"""
import importlib.util, json, re
from datetime import date
from decimal import Decimal, ROUND_CEILING
from pathlib import Path
from typing import Annotated
from fastapi import APIRouter, Header
from pydantic import AfterValidator, Field
from core import Request, Rev, Strict, authenticate, fail, mutate, store

def load():
    spec = importlib.util.spec_from_file_location("lab",Path(__file__).resolve().parent.parent/"apps/experiments"/"lab.py")
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module
lab = load()
LIMITS = next(e["limits"] for e in json.loads((lab.HERE/"register.json").read_text("utf8")) if e["id"]=="arbitrage-01")

router = APIRouter(prefix="/v1/resale")
# Each of these starts as the usual cost, and can differ for one item.
USUAL = ("tax","shipping","packaging","travel","returns","handling")
ENTRIES = ("name","condition","place","price","sold_price","sold",*USUAL,"lookup")
# The column lab.py reads each entry from, and what the page calls it. Sales tax is a percent here, so it is worked out first.
COLUMN = dict(name="Item",condition="Condition",place="Where to buy",price="Buy price",sold_price="Sale price",sold="Sold in 14 days",
    shipping="Shipping",packaging="Packaging",travel="Travel",returns="Return allowance",lookup="Lookup minutes",handling="Handling minutes")
CALLED = {"Item":"Item","Condition":"Condition","Where to buy":"Shop","Buy price":"Price in the shop","Sale price":"Low sold price","Sold in 14 days":"Sold in 14 days",
    "Shipping":"Shipping","Packaging":"Packaging","Travel":"Travel","Return allowance":"Return allowance","Lookup minutes":"Lookup minutes","Handling minutes":"Handling minutes"}
MONEY = r"[0-9]{1,5}(\.[0-9]{1,2})?"       # the shapes lab.py accepts
COUNT = r"[0-9]{1,5}"
PERCENT = r"100|[0-9]{1,2}(\.[0-9]{1,3})?"

def tables(c):
    c.execute("""CREATE TABLE IF NOT EXISTS resale_about(id INTEGER PRIMARY KEY CHECK(id=1), revision INTEGER NOT NULL, tax TEXT NOT NULL DEFAULT '',
        shipping TEXT NOT NULL DEFAULT '', packaging TEXT NOT NULL DEFAULT '', travel TEXT NOT NULL DEFAULT '', returns TEXT NOT NULL DEFAULT '', handling TEXT NOT NULL DEFAULT '')""")
    c.execute("INSERT OR IGNORE INTO resale_about(id,revision) VALUES(1,1)")      # no usual cost is assumed: empty is not zero
    # finished is the order in which an item first had everything, which is the order the test counts it in.
    c.execute("""CREATE TABLE IF NOT EXISTS resale_items(seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT UNIQUE NOT NULL, revision INTEGER NOT NULL, day TEXT NOT NULL,
        name TEXT NOT NULL, condition TEXT NOT NULL, place TEXT NOT NULL, price TEXT NOT NULL, sold_price TEXT NOT NULL, sold TEXT NOT NULL, tax TEXT NOT NULL,
        shipping TEXT NOT NULL, packaging TEXT NOT NULL, travel TEXT NOT NULL, returns TEXT NOT NULL, handling TEXT NOT NULL, lookup TEXT NOT NULL,
        finished INTEGER, taken INTEGER NOT NULL DEFAULT 0, turn INTEGER NOT NULL DEFAULT 0, since INTEGER)""")

def real_day(text):
    if date.fromisoformat(text).isoformat()!=text: raise ValueError("Write the day as YYYY-MM-DD")
    return text
Day = Annotated[str,Field(pattern=r'^\d{4}-\d\d-\d\d$'),AfterValidator(real_day)]
ItemId = Annotated[str,Field(pattern=r'^[A-Za-z0-9_-]{1,64}$')]
Typed = Annotated[str,Field(max_length=12)]
Words = Annotated[str,Field(max_length=80)]
LAST = 100000      # the highest turn a form can send. A change sets one above it, so no send of the first form lands after it

class Costs(Strict):
    tax:Typed=""
    shipping:Typed=""
    packaging:Typed=""
    travel:Typed=""
    returns:Typed=""
    handling:Typed=""
class Entries(Costs):
    name:Annotated[str,Field(max_length=120)]=""
    condition:Words=""
    place:Words=""
    price:Typed=""
    sold_price:Typed=""
    sold:Typed=""
    lookup:Typed=""
class Usual(Rev,Costs): pass
class NewItem(Request,Entries):
    id:ItemId
    day:Day
    turn:int=Field(default=0,ge=0,le=LAST)        # which send of its form this is, so that a late one changes nothing
    since:int|None=Field(default=None,ge=0,le=10**10)   # with the lookup link: when its clock started, in case the page is reloaded
class ChangedItem(Rev,Entries): pass
class Taken(Request): taken:bool

def tax_on(price,percent):
    """The sales tax in dollars as lab.py reads it, rounded up to a whole cent. Empty while either is unknown."""
    if not (re.fullmatch(MONEY,price) and re.fullmatch(PERCENT,percent)): return ""
    cents = int((Decimal(price)*Decimal(percent)).to_integral_value(ROUND_CEILING))      # dollars times percent is cents
    return f"{cents//100}.{cents%100:02}"

def tax_problem(percent):
    if not percent: return "Sales tax is empty. Type 0 if it is nothing"
    if not re.fullmatch(PERCENT,percent): return f"Sales tax must be a percent from 0 to 100, not {percent!r}"

def work_out(item):
    """One item through lab.work_out, with its problems in the words of the page."""
    row = {column:item[key] for key,column in COLUMN.items()}
    row.update({"ID":item["name"] or f"item {item['seq']}","Date":item["day"],"Buy tax":tax_on(item["price"],item["tax"]),
        "Sold price evidence":"eBay sold items, looked up by hand"})
    out = lab.work_out(row)
    problems = []
    for text in out["problems"]:
        if text.startswith("Buy tax "): continue       # said as Sales tax below, or the price already says why
        column = next((c for c in CALLED if text.startswith(c+" ")),None)
        problems.append(CALLED[column]+text[len(column):] if column else text)
    if said := tax_problem(item["tax"]): problems.append(said)
    out["problems"] = problems
    return out,row["Buy tax"]

LESS = f"{round((1-lab.LOWER)*100)}% less"

def answer(out):
    """Worth it or not, in words, from what lab.py worked out."""
    if out["problems"]: return "Not finished",list(out["problems"])
    left,low,sold,money,less = out["left"],out["left_low"],out["sold"],lab.dollars,LESS
    if out["passed"]:
        return f"Worth it: {money(left)} left",[f"At least {money(lab.MIN_LEFT)} is left, something is still left if it sells for {less}, and {sold} sold in 14 days"]
    why = []
    if left<lab.MIN_LEFT: why.append(f"At least {money(lab.MIN_LEFT)} has to be left")
    if low<=0: why.append(f"If it sells for {less}, "+("nothing is left" if not low else f"you lose {money(-low)}"))
    if sold<lab.MIN_SOLD: why.append(f"{sold or 'None'} sold in 14 days, and at least {lab.MIN_SOLD} are needed")
    if left<0: headline = f"No: you would lose {money(-left)}"
    elif left<lab.MIN_LEFT: headline = f"No: only {money(left)} left"
    elif sold<lab.MIN_SOLD: headline = f"No: {money(left)} left, but it sells too slowly"
    else: headline = f"No: {money(left)} left, but a lower sale leaves nothing"
    return headline,why

def usual(c):
    revision,*values = c.execute(f"SELECT revision,{','.join(USUAL)} FROM resale_about").fetchone()
    return dict(revision=revision,**dict(zip(USUAL,values)))

FIELDS = ("seq","id","revision","day",*ENTRIES,"finished","taken","turn","since")
def items(c,where="",*given):
    return [dict(zip(FIELDS,row)) for row in c.execute(f"SELECT {','.join(FIELDS)} FROM resale_items {where} ORDER BY seq",given)]

def view(c,today):
    """Every item with its answer, the newest first, and the verdict on the test so far."""
    held = items(c)
    worked = {i["seq"]:work_out(i) for i in held}
    # lab.verdict counts the first finished items of the list it is given, so they go in the order they were finished.
    order = sorted(held,key=lambda i:(i["finished"] is None,i["finished"] or 0,i["seq"]))
    verdict = lab.verdict([worked[i["seq"]][0] for i in order],LIMITS,date.fromisoformat(today))
    if verdict["answer"]=="promising": verdict["why"] = "every rule is met. Only you decide to buy anything"
    counted = {i["seq"]:n for n,i in enumerate([i for i in order if not worked[i["seq"]][0]["problems"]],1)}
    shown = []
    for i in reversed(held):
        out,tax = worked[i["seq"]]
        headline,reasons = answer(out)
        n = counted.get(i["seq"])
        shown.append(dict({k:i[k] for k in ("id","revision","day","since",*ENTRIES)},taken=bool(i["taken"]),finished=n is not None,
            number=n,counts=n is not None and n<=LIMITS["items"],passed=out["passed"],headline=headline,reasons=reasons,
            tax_amount=tax,fees=out.get("fees"),left=out.get("left"),left_low=out.get("left_low"),
            low_says=None if out["problems"] else f"{lab.dollars(out['left_low'])} left" if out["left_low"]>=0 else f"a loss of {lab.dollars(-out['left_low'])}"))
    return dict(today=today,usual=usual(c),items=shown,verdict=verdict,limits=LIMITS,less=LESS)

def written(result,today):
    """What was written, and with a day given the test as it now stands, so a poor connection needs one answer and not two.
    The test is added here, outside the request log and the audit, which keep only what was written."""
    if today is None: return result
    with store(False) as c: return dict(result,view=view(c,today))

@router.get("")
def read(today:Day,authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner")
        return view(c,today)

@router.post("/usual")
def save_usual(req:Usual,today:Day|None=None,authorization:str|None=Header(None)):
    def op(c,actor):
        if usual(c)["revision"]!=req.revision: fail(409,"The usual costs changed somewhere else. Refresh first")
        given = req.model_dump(include=set(USUAL))
        for key,value in given.items():
            shape,kind = (PERCENT,"a percent from 0 to 100") if key=="tax" else (COUNT,"whole minutes") if key=="handling" else (MONEY,"a plain number")
            if value and not re.fullmatch(shape,value): fail(422,f"{'Sales tax' if key=='tax' else CALLED[COLUMN[key]]} must be {kind}, not {value!r}")
        c.execute(f"UPDATE resale_about SET revision=revision+1,{','.join(k+'=?' for k in USUAL)}",[given[k] for k in USUAL])
        return usual(c)
    return written(mutate(authorization,"owner","resale:usual",req,op),today)

def keep(c,old,new):
    """Save an item's entries, new or changed, and give it its place in the count once it has everything."""
    problems = work_out(new)[0]["problems"]
    finished = old and old["finished"]
    # Emptying a counted item would drop it, and let a later and better one take its place.
    if finished and problems: fail(422,"This item already counts, so it cannot lose a figure. "+". ".join(problems))
    if not finished and not problems: finished = c.execute("SELECT coalesce(max(finished),0)+1 FROM resale_items").fetchone()[0]
    c.execute(f"UPDATE resale_items SET revision=revision+?,{','.join(k+'=?' for k in ENTRIES)},finished=? WHERE seq=?",
              [int(bool(old)),*[new[k] for k in ENTRIES],finished,new["seq"]])

@router.post("/items")
def add(req:NewItem,today:Day|None=None,authorization:str|None=Header(None)):
    def op(c,actor):
        new = req.model_dump(include=set(ENTRIES))
        if not any(new[k] for k in ("name","condition","place","price","sold_price","sold")): fail(422,"Type something about the item first")
        # The page makes the ID once. Sent again after a lost answer, it is the same item and never a second one.
        if found := items(c,"WHERE id=?",req.id):
            old = found[0]
            differs = any(old[k]!=new[k] for k in ENTRIES)
            if old["turn"]>LAST and differs: fail(409,"This item was changed after it was first sent. Close this form and press Change on it in the list")
            if old["turn"]<=req.turn:      # an earlier send that arrives late changes nothing
                if differs: keep(c,old,dict(old,**new))
                c.execute("UPDATE resale_items SET turn=?,since=? WHERE seq=?",(req.turn,req.since,old["seq"]))
            return dict(id=req.id,added=False)
        seq = c.execute(f"INSERT INTO resale_items(id,revision,day,turn,since,{','.join(ENTRIES)}) VALUES(?,1,?,?,?,{','.join('?'*len(ENTRIES))})",
                        [req.id,req.day,req.turn,req.since,*[new[k] for k in ENTRIES]]).lastrowid
        keep(c,None,dict(new,seq=seq,day=req.day))
        return dict(id=req.id,added=True)
    return written(mutate(authorization,"owner","resale:add",req,op),today)

@router.post("/items/{id}")
def change(id:ItemId,req:ChangedItem,today:Day|None=None,authorization:str|None=Header(None)):
    def op(c,actor):
        if not (found := items(c,"WHERE id=?",id)): fail(404,"No such item")
        old = found[0]
        if old["revision"]!=req.revision: fail(409,"This item changed somewhere else. Refresh first")
        keep(c,old,dict(old,**req.model_dump(include=set(ENTRIES))))
        c.execute("UPDATE resale_items SET turn=?,since=NULL WHERE seq=?",(LAST+1,old["seq"]))
        return dict(id=id)
    return written(mutate(authorization,"owner",f"resale:item:{id}",req,op),today)

@router.post("/items/{id}/taken")
def take_out(id:ItemId,req:Taken,today:Day|None=None,authorization:str|None=Header(None)):
    """Marks an item as taken out of the list, or puts it back. It still counts in the test."""
    def op(c,actor):
        if not items(c,"WHERE id=?",id): fail(404,"No such item")
        c.execute("UPDATE resale_items SET taken=? WHERE id=?",(req.taken,id))
        return dict(id=id,taken=req.taken)
    return written(mutate(authorization,"owner",f"resale:item:{id}:taken",req,op),today)
