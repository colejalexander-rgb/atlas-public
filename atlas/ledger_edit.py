"""What the owner changes in the finance records. FIN-07.

Every change is written the way the older finance app writes it, so figures.js and plan.js read it unchanged and ledger_shape
gives every record back exactly. A change keeps each place it wrote with what stood there before, so it can be undone, the newest
first. The bank writes only the records, and it reads and writes in one transaction, so neither one loses what the other did.

Only the owner's sign-in gets here. A change returns a count and nothing else, so no name, text or amount reaches the audit list.
"""
import json, re, uuid
from datetime import date, datetime, timedelta, timezone
from typing import Annotated, ClassVar, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from fastapi import APIRouter, Header
from pydantic import Field, TypeAdapter, ValidationError, field_validator
import bank, bank_merge, ledger, screen
import ledger_shape as shape
from core import Request, Strict, authenticate, digest, fail, mutate, stamp, store as opened

router = APIRouter(prefix="/v1/ledger/edit")
SETTINGS,BUDGET = "analysis-settings","budget-settings"
# The owner's private settings beside the records, for the two answers the page asks for (FIN-18).
PRIVATE = "private-settings"
KINDS = ("expense","income","reimbursable","reimbursement_received","debt_payment","transfer","unresolved_credit","ignore")
# The categories the older app has when the records name none.
CATEGORIES = "housing utilities groceries dining transportation car insurance subscriptions shopping entertainment travel health alcohol fees_interest reimbursement other uncategorized".split()
# The most that app reads of each.
MOST = dict(overrides=10000,rules=250,items=100,manualLoans=100,manualBills=100,dismissedBills=300)
OUTDATED = "Your finance records or settings have changed since this page read them. Nothing was saved"

def tables(c):
    # cells: [[place, what stood there, what stands there now]]. A place is a path of names. [] is nothing, [value] is a value.
    c.execute("CREATE TABLE IF NOT EXISTS ledger_changes(id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, what TEXT NOT NULL, cells TEXT NOT NULL, undone TEXT)")

def state(c,files):
    """The version of everything that can be changed here, and the change an undo would take back. The bank's rows are not in
    it, so a sync does not make a page out of date."""
    changes = c.execute("SELECT id,undone IS NOT NULL FROM ledger_changes ORDER BY id").fetchall()
    private = c.execute("SELECT settings FROM ledger_about").fetchone()[0]
    last = c.execute("SELECT at,what FROM ledger_changes WHERE undone IS NULL ORDER BY id DESC LIMIT 1").fetchone()
    return dict(version=digest(shape.write([files.get(SETTINGS),files.get(BUDGET),files.get(shape.RECORDS,{}).get("manualLoans") or {},private,changes])),undo=last and dict(at=last[0],what=last[1]))

def plain(value):
    """One line. A secret does not belong in a name."""
    if not isinstance(value,str): return value
    value = " ".join(value.split())
    if not value.isprintable(): raise ValueError("holds a character that cannot be shown")
    if shape.shaped(value): raise ValueError(screen.MESSAGE)
    return value
def real(value):
    if value and (not re.fullmatch(r"\d{4}-\d\d-\d\d",value) or not date.fromisoformat(value)): raise ValueError("is not a date")
    return value
def past(value):
    # The page asks for the owner's own day. Here it is only not later than the day after, which is the latest it can be anywhere.
    if real(value)>str(datetime.now(timezone.utc).date()+timedelta(days=1)): raise ValueError("is in the future")
    return value
def Cents(least,most): return Field(ge=least,le=most,strict=True)
RowId = Field(min_length=1,max_length=600)
Place = Field(ge=0,le=100_000,strict=True)
Day = Annotated[int,Field(ge=1,le=31,strict=True)]

class Text(Strict):
    @field_validator("name","match","every","lender",check_fields=False,mode="before")
    @classmethod
    def one_line(cls,value): return plain(value)
class Row(Text):
    op:Literal["row"]
    id:str=RowId
    category:str|None=Field(default=None,max_length=50)     # None leaves it, "" is automatic again
    kind:Literal[("",*KINDS)]|None=None
    every:str|None=Field(default=None,min_length=3,max_length=120)   # also a rule for every row with this text
class Unrule(Strict):
    op:Literal["unrule"]
    list:Literal["rules","expenseCategoryRules"]
    at:int=Place
class Budget(Strict):
    op:Literal["budget"]
    limit:int|None=Field(default=None,ge=0,le=1_000_000_000,strict=True)       # None leaves it, 0 is no limit
    categories:dict[str,Annotated[int,Cents(0,1_000_000_000)]]=Field(default_factory=dict,max_length=60)
class Income(Strict):
    op:Literal["income"]
    cents:int=Cents(0,1_000_000_000)
class Due(Text):
    name:str=Field(min_length=1,max_length=80)
    cents:int=Cents(1,100_000_000)
    dueDay:Day|None=None
    everyMonths:int=Field(default=1,ge=1,le=24,strict=True)
    match:str=Field(default="",max_length=120)
    kind:Literal["housing","bill","loan","subscription"]="bill"
    decision:Literal["keep","cancel","cancelled"]="keep"
    nextDate:str=Field(default="",max_length=10)
    cancelledOn:str=Field(default="",max_length=10)
    @field_validator("nextDate","cancelledOn")
    @classmethod
    def dates(cls,value): return real(value)
class Commitment(Strict):
    op:Literal["commitment"]
    at:int|None=Field(default=None,ge=0,le=100_000,strict=True)     # None adds one
    item:Due|None=None                                              # None removes it
class Own(Text):
    name:str=Field(min_length=1,max_length=80)
    cents:int=Cents(1,1_000_000_000)
    dueDay:Day|None=None
class Bill(Strict):
    op:Literal["bill"]
    at:int|None=Field(default=None,ge=0,le=100_000,strict=True)
    item:Own|None=None
class Dismiss(Strict):
    op:Literal["dismiss","restore"]
    key:str=Field(min_length=1,max_length=120)
class Account(Strict):
    op:Literal["account"]
    id:str=RowId
    type:Literal[bank_merge.TYPES]
class Owed(Text):
    name:str=Field(min_length=1,max_length=80)
    lender:str=Field(default="",max_length=80)
    rate:int=Cents(0,100_000)               # thousandths of a percent, the most that figures.js reads
    cents:int=Cents(0,1_000_000_000)        # the balance on the day asOf
    asOf:str=Field(min_length=10,max_length=10)
    payment:int=Cents(0,100_000_000)        # 0 is not entered
    dueDay:Day|None=None
    match:str=Field(default="",max_length=200)
    @field_validator("asOf")
    @classmethod
    def day(cls,value): return past(value)
    @field_validator("match")
    @classmethod
    def parts(cls,value):
        # As loanMatchTerms() splits it. A shorter one would be left out there without a word.
        found = [part.strip() for part in re.split("[,;]",value) if part.strip()]
        if any(len(part)<3 for part in found): raise ValueError("needs at least 3 characters for each text")
        if len(", ".join(found))>200: raise ValueError("needs at most 200 characters")
        return ", ".join(found)
class Loan(Strict):
    op:Literal["loan"]
    id:str|None=Field(default=None,min_length=1,max_length=600)     # None adds one
    item:Owed|None=None                                             # None removes it
class Travel(Strict):
    op:Literal["travel"]
    spending:bool=Field(strict=True)            # whether hotels and flights count as spending, not as work travel
class Retirement(Strict):
    op:Literal["retirement"]
    cents:int=Cents(0,1_000_000_000)
    asOf:str=Field(min_length=10,max_length=10)
    @field_validator("asOf")
    @classmethod
    def day(cls,value): return past(value)
class Balance(Retirement):
    op:Literal["balance"]
    id:str=RowId
    cents:int=Cents(-1_000_000_000,1_000_000_000)      # for a card what is owed, so never below 0
class Checked(Strict):
    op:Literal["checked"]                       # the owner says that the monthly income and the commitments are right
    day:str=Field(min_length=10,max_length=10)
    @field_validator("day")
    @classmethod
    def real_day(cls,value): return past(value)
class Answer(Strict):
    op:Literal["answer"]
    setting:Literal["unlistedCards","neverBills"]
    words:list[Annotated[str,Field(min_length=3,max_length=120)]]=Field(max_length=500)      # [] says there are none
    @field_validator("words",mode="before")
    @classmethod
    def each(cls,value): return [plain(word) for word in value] if isinstance(value,list) else value
    @field_validator("words")
    @classmethod
    def text_only(cls,value):
        # As figures.js reads a word. A star lets it run on, at either end only.
        if any("*" in re.sub(r"^\*|\*$","",word) for word in value): raise ValueError("holds a star inside a word")
        return value
CHANGE = TypeAdapter(Annotated[Answer|Row|Unrule|Budget|Income|Commitment|Bill|Dismiss|Account|Loan|Travel|Balance|Retirement|Checked,Field(discriminator="op")])

def read(files,path):
    node = files
    for step in path[:-1]: node = node.get(step) if isinstance(node,dict) else None
    return [node[path[-1]]] if isinstance(node,dict) and path[-1] in node else []
def write(files,path,value):
    # A change of an account never makes an account.
    if tuple(path[:2])==(shape.RECORDS,"accounts") and path[2] not in files[shape.RECORDS]["accounts"]: return
    node = files
    for step in path[:-1]:
        if node.get(step) is None: node[step] = {}       # held() reads null as empty too
        node = node[step]
        if not isinstance(node,dict): fail(409,"These records cannot be read well enough to change them. Nothing was saved")
    if value: node[path[-1]] = value[0]
    else: node.pop(path[-1],None)

def held(files,path,kind):
    """A list or a map that is there, or an empty one."""
    found = read(files,path)
    if not found or found[0] is None: return kind()
    if not isinstance(found[0],kind): fail(409,"These records cannot be read well enough to change them. Nothing was saved")
    return found[0].copy()
def room(found,name):
    if len(found)>=MOST[name]: fail(422,"There is no room for another one. Remove one first. Nothing was saved")
def spaced(value): return " ".join(str(value or "").split()).lower()
def categories(files):
    """The IDs sanitizeExpenseCategories() takes."""
    given = read(files,(SETTINGS,"expenseCategories"))
    found = []
    for raw in (given[0] if given and isinstance(given[0],list) else CATEGORIES)[:50]:
        id = str((raw if isinstance(raw,str) else raw.get("id") if isinstance(raw,dict) else "") or "").strip().lower()[:50]
        if re.fullmatch(r"[a-z0-9][a-z0-9_-]*",id): found.append(id)
    return {*found,"uncategorized"}

def row(files,given):
    if not read(files,(shape.RECORDS,"transactions",given.id)): fail(404,"That transaction is no longer in the records. A pending one gets a new ID when it posts. Nothing was saved")
    if given.category and given.category not in categories(files): fail(422,"That category is not one of yours. Nothing was saved")
    out = []
    for value,choices,rules,prefix in ((given.category,"expenseCategoryOverrides","expenseCategoryRules","category-rule"),(given.kind,"overrides","rules","rule")):
        if value is None: continue
        path = (SETTINGS,choices,given.id)
        if given.every is None:
            if value:
                if not read(files,path): room(held(files,(SETTINGS,choices),dict),"overrides")
                out.append((path,[value]))
            else: out.append((path,[]))
            continue
        # A rule for this text takes the place of an older one for it, and goes first, so that the newest word counts.
        found = held(files,(SETTINGS,rules),list)
        rest = [r for r in found if not isinstance(r,dict) or spaced(r.get("match"))!=spaced(given.every)]
        if value:
            room(rest,"rules")
            rest.insert(0,dict(id=f"{prefix}-{uuid.uuid4().hex}",match=given.every,classification=value))
        if rest!=found: out.append(((SETTINGS,rules),[rest]))
        out.append((path,[]))       # the row's own choice would hide the rule
    return "rule" if given.every is not None else "transaction",out
def unrule(files,given):
    found = held(files,(SETTINGS,given.list),list)
    if given.at>=len(found): fail(409,OUTDATED)
    del found[given.at]
    return "rule",[((SETTINGS,given.list),[found])]
def amount(value):
    try: return shape.cents(value)
    except shape.Problem: return None
def budget(files,given):
    known = categories(files)
    if set(given.categories)-known: fail(422,"That category is not one of yours. Nothing was saved")
    held(files,(BUDGET,"categoryBudgets"),dict)
    out = []
    if given.limit is not None:
        path = (BUDGET,"monthlySpendLimit"); was = read(files,path)
        if (amount(was[0]) or 0 if was else 0)!=given.limit or was and amount(was[0]) is None: out.append((path,[shape.number(given.limit)]))
    for id,cents in given.categories.items():
        path = (BUDGET,"categoryBudgets",id); was = read(files,path)
        if not cents:
            if was: out.append((path,[]))
        elif not was or amount(was[0])!=cents: out.append((path,[shape.number(cents)]))
    return "budget",out
def income(files,given):
    held(files,(SETTINGS,"runway"),dict)
    path = (SETTINGS,"runway","monthlyIncome"); was = read(files,path)
    return "income",[] if was and amount(was[0])==given.cents else [(path,[shape.number(given.cents)])]

def checked(files,given):
    held(files,(SETTINGS,"runway"),dict)
    return "checked",[((SETTINGS,"runway","checkedOn"),[given.day])]

def listed(files,path,given,name,what,fields,prefix):
    """Add, change or remove one of a list. It is named by its place, which the version keeps true."""
    found = held(files,path,list)
    if given.at is None:
        if given.item is None: fail(422,"Nothing was saved. There is nothing to add")
        room(found,name); found.append(dict(id=f"{prefix}{uuid.uuid4()}",**fields(given.item)))
    else:
        if given.at>=len(found) or not isinstance(found[given.at],dict): fail(409,OUTDATED)
        if given.item is None: del found[given.at]
        else: found[given.at] = {**found[given.at],**fields(given.item)}
    return what,[(path,[found])]
def commitment(files,given):
    item = given.item
    if item and item.decision=="cancelled" and not item.cancelledOn: fail(422,"Nothing was saved. Say on what date it was cancelled")
    held(files,(SETTINGS,"runway"),dict)
    fields = lambda i:dict(name=i.name,amount=shape.number(i.cents),kind=i.kind,everyMonths=i.everyMonths,dueDay=i.dueDay,match=i.match,nextDate=i.nextDate,
        decision=i.decision,cancelledOn=i.cancelledOn if i.decision=="cancelled" else "")
    return listed(files,(SETTINGS,"runway","items"),given,"items","commitment",fields,"item-")
def bill(files,given):
    return listed(files,(SETTINGS,"manualBills"),given,"manualBills","bill",lambda i:dict(name=i.name,amount=shape.number(i.cents),dueDay=i.dueDay),"")
def dismiss(files,given):
    path = (SETTINGS,"dismissedBills"); found = held(files,path,list); key = spaced(given.key)
    rest = [k for k in found if spaced(k)!=key]
    if given.op=="restore": return "dismiss",[(path,[rest])] if rest!=found else []
    if rest!=found or not key: return "dismiss",[]
    room(found,"dismissedBills")
    return "dismiss",[(path,[[*found,key]])]
def account(files,given):
    here = read(files,(shape.RECORDS,"accounts",given.id))
    waiting = read(files,(shape.RECORDS,"unsupportedAccounts",given.id))
    if not here and not waiting: fail(404,"That account is no longer in the records. Nothing was saved")
    if not here and given.type=="ignore": fail(422,"An account that waits for a type is not counted yet, and leaving it out would drop it for good. Nothing was saved")
    held(files,(SETTINGS,"accountTypeOverrides"),dict)
    out = [((SETTINGS,"accountTypeOverrides",given.id),[given.type])]
    if here:
        # As the bank's merge writes them. "other" is neither cash nor a card, so figures.js leaves it out of both. The empty
        # subtype lets each row's own accountSubtype count, so a card's payments and refunds stay what they were.
        kind,subtype = dict(ignore=("other",""),credit_card=("credit","credit_card")).get(given.type,("depository",given.type))
        out += [((shape.RECORDS,"accounts",given.id,"type"),[kind]),((shape.RECORDS,"accounts",given.id,"subtype"),[subtype])]
    return "account",out
def loan(files,given):
    found = held(files,(shape.RECORDS,"manualLoans"),dict); item = given.item
    if given.id is None:
        if item is None: fail(422,"Nothing was saved. There is nothing to add")
        room(found,"manualLoans")
    elif not isinstance(found.get(given.id),dict): fail(409,OUTDATED)
    id = given.id or f"loan-{uuid.uuid4()}"; path = (shape.RECORDS,"manualLoans",id)
    if item is None: return "loan",[(path,[])]
    was = found.get(id) or dict(id=id,kind="other",createdAt=stamp())
    new = dict(name=item.name,lender=item.lender,apr=item.rate//1000 if item.rate%1000==0 else item.rate/1000,startingBalance=shape.number(item.cents),balanceAsOf=item.asOf,
        monthlyPayment=shape.number(item.payment),dueDay=item.dueDay,matchText=item.match)
    if not str(was.get("id") or "").strip(): new["id"] = id       # without one the figures skip it
    if given.id and shape.same({**was,**new},was): return "loan",[]
    return "loan",[(path,[{**was,**new,"updatedAt":stamp()}])]
def travel(files,given):
    path = (SETTINGS,"profile"); was = held(files,path,dict)
    # Where no profile is held the whole of it is new, so that undo leaves none behind.
    return "travel",[((*path,"autoWorkTravel"),[not given.spending]) if was else (path,[dict(autoWorkTravel=not given.spending)])]
def typed(files,id):
    """An account that only statements filled. The bank never feeds it."""
    found = read(files,(shape.RECORDS,"accounts",id))
    return found[0] if found and isinstance(found[0],dict) and found[0].get("source")=="statements" else None
def balance(files,given):
    was = typed(files,given.id); card = was and was.get("subtype")=="credit_card"
    if not was: fail(422,"Only an account that came from statements takes a typed balance. Nothing was saved")
    if not card and was.get("type")!="depository": fail(422,"That account is left out of cash and cards, so its balance counts nowhere. Nothing was saved")
    if card and given.cents<0: fail(422,"Type what is owed on the card, 0 or more. Nothing was saved")
    new = dict(ledger=shape.number(-given.cents if card else given.cents),balanceDate=given.asOf,**(dict(balanceAt=None) if was.get("balanceAt") else {}))
    if amount(was.get("ledger"))==amount(new["ledger"]): new.pop("ledger")      # the same amount stays as it was written
    return "balance",[((shape.RECORDS,"accounts",given.id,name),[value]) for name,value in new.items()]
def retirement(files,given):
    path = (SETTINGS,"profile"); was = held(files,path,dict); new = dict(retirementBalance=shape.number(given.cents),retirementAsOf=given.asOf)
    if amount(was.get("retirementBalance"))==given.cents: new.pop("retirementBalance")
    return "retirement",[((*path,name),[value]) for name,value in new.items()] if was else [(path,[new])]
def answer(files,given):
    path = (PRIVATE,"plan")
    # Where no plan is held the whole of it is new, so that undo leaves none behind.
    if not held(files,path,dict): return "answer",[(path,[{given.setting:given.words}])]
    return "answer",[((*path,given.setting),[given.words])]
def private(c):
    text = c.execute("SELECT settings FROM ledger_about").fetchone()[0]
    return ledger.private(text) if text else {}
def keep_private(c,given):
    text = shape.write(given) if given else None
    if text: ledger.private(text)      # the same limits as a stored file
    if text and len(text)>ledger.MOST_SETTINGS: fail(422,"The private settings would be too large. Nothing was saved")
    c.execute("UPDATE ledger_about SET settings=?,settings_at=?",(text,stamp() if text else None))
def counted(files):
    """A day that a sync already kept shows the balances as they are now. Without one, the next sync brings them in."""
    data = files[shape.RECORDS]; day = bank.today(); kept = data.get("balanceSnapshots")
    if day and isinstance(kept,list) and all(isinstance(s,dict) for s in kept) and any(s.get("date")==day for s in kept): bank_merge.snapshot(data,day)
OPS = dict(row=row,unrule=unrule,budget=budget,income=income,commitment=commitment,bill=bill,dismiss=dismiss,restore=dismiss,account=account,loan=loan,travel=travel,balance=balance,retirement=retirement,checked=checked,answer=answer)

NEAR,FAR = 7,14        # how many days old the balance may be that "a week ago" starts from
@router.get("/week")
def week(today:str,zone:str,authorization:str|None=Header(None)):
    """What FIN-17 needs to work out the day the cash ran out as of a week ago. today is the day where the owner
    is, and zone is that place, as the clocks can change within the week. The settings come as the places that changed since and what stood there, the newest first."""
    try: day,place = date.fromisoformat(today),ZoneInfo(zone)
    except (ValueError,OSError,ZoneInfoNotFoundError): day = None
    if not day or not 2000<=day.year<=2100: fail(422,"today has to be a day, and zone a time zone")
    with opened(False) as c:
        authenticate(c,authorization,"owner")
        files = ledger.held(c)
        if not files: return dict(week=None,version=None)
        version = state(c,files)["version"]
        kept = [(d,cents) for d,cents in ledger.balances(files[shape.RECORDS]) if str(day-timedelta(days=FAR))<=d<=str(day-timedelta(days=NEAR))]
        if not kept: return dict(week=None,version=version)
        then,cash = kept[-1]; end = datetime.combine(date.fromisoformat(then)+timedelta(days=1),datetime.min.time(),place).astimezone(timezone.utc).isoformat()
        # Each change since was made, was undone, or both. Taken back in turn, the newest first.
        turns = []
        for id,at,what,cells,undone in c.execute("SELECT id,at,what,cells,undone FROM ledger_changes WHERE at>=? OR undone>=?",(end,end)):
            cells = json.loads(cells)
            if at>=end: turns.append((at,id,what,[(path,was) for path,was,_ in reversed(cells)]))
            if undone and undone>=end: turns.append((undone,id,what,[(path,new) for path,_,new in cells]))
        turns.sort(key=lambda t:t[:2],reverse=True); edits = [(path,value) for *_,found in turns for path,value in found if path[0]==SETTINGS]
        # A place that is written again later in the row needs only its last value.
        seen,short = set(),[]
        for path,value in reversed(edits):
            if (key := tuple(path)) not in seen: seen.add(key); short.append([path[1:],value])
        return dict(week=dict(day=then,cash=cash,edits=short[::-1],typed=any(what in ("balance","account") for _,_,what,_ in turns)),version=version)

class Undo(Request):
    version:str=Field(min_length=1,max_length=64)     # of what the page showed
    digested:ClassVar=("version",)
class Change(Undo):
    change:str=Field(max_length=80_000)               # one change as JSON text. The request log keeps its digest only
    digested:ClassVar=("version","change")

def current(c,req):
    files = ledger.held(c)
    if not files: fail(409,"There are no finance records yet. Nothing was saved")
    if state(c,files)["version"]!=req.version: fail(409,OUTDATED)
    return files
def store(c,files):
    try:
        rows,kept = shape.lay(files)
        ledger.keep(c,rows,kept)
        if shape.differences(files,ledger.held(c)): raise shape.Problem("Atlas cannot give these records back unchanged")
    except shape.Problem as why: fail(422,f"{why}. Nothing was saved")

@router.post("/change")
def change(req:Change,authorization:str|None=Header(None)):
    def op(c,actor):
        try: given = CHANGE.validate_json(req.change)
        except ValidationError as error:
            wrong = error.errors(include_input=False,include_url=False,include_context=False)[0]
            where = next((str(x) for x in reversed(wrong["loc"]) if isinstance(x,str)),"change")
            fail(422,f"Nothing was saved. {where}: {wrong['msg'].removeprefix('Value error, ')}")
        files = current(c,req)
        if given.op=="answer": files[PRIVATE] = private(c)
        what,wanted = OPS[given.op](files,given)
        cells = [[path,read(files,path),new] for path,new in wanted]
        differ = [cell for cell in cells if not shape.same(cell[1],cell[2])]
        if not differ: return dict(changed=0)
        if what in ("income","commitment"):
            path = (SETTINGS,"runway","checkedOn")
            if confirmed := read(files,path):
                differ.append([path,confirmed,[]])
        # An account keeps every place, so that undo can tell an account that was here from one that waited for a type.
        if given.op!="account": cells = differ
        for path,_,new in cells: write(files,path,new)
        if what in ("balance","account"): counted(files)
        if what=="answer": keep_private(c,files[PRIVATE])
        else: store(c,files)
        c.execute("INSERT INTO ledger_changes(at,what,cells) VALUES(?,?,?)",(stamp(),what,shape.write(cells)))
        return dict(changed=1)
    return mutate(authorization,"owner","ledger:edit",req,op)
@router.post("/undo")
def undo(req:Undo,authorization:str|None=Header(None)):
    """Put back what stood in each place before the newest change that is not undone."""
    def op(c,actor):
        files = current(c,req)
        last = c.execute("SELECT id,cells,what FROM ledger_changes WHERE undone IS NULL ORDER BY id DESC LIMIT 1").fetchone()
        if not last: fail(409,"There is no change to undo")
        cells = json.loads(last[1])
        if last[2]=="answer": files[PRIVATE] = private(c)
        # The bank feeds the account since the balance was typed, so its own balance stays.
        if last[2]=="balance" and not typed(files,cells[0][0][2]): cells = []
        for path,was,_ in reversed(cells): write(files,path,was)
        # A first type for an account that waited: a sync may have made the account since, and it waits again.
        path,was,_ = cells[0] if cells else ([],[],[])
        if len(cells)==1 and path[:2]==[SETTINGS,"accountTypeOverrides"] and not was:
            for name,value in (("type","other"),("subtype","")): write(files,[shape.RECORDS,"accounts",path[2],name],[value])
        if last[2] in ("balance","account"): counted(files)
        if last[2]=="answer": keep_private(c,files[PRIVATE])
        else: store(c,files)
        c.execute("UPDATE ledger_changes SET undone=? WHERE id=?",(stamp(),last[0]))
        return dict(undone=1)
    return mutate(authorization,"owner","ledger:undo",req,op)
