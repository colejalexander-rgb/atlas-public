"""The owner's income experiments: their limits, their records and the verdict so far (INCOME-04).

The rules are apps/experiments/shared.py, used unchanged. Retail arbitrage is the first experiment: its records stay in
resale.py and are only read here. Nothing here spends, buys, posts, sends or asks anyone anything, and there is no
budget to set. Only the owner's sign-in reads or writes these.
"""
import importlib.util, json, sys
from datetime import date, datetime, timedelta, timezone
from typing import Annotated, Literal
from fastapi import APIRouter, Header
from pydantic import Field
import core, gig, resale
from core import Request, Rev, authenticate, fail, mutate, stamp, store
from resale import Day, ItemId

def load():
    sys.modules.setdefault("lab",resale.lab)      # shared.py reads its rules from the same lab.py as resale.py
    spec = importlib.util.spec_from_file_location("shared_rules",resale.lab.HERE/"shared.py")
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module
shared = load()
REGISTER = json.loads((resale.lab.HERE/"register.json").read_text("utf8"))
FIRST = shared.arbitrage(next(e for e in REGISTER if e["id"]=="arbitrage-01"))
TAKEN = {e["id"] for e in REGISTER}

router = APIRouter(prefix="/v1/income")
MOST,MOST_RECORDS = 50,2000
TEXTS = ("name","question","continue_if","stop_if","next_step")
LIMITS = ("records","passes","minutes","hourly_dollars","end_date")
RULED = ("question","continue_if","stop_if",*LIMITS)
FIGURES = ("day","source","passed","left","minutes","later","spent","note")

def tables(c):
    c.execute("""CREATE TABLE IF NOT EXISTS income_plans(id TEXT PRIMARY KEY, revision INTEGER NOT NULL, stage TEXT NOT NULL, round INTEGER NOT NULL DEFAULT 1, needs_owner INTEGER NOT NULL,
        name TEXT NOT NULL, question TEXT NOT NULL, continue_if TEXT NOT NULL, stop_if TEXT NOT NULL, next_step TEXT NOT NULL,
        records INTEGER, passes INTEGER, minutes INTEGER, hourly_dollars INTEGER, end_date TEXT, started TEXT, ended TEXT, outcome TEXT)""")
    # rules is the mark of the rules a record was made under. Money is in cents. left_cents, because LEFT is a word of SQL.
    c.execute("""CREATE TABLE IF NOT EXISTS income_records(seq INTEGER PRIMARY KEY AUTOINCREMENT, plan TEXT NOT NULL, id TEXT NOT NULL, revision INTEGER NOT NULL, rules TEXT NOT NULL,
        by TEXT NOT NULL, day TEXT NOT NULL, source TEXT NOT NULL, passed INTEGER NOT NULL, left_cents INTEGER, minutes INTEGER NOT NULL, later INTEGER NOT NULL,
        spent INTEGER NOT NULL, note TEXT NOT NULL, UNIQUE(plan,id))""")
    # The three places of the comparison (INCOME-08). Money is in cents, and NULL is not known, which is not zero.
    c.execute("""CREATE TABLE IF NOT EXISTS income_compare(slot TEXT PRIMARY KEY, revision INTEGER NOT NULL, plan TEXT NOT NULL, name TEXT NOT NULL, demand TEXT NOT NULL,
        uncertainty TEXT NOT NULL, next_test TEXT NOT NULL, stop_if TEXT NOT NULL, first_days INTEGER, minutes INTEGER, money_cents INTEGER, costs_cents INTEGER,
        stop_met INTEGER NOT NULL, choice TEXT NOT NULL, day TEXT NOT NULL)""")

Words = Annotated[str,Field(max_length=400)]
Name = Annotated[str,Field(min_length=1,max_length=120)]
Minutes = Annotated[int,Field(strict=True,ge=0,le=10000)]
Cents = Annotated[int,Field(strict=True,ge=-10**8,le=10**8)]

class Written(Request):
    """What the owner writes down. All but the name may wait until the start."""
    name:Name
    question:Words=""
    continue_if:Words=""
    stop_if:Words=""
    next_step:Words=""
    needs_owner:Annotated[bool,Field(strict=True)]=True
    records:int|None=Field(default=None,strict=True,ge=1,le=1000)
    passes:int|None=Field(default=None,strict=True,ge=1,le=1000)
    minutes:int|None=Field(default=None,strict=True,ge=1,le=10000)
    hourly_dollars:int|None=Field(default=None,strict=True,ge=1,le=10000)
    end_date:Day|None=None
class NewPlan(Written): id:ItemId
class ChangedPlan(Rev,Written): new_round:Annotated[bool,Field(strict=True)]=False
class Stage(Rev):
    stage:Literal["idea","parked","paper","stopped"]
    outcome:Words=""
class Figures(Request):
    day:Day
    source:Annotated[str,Field(min_length=1,max_length=200)]
    passed:Annotated[bool,Field(strict=True)]
    minutes:Minutes
    left:Cents|None=None                                  # cents after all costs, where the experiment has money figures
    later:Minutes=0
    spent:Annotated[int,Field(strict=True,ge=0,le=10**8)]=0      # cents really paid. Any at all stops the test
    note:Words=""
class NewRecord(Figures): id:ItemId
class ChangedRecord(Rev,Figures): pass

PLAN = ("id","revision","stage","round","needs_owner",*TEXTS,*LIMITS,"started","ended","outcome")
def plans(c,where="",*given):
    return [dict(p,needs_owner=bool(p["needs_owner"])) for p in (dict(zip(PLAN,row)) for row in c.execute(f"SELECT {','.join(PLAN)} FROM income_plans {where} ORDER BY rowid",given))]
def find(c,id):
    if id in TAKEN: fail(409,"This one is written in Atlas's own files. It cannot be changed here")
    return next(iter(plans(c,"WHERE id=?",id)),None) or fail(404,"No such experiment")
HELD = ("seq","id","revision","rules","by","day","source","passed","left","minutes","later","spent","note")
def records(c,id):
    names = ",".join("left_cents" if n=="left" else n for n in HELD)
    return [dict(r,passed=bool(r["passed"])) for r in (dict(zip(HELD,row)) for row in c.execute(f"SELECT {names} FROM income_records WHERE plan=? ORDER BY seq",(id,)))]

def form(p):
    """An experiment as shared.py reads it, as if on paper. A limit that is not set is left out, so that it is missed."""
    return dict(id=p["id"],name=p["name"],stage="paper",budget_dollars=0,needs_owner=p["needs_owner"],results=[],round=p["round"],next_step=p["next_step"] or "Add a record",
        question=p["question"],continue_if=p["continue_if"],stop_if=p["stop_if"],limits={k:p[k] for k in LIMITS if p[k] is not None})
def lacking(p): return [text.removeprefix(p["id"]+": ") for text in shared.check([form(p)])]
def looked_up(c):
    """The arbitrage items as records, in the order they were finished, as resale.view counts them."""
    out = []
    for i in sorted(resale.items(c),key=lambda i:(i["finished"] is None,i["finished"] or 0,i["seq"])):
        worked = resale.work_out(i)[0]
        out.append(shared.from_item(dict(worked,id=i["id"]),{"Date":i["day"],"Sold price evidence":"eBay sold items, looked up by hand"},shared.mark(FIRST)))
    return out
def verdict(c,p,today): return shared.verdict(form(p),records(c,p["id"]),date.fromisoformat(today))
def running(c,p,today): return p["stage"]=="paper" and verdict(c,p,today)["answer"]=="keep going"

def fits(c,id,today):
    """Refuse when the experiments on paper without an answer, this one among them, are more than there is room for."""
    first = dict(FIRST,needs_owner=True)
    on = [first] if FIRST["stage"]=="paper" and shared.verdict(FIRST,looked_up(c),date.fromisoformat(today))["answer"]=="keep going" else []
    on += [form(p) for p in plans(c) if running(c,p,today)]
    mine = next((p for p in on if p["id"]==id),None)
    if not mine: return
    same = [p for p in on if p["needs_owner"]==mine["needs_owner"]]
    if len(same)>(most := shared.ROOM[mine["needs_owner"]]):
        fail(409,f"Only {most} that {'needs' if mine['needs_owner'] else 'do not need'} your time can run at once. Running now: {', '.join(p['name'] for p in same if p is not mine)}")

def show(c,today):
    out = []
    for e in REGISTER:
        first = e["id"]==FIRST["id"]
        out.append(dict({k:e[k] for k in ("id","name","stage",*TEXTS[1:])},own=False,revision=None,needs_owner=True,started=None,ended=None,lacking=[],
            limits={k:FIRST["limits"].get(k) for k in LIMITS} if first else None,outcome="; ".join(r["text"] for r in e["results"]) or None,
            verdict=shared.verdict(FIRST,looked_up(c),date.fromisoformat(today)) if first else None,page="resale" if first else None))
    for p in plans(c):
        out.append(dict({k:p[k] for k in PLAN if k not in LIMITS},own=True,limits={k:p[k] for k in LIMITS},page=None,
            lacking=lacking(p) if p["stage"] in ("idea","parked") else [],
            # A stopped one keeps the verdict of the day it ended.
            verdict=verdict(c,p,p["ended"] if p["stage"]=="stopped" else today) if p["started"] else None))
    return dict(today=today,experiments=out,room=dict(yours=shared.ROOM[True],alone=shared.ROOM[False]))

# ---- The comparison (INCOME-08) ----
# Three places, and what each would bring in on paper. Nothing here is money: only a press on the page puts a figure
# into the Finance what-if, which keeps nothing either.
SLOTS = ("experiment","gig","idea")
SIDE = ("plan","name","demand","uncertainty","next_test","stop_if","first_days","minutes","money","costs","stop_met","choice")
COLUMNS = tuple({"money":"money_cents","costs":"costs_cents"}.get(k,k) for k in SIDE)
GIG_DAYS,OLD_DAYS = 56,30

class Side(Request):
    revision:Annotated[int,Field(strict=True,ge=0)]      # 0 where nothing was saved yet
    plan:Annotated[str,Field(max_length=64)]=""
    name:Annotated[str,Field(max_length=120)]=""
    demand:Words=""
    uncertainty:Words=""
    next_test:Words=""
    stop_if:Words=""
    first_days:int|None=Field(default=None,strict=True,ge=0,le=999)
    minutes:int|None=Field(default=None,strict=True,ge=0,le=100000)
    money:int|None=Field(default=None,strict=True,ge=0,le=10**8)
    costs:int|None=Field(default=None,strict=True,ge=0,le=10**8)
    stop_met:Annotated[bool,Field(strict=True)]=False
    choice:Literal["","go","wait","drop"]=""
    checked:Annotated[bool,Field(strict=True)]=False      # the owner looked at the figures again today

def sides(c):
    out = {s:dict(dict.fromkeys(SIDE),revision=0,day=None,stop_met=False,plan="",name="",demand="",uncertainty="",next_test="",stop_if="",choice="") for s in SLOTS}
    for slot,revision,day,*values in c.execute(f"SELECT slot,revision,day,{','.join(COLUMNS)} FROM income_compare"):
        row = dict(zip(SIDE,values))
        out[slot] = dict(row,stop_met=bool(row["stop_met"]),revision=revision,day=day)
    return out

def recorded_gig(c,today):
    """What GigCheck's shifts of the last weeks left an hour, after its car costs and before tax."""
    since = (date.fromisoformat(today)-timedelta(days=GIG_DAYS-1)).isoformat()
    rows = [r for r in gig.shifts(c) if since<=r["day"]<=today]
    net,minutes = sum(r["net_cents"] for r in rows),sum(r["minutes"] for r in rows)
    return dict(shifts=len(rows),since=since,hourly=net*60//minutes) if minutes else None

def weigh(c,slot,side,experiments,today):
    """One place with what it comes to: blocked by a stop rule, inconclusive, or comparable."""
    linked = next((e for e in experiments if e["id"]==side["plan"]),None) if slot=="experiment" else None
    v = linked and linked["verdict"]
    recorded = recorded_gig(c,today) if slot=="gig" else None
    money,costs,demand,used = side["money"],side["costs"],side["demand"],False
    # Only where nothing was typed, so that a typed figure always wins.
    if recorded and money is None and side["minutes"]:
        money,costs,used = recorded["hourly"]*side["minutes"]//60,costs or 0,True      # a losing log stays a loss
        demand = demand or f"{recorded['shifts']} GigCheck shifts"
    name = side["name"] or (linked and linked["name"]) or ""
    lacking = [text for text,missing in (("its name",not name),("evidence that someone pays",not demand),("a stop rule",not side["stop_if"]),
        ("the money it would bring in",money is None),("its costs",costs is None),("your time",not side["minutes"])) if missing]
    # One the owner ended before it was promising goes no further either.
    ended = bool(linked and linked["stage"]=="stopped" and not (v and v["answer"]=="promising"))
    failed = side["stop_met"] or ended or bool(v and v["answer"]=="stop")
    why = ([*(["You marked its stop rule as met."] if side["stop_met"] else []),*([f"You ended the experiment: {linked['outcome'] or 'no outcome is written'}."] if ended else [f"The experiment stopped: {v['why']}."] if v and v["answer"]=="stop" else [])] if failed
           else [f"Missing: {', '.join(lacking)}."] if lacking else [])
    state = "blocked" if failed else "inconclusive" if lacking else "comparable"
    net = money-costs if state=="comparable" else None
    old = (date.fromisoformat(today)-date.fromisoformat(side["day"])).days if side["day"] else None
    return dict(side,slot=slot,name=name,state=state,why=why,net=net,# From the shifts alone it is their own rate, not one rounded down a second time.
        hourly=None if net is None else recorded["hourly"] if used and not costs else net*60//side["minutes"],from_shifts=used and state=="comparable",
        preview=dict(cents=net,days=side["first_days"]) if net and net>0 and side["first_days"] is not None else None,old=old if old is not None and old>OLD_DAYS else None,recorded=recorded,
        experiment=v and dict(answer=v["answer"],why=v["why"],done=v["done"],hourly=v["hourly"] if v["passes"] and v["minutes"] else None))

def compared(c,today):
    experiments = show(c,today)["experiments"]
    return dict(today=today,experiments=[dict(id=e["id"],name=e["name"]) for e in experiments],
        slots=[weigh(c,slot,side,experiments,today) for slot,side in sides(c).items()])

@router.get("/compare")
def read_compare(today:Day,authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner")
        return compared(c,today)

@router.post("/compare/{slot}")
def save_side(slot:Literal["experiment","gig","idea"],req:Side,today:Day,authorization:str|None=Header(None)):
    def op(c,actor):
        near(today)
        was = sides(c)[slot]
        if was["revision"]!=req.revision: fail(409,"This changed somewhere else. Refresh first")
        new = {k:getattr(req,k) for k in SIDE}
        if slot!="experiment": new["plan"] = ""
        experiments = show(c,today)["experiments"]
        if new["plan"] and new["plan"] not in {e["id"] for e in experiments}: fail(404,"No such experiment")
        if new["choice"]=="go" and weigh(c,slot,dict(new,day=today),experiments,today)["state"]=="blocked": fail(409,"A stop rule has failed, so it cannot go on. Choose wait or drop")
        # The day is when the figures were typed or looked at again. Words, a choice or a tick leave their age.
        day = was["day"] if was["day"] and not req.checked and all(was[k]==new[k] for k in ("money","costs","minutes","first_days")) else today
        c.execute(f"INSERT OR REPLACE INTO income_compare(slot,revision,day,{','.join(COLUMNS)}) VALUES({','.join('?'*(len(COLUMNS)+3))})",(slot,req.revision+1,day,*new.values()))
        return dict(slot=slot,revision=req.revision+1)
    return mutate(authorization,"owner",f"income:compare:{slot}",req,op)

@router.get("")
def read(today:Day,authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner")
        return show(c,today)

@router.get("/{id}/records")
def read_records(id:ItemId,authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner")
        now = shared.mark(form(find(c,id)))
        return dict(id=id,records=[dict({k:v for k,v in r.items() if k not in ("seq","rules")},counts=r["rules"]==now) for r in reversed(records(c,id))])

def near(today):
    """Refuse a write whose day is not today's anywhere on Earth, so that a wrong clock cannot make room or end a test."""
    here = datetime.fromtimestamp(core.now(),timezone.utc).date()
    if abs(date.fromisoformat(today)-here)>timedelta(days=1): fail(422,"This device's date differs from Atlas's. Set it right first")
def current(c,id,revision,today):
    near(today)
    p = find(c,id)
    if p["revision"]!=revision: fail(409,"This experiment changed somewhere else. Refresh first")
    if p["stage"]=="stopped": fail(409,"This experiment has ended. Its rules and records stay as they are")
    return p

@router.post("")
def add(req:NewPlan,authorization:str|None=Header(None)):
    def op(c,actor):
        if req.id in TAKEN or plans(c,"WHERE id=?",req.id): fail(409,"There is an experiment with this ID already")
        if len(plans(c))>=MOST: fail(409,f"At most {MOST} experiments can be kept")
        names = ("needs_owner",*TEXTS,*LIMITS)
        c.execute(f"INSERT INTO income_plans(id,revision,stage,{','.join(names)}) VALUES(?,1,'idea',{','.join('?'*len(names))})",[req.id,*[getattr(req,k) for k in names]])
        return dict(id=req.id,revision=1)
    return mutate(authorization,"owner","income:add",req,op)

@router.post("/{id}")
def change(id:ItemId,req:ChangedPlan,today:Day,authorization:str|None=Header(None)):
    def op(c,actor):
        old = current(c,id,req.revision,today)
        names = ("needs_owner",*TEXTS,*LIMITS)
        new = dict(old,**{k:getattr(req,k) for k in names})
        if old["stage"]=="paper":
            if missing := lacking(new): fail(422,"It is on paper, so its rules must stay complete. "+". ".join(missing))
            if any(old[k]!=new[k] for k in RULED) and records(c,id) and not req.new_round:
                fail(409,"This changes a rule after the first record. Start a new round to do that. The count then begins again")
        was = running(c,old,today)
        c.execute(f"UPDATE income_plans SET revision=revision+1,round=round+?,{','.join(k+'=?' for k in names)} WHERE id=?",[int(old["stage"]=="paper" and req.new_round),*[new[k] for k in names],id])
        if not was or old["needs_owner"]!=new["needs_owner"]: fits(c,id,today)
        return dict(id=id,revision=req.revision+1)
    return mutate(authorization,"owner",f"income:{id}:change",req,op)

@router.post("/{id}/stage")
def move(id:ItemId,req:Stage,today:Day,authorization:str|None=Header(None)):
    def op(c,actor):
        old = current(c,id,req.revision,today)
        if old["stage"]==req.stage: fail(409,"It is there already")
        if old["stage"]=="paper" and req.stage!="stopped": fail(409,"It is on paper. It can only be stopped")
        if req.stage=="stopped" and not req.outcome: fail(422,"Say in a sentence what came of it")
        if req.stage!="stopped" and req.outcome: fail(422,"Only a stopped experiment has an outcome")
        if req.stage=="paper":
            if missing := lacking(old): fail(422,"It cannot start yet. "+". ".join(missing))
            if today>old["end_date"]: fail(422,"It cannot start after its end date")
        c.execute("UPDATE income_plans SET revision=revision+1,stage=?,started=coalesce(started,?),ended=?,outcome=? WHERE id=?",
                  (req.stage,today if req.stage=="paper" else None,today if req.stage=="stopped" else None,req.outcome or None,id))
        if req.stage=="paper": fits(c,id,today)
        return dict(id=id,revision=req.revision+1,stage=req.stage)
    return mutate(authorization,"owner",f"income:{id}:stage",req,op)

def on_paper(c,id,today):
    """The experiment, when it is on paper."""
    near(today)
    p = find(c,id)
    if p["stage"]!="paper": fail(409,"Only an experiment on paper takes records")
    return p
def suits(p,req,today):
    """Refuse figures that do not fit the rules of this round."""
    if req.day>today: fail(422,"The day is in the future")
    if req.day>p["end_date"]: fail(422,"The day is after the end date")
    if p["hourly_dollars"] and req.left is None: fail(422,"Say what is left after all costs")

@router.post("/{id}/records")
def record(id:ItemId,req:NewRecord,today:Day,authorization:str|None=Header(None)):
    def op(c,actor):
        find(c,id)
        # The page makes the ID once. Sent again after a lost answer, it is the same record and never a second one.
        if old := next((r for r in records(c,id) if r["id"]==req.id),None):
            if any(old[k]!=getattr(req,k) for k in FIGURES): fail(409,"There is a record with this ID already")
            return dict(id=req.id,added=False)
        p = on_paper(c,id,today); suits(p,req,today); v = verdict(c,p,today)
        if v["answer"]!="keep going": fail(409,f"This test has its answer: {v['answer']}, because {v['why']}")
        if len(records(c,id))>=MOST_RECORDS: fail(409,f"At most {MOST_RECORDS} records can be kept")
        c.execute("""INSERT INTO income_records(plan,id,revision,rules,by,day,source,passed,left_cents,minutes,later,spent,note) VALUES(?,?,1,?,'owner',?,?,?,?,?,?,?,?)""",
                  (id,req.id,shared.mark(form(p)),*[getattr(req,k) for k in FIGURES]))
        return dict(id=req.id,added=True)
    return mutate(authorization,"owner",f"income:{id}:record",req,op)

@router.post("/{id}/records/{record}")
def correct(id:ItemId,record:ItemId,req:ChangedRecord,today:Day,authorization:str|None=Header(None)):
    def op(c,actor):
        p = on_paper(c,id,today); was = running(c,p,today)
        old = next((r for r in records(c,id) if r["id"]==record),None) or fail(404,"No such record")
        if old["revision"]!=req.revision: fail(409,"This record changed somewhere else. Refresh first")
        # What was really paid counts in every round, so a mistake in it can always be put right.
        if old["rules"]==shared.mark(form(p)): suits(p,req,today)
        elif any(old[k]!=getattr(req,k) for k in FIGURES if k!="spent"): fail(409,"This record belongs to an earlier round. Only what was spent can be corrected")
        c.execute(f"UPDATE income_records SET revision=revision+1,{','.join(('left_cents' if k=='left' else k)+'=?' for k in FIGURES)} WHERE plan=? AND id=?",
                  [*[getattr(req,k) for k in FIGURES],id,record])
        if not was: fits(c,id,today)      # a test that had its answer may go on after this, and then needs room
        return dict(id=record,revision=req.revision+1)
    return mutate(authorization,"owner",f"income:{id}:record:{record}",req,op)
