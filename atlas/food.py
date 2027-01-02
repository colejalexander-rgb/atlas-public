"""The owner's kitchen, recipes, receipts and shopping list (FOOD-01).

Only the owner's sign-in reads or writes any of it. Atlas asks no shop, recipe site or AI for anything, and buys nothing.
The kitchen is a yes or no for each food. The text of a receipt is read and given back, and only the rows the owner saves are kept. food_book.py has what Atlas knows
at the start, food_sums.py does the sums and food_receipt.py reads receipts. Every change keeps how its rows were before, so
that the last one can be undone.
"""
import json, re
from datetime import date
from typing import Annotated, Literal
from fastapi import APIRouter, Header
from pydantic import AfterValidator, Field, StringConstraints
import food_book, food_receipt, food_sums
from core import Request, Strict, authenticate, fail, mutate, stamp, store

router = APIRouter(prefix="/v1/food")
BOOK,RECIPES = food_book.foods(),food_book.recipes()
PLACES = ("fridge","freezer","counter","pantry")
MOST_FOODS,MOST_RECIPES,UNDO,TRIPS = 400,300,30,60      # of the owner's own, and how far back the page shows

# Every table has an ID and nothing but plain columns, which is all that undo needs to know about it.
TABLES = {
    "food_foods":"name TEXT NOT NULL, place TEXT NOT NULL, base TEXT NOT NULL, size REAL NOT NULL",     # the owner's own, or changed by them
    "food_stock":"have INTEGER NOT NULL DEFAULT 0, staple INTEGER NOT NULL DEFAULT 0, wanted INTEGER NOT NULL DEFAULT 0",
    "food_names":"food TEXT NOT NULL, size TEXT NOT NULL, label TEXT NOT NULL",      # what a name on a receipt means. No food: not food
    "food_trips":"day TEXT NOT NULL, store TEXT NOT NULL, cents INTEGER NOT NULL, rows INTEGER NOT NULL, at TEXT NOT NULL",
    "food_prices":"trip TEXT, food TEXT NOT NULL, day TEXT NOT NULL, store TEXT NOT NULL, label TEXT NOT NULL, cents INTEGER NOT NULL, amount REAL NOT NULL, assumed INTEGER NOT NULL, at TEXT NOT NULL",
    "food_recipes":"name TEXT NOT NULL, minutes INTEGER NOT NULL, chop INTEGER NOT NULL, servings INTEGER NOT NULL, needs TEXT NOT NULL, steps TEXT NOT NULL",
    "food_marks":"favorite INTEGER NOT NULL DEFAULT 0, hidden INTEGER NOT NULL DEFAULT 0"}
def tables(c):
    for name,columns in TABLES.items(): c.execute(f"CREATE TABLE IF NOT EXISTS {name}(id TEXT PRIMARY KEY, {columns})")
    c.execute("CREATE TABLE IF NOT EXISTS food_undo(seq INTEGER PRIMARY KEY AUTOINCREMENT, said TEXT NOT NULL, rows TEXT NOT NULL)")
    c.execute("CREATE INDEX IF NOT EXISTS food_prices_food ON food_prices(food,day)")

# ─── Rows, and how they were before ──────────────────────────────────────────
def row(c,table,id):
    got = c.execute(f"SELECT * FROM {table} WHERE id=?",(id,)); names = [d[0] for d in got.description]
    found = got.fetchone()
    return found and dict(zip(names,found))
def every(c,table,rest="",*given):
    got = c.execute(f"SELECT * FROM {table} {rest}",given); names = [d[0] for d in got.description]
    return [dict(zip(names,r)) for r in got]
class Change:
    """One change of the owner. It remembers each row as it was, in the same transaction."""
    def __init__(self,c): self.c,self.before = c,{}
    def note(self,table,id):
        if (table,id) not in self.before: self.before[table,id] = row(self.c,table,id)
        return self.before[table,id]
    def put(self,table,id,**values):
        self.note(table,id)
        if row(self.c,table,id): self.c.execute(f"UPDATE {table} SET {','.join(k+'=?' for k in values)} WHERE id=?",[*values.values(),id])
        else: self.c.execute(f"INSERT INTO {table}(id,{','.join(values)}) VALUES(?{',?'*len(values)})",[id,*values.values()])
    def drop(self,table,id): self.note(table,id); self.c.execute(f"DELETE FROM {table} WHERE id=?",(id,))
    def done(self,said):
        rows = [[t,i,b] for (t,i),b in self.before.items() if b!=row(self.c,t,i)]
        if rows:
            self.c.execute("INSERT INTO food_undo(said,rows) VALUES(?,?)",(said,json.dumps(rows)))
            self.c.execute("DELETE FROM food_undo WHERE seq<=(SELECT max(seq) FROM food_undo)-?",(UNDO,))

# ─── Shapes ──────────────────────────────────────────────────────────────────
def real_day(text):
    if date.fromisoformat(text).isoformat()!=text or text<"2000-02-01": raise ValueError("Write the day as YYYY-MM-DD")
    return text
def clean(text):
    # Text copied from a page has spaces of other kinds and marks without width. Signs that turn the reading direction stay refused.
    text = re.sub(r"[\u200b\ufeff\u00ad]","",re.sub(r"[^\S\n]"," ",text.replace("\r\n","\n")))
    if any(not (x.isprintable() or x=="\n") for x in text): raise ValueError("The text holds signs that cannot be shown")
    return text
Day = Annotated[str,Field(pattern=r"^2\d{3}-\d\d-\d\d$"),AfterValidator(real_day)]
Id = Annotated[str,Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")]
def Text(most,least=0): return Annotated[str,StringConstraints(strip_whitespace=True,min_length=least,max_length=most),AfterValidator(clean)]
Cents = Annotated[int,Field(strict=True,ge=0,le=1_000_000)]

def foods(c):
    """Everything Atlas knows as a food, the owner's words before its own."""
    out = {id:dict(f) for id,f in BOOK.items()}
    for f in every(c,"food_foods","ORDER BY name"):
        known = BOOK.get(f["id"])
        out[f["id"]] = dict(known,**{k:f[k] for k in ("name","place","size")}) if known else dict(f,kcal=None,words=[],piece=None,days=None,own=True)
    return out
def food(known,id): return known.get(id) or fail(404,"No such food")
def recipes(c):
    mine = {r["id"]:dict(r,needs=json.loads(r["needs"]),steps=json.loads(r["steps"]),how="",own=True) for r in every(c,"food_recipes","ORDER BY name")}
    return {**RECIPES,**mine}

# ─── What the page reads ─────────────────────────────────────────────────────
def prices(c,today):
    """Food to its prices of the last year, from old to new."""
    out = {}
    for p in every(c,"food_prices","WHERE day>=? AND day<=? ORDER BY day,at,id",food_sums.after(today,-food_sums.YEAR),today): out.setdefault(p["food"],[]).append(p)
    return out
def shown_price(p,f):
    """A price as the page shows it, for a usual package of its food too."""
    return p and dict(cents=p["cents"],size=food_sums.words(p["amount"],f["base"]),store=p["store"],day=p["day"],assumed=bool(p["assumed"]),rate=food_sums.unit_price(p),usual_cents=round(food_sums.unit_price(p)*f["size"]))
def view(c,today):
    known,stock,paid = foods(c),{s["id"]:s for s in every(c,"food_stock")},prices(c,today)
    seen = {}
    for id,f in known.items():
        s,mine = stock.get(id,{}),paid.get(id,[])
        seen[id] = dict(id=id,name=f["name"],place=f["place"],base=f["base"],usual=food_sums.words(f["size"],f["base"]),own=f["own"],kcal=f["kcal"],
            have=bool(s.get("have")),staple=bool(s.get("staple")),wanted=bool(s.get("wanted")),price=shown_price(mine[-1] if mine else None,f),best=shown_price(food_sums.best_store(mine),f),prices=len(mine))
    marks = {m["id"]:m for m in every(c,"food_marks")}
    book,hidden = [],[]
    for id,r in recipes(c).items():
        m = marks.get(id,{})
        if m.get("hidden"): hidden.append(dict(id=id,name=r["name"])); continue
        book.append(dict({k:r[k] for k in ("id","name","minutes","chop","how","servings","steps","own")},favorite=bool(m.get("favorite")),**food_sums.stand(r,seen)))
    book.sort(key=food_sums.order)
    wanted = [f for f in seen.values() if f["wanted"] or f["staple"] and not f["have"]]
    undo = c.execute("SELECT seq,said FROM food_undo ORDER BY seq DESC LIMIT 1").fetchone()
    return dict(today=today,foods=list(seen.values()),first=food_book.FIRST,recipes=book,hidden=hidden,shopping=[f["id"] for f in wanted],
        one_stop=food_sums.one_stop([(known[f["id"]]["size"],paid.get(f["id"],[])) for f in wanted]),
        stores=[s for s, in c.execute("SELECT store FROM food_prices WHERE store<>'' GROUP BY store ORDER BY max(day) DESC,store LIMIT 30")],
        trips=every(c,"food_trips","ORDER BY day DESC,at DESC LIMIT ?",TRIPS),names=every(c,"food_names","ORDER BY label"),undo=undo and dict(seq=undo[0],said=undo[1]))

def written(result,today):
    """What was written and the page as it now stands. The page is added outside the request log."""
    with store(False) as c: return dict(result,view=view(c,today))
@router.get("")
def read(today:Day,authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner")
        return view(c,today)

class Dated(Request): today:Day
def write(authorization,name,req,work):
    """One change by the owner. work(c,change) gives (what the undo button says, what to answer)."""
    def op(c,actor):
        change = Change(c); said,result = work(c,change); change.done(said)
        return result
    return written(mutate(authorization,"owner","food:"+name,req,op),req.today)

# ─── The kitchen ─────────────────────────────────────────────────────────────
def arrived(change,f):
    """A food is in the kitchen: it is there, and off the list."""
    change.put("food_stock",f["id"],have=1,wanted=0)
class Have(Dated):
    food:Id
    have:Annotated[bool,Field(strict=True)]
@router.post("/have")
def set_have(req:Have,authorization:str|None=Header(None)):
    def work(c,change):
        f = food(foods(c),req.food)
        if req.have: arrived(change,f)
        else: change.put("food_stock",f["id"],have=0)
        return f"Marked {f['name']} as {'there' if req.have else 'not there'}",dict(food=f["id"])
    return write(authorization,"have",req,work)
class Mark(Dated):
    food:Id
    what:Literal["staple","not staple","wanted","not wanted"]
@router.post("/mark")
def mark(req:Mark,authorization:str|None=Header(None)):
    def work(c,change):
        f = food(foods(c),req.food); id,name = f["id"],f["name"]
        if req.what in ("staple","not staple"):
            change.put("food_stock",id,staple=int(req.what=="staple")); said = f"{name} is {'a' if req.what=='staple' else 'no'} staple"
        else: change.put("food_stock",id,wanted=int(req.what=="wanted")); said = f"{name} {'on' if req.what=='wanted' else 'off'} the list"
        return said,dict(food=id)
    return write(authorization,"mark",req,work)

class Food(Dated):
    id:Id
    name:Text(60,1)
    place:Literal["fridge","freezer","counter","pantry"]
    size:Text(20)=""
    new:bool=False
def make(c,change,known,id,name,place,size=""):
    """A food of the owner's own, or their words about one Atlas knows. Gives the food."""
    other = next((f for f in known.values() if f["id"]!=id and f["name"].lower()==name.lower()),None)
    if other: fail(409,f"{other['name']} is there already")
    old = known.get(id)
    if not old and sum(f["own"] for f in known.values())>=MOST_FOODS: fail(409,f"Atlas holds at most {MOST_FOODS} foods of your own")
    base,amount = old["base"] if old else "each",old["size"] if old else 1.0
    if size:
        # One of the owner's own may turn out to be sold by weight, as long as no price and no recipe counts it the old way.
        if old and old["own"] and not food_sums.size(size,base) and not c.execute("SELECT 1 FROM food_prices WHERE food=?",(id,)).fetchone() and not any(id in n["foods"] for r in every(c,"food_recipes") for n in json.loads(r["needs"])): old = None
        if old: amount = food_sums.size(size,base,old["piece"]) or fail(422,f"Package: type a size such as {food_sums.words(amount,base)}")
        else:
            base = food_sums.counted_in(size); amount = base and food_sums.size(size,base)
            if not amount: fail(422,"Package: type a size such as 16 oz, 1 gal or 12 ct")
    change.put("food_foods",id,name=name,place=place,base=base,size=amount)
    known[id] = dict(old or dict(id=id,kcal=None,words=[],piece=None,days=None,own=True),name=name,place=place,base=base,size=amount)
    return known[id]
@router.post("/foods")
def keep_food(req:Food,authorization:str|None=Header(None)):
    """Add a food of the owner's own, which is then in the kitchen, or change how one is kept."""
    def work(c,change):
        known = foods(c)
        if req.new and req.id in known: fail(409,"This food was added already")
        if not req.new: food(known,req.id)
        f = make(c,change,known,req.id,req.name,req.place,req.size)
        if req.new: arrived(change,f)
        return f"{'Added' if req.new else 'Changed'} {f['name']}",dict(food=f["id"])
    return write(authorization,"food",req,work)

# ─── Receipts and prices ─────────────────────────────────────────────────────
class Receipt(Strict):
    request_id:str|None=Field(default=None,max_length=96)      # the page sends one with everything. This keeps nothing
    today:Day
    text:str=Field(max_length=food_receipt.LONGEST)
@router.post("/read")
def read_receipt(req:Receipt,authorization:str|None=Header(None)):
    """What the text of a receipt seems to say. Nothing of it is kept."""
    with store(False) as c:
        authenticate(c,authorization,"owner")
        names = {n["id"]:(n["food"],n["size"]) for n in every(c,"food_names")}
        return food_receipt.read("".join(x if x.isprintable() or x=="\n" else " " for x in req.text.replace("\r","\n")),req.today,foods(c),names,[s for s, in c.execute("SELECT DISTINCT store FROM food_prices WHERE store<>''")])
class Bought(Strict):
    label:Text(80)
    cents:Cents
    qty:int=Field(default=1,strict=True,ge=1,le=99)
    size:Text(20)=""
    food:Id|None=None
    name:Text(60)=""       # a food Atlas does not know yet
    skip:bool=False        # not food
class Trip(Dated):
    id:Id
    day:Day
    store:Text(40)
    rows:Annotated[list[Bought],Field(min_length=1,max_length=food_receipt.MOST_ROWS)]
    again:bool=False
STOCKED = 7            # days. An older receipt teaches prices, and no longer says what is in the kitchen
ONE_EACH = re.compile(r"\b(?:cans?|jars?|box(?:es)?|bags?|heads?|bunch(?:es)?)\b",re.I)
def packed(text,f):
    """Whether these words name a package of several. A can of what the food list counts by the can is one."""
    if BOOK.get(f["id"],{}).get("size")==1: text = ONE_EACH.sub("",text)
    return bool(food_sums.PACKED.search(text))
def amount_of(size,f,qty=1):
    """(how much, whether the size was assumed)"""
    # "1 pack" of a food that is counted one by one is its usual package, and not one piece.
    if not size or f["base"]=="each" and packed(size,f) and food_sums.size(size,"each")==1: return f["size"]*qty,True
    return (food_sums.size(size,f["base"],f["piece"]) or fail(422,f"{f['name']}: type a size such as {food_sums.words(f['size'],f['base'])}"))*qty,False
@router.post("/trips")
def add_trip(req:Trip,authorization:str|None=Header(None)):
    def work(c,change):
        if req.day>req.today: fail(422,"The day is in the future")
        if row(c,"food_trips",req.id): fail(409,"This receipt is saved already")
        total = sum(r.cents for r in req.rows)
        if not req.again and c.execute("SELECT 1 FROM food_trips WHERE day=? AND cents=? AND store=? COLLATE NOCASE",(req.day,total,req.store)).fetchone():
            fail(409,"A receipt of that day, store and amount is saved already. Press Save again to keep both")
        known,at,came = foods(c),stamp(),{}
        by_name = {f["name"].lower():f for f in known.values()}
        store_name = next((s for s, in c.execute("SELECT DISTINCT store FROM food_prices") if s.lower()==req.store.lower()),req.store)
        for n,r in enumerate(req.rows):
            word = food_receipt.key(r.label)
            if r.skip:
                if word: change.put("food_names",word,food="",size="",label=r.label)
                continue
            if r.food: f = food(known,r.food)
            elif r.name: f = by_name.get(r.name.lower()) or make(c,change,known,f"own-{req.id[:40]}-{n}",r.name,"pantry",r.size); by_name[f["name"].lower()] = f
            else: fail(422,f"{r.label or 'A row'}: choose what it is, or that it is not food")
            amount,assumed = amount_of(r.size,f,r.qty)
            if word: change.put("food_names",word,food=f["id"],size=r.size if not food_receipt.SIZE.search(r.label) and not food_receipt.by_weight(r.size) else "",label=r.label)
            # One that was free says nothing about a price.
            if r.cents: change.put("food_prices",f"{req.id}.{n}",trip=req.id,food=f["id"],day=req.day,store=store_name,label=r.label,cents=r.cents,amount=amount,assumed=int(assumed),at=at)
            came[f["id"]] = came.get(f["id"],0)+amount
        change.put("food_trips",req.id,day=req.day,store=store_name,cents=total,rows=len(came),at=at)
        late = food_sums.between(req.day,req.today)>STOCKED
        for id in () if late else came: arrived(change,known[id])
        return "Added a receipt"+(f" from {store_name}" if store_name else ""),dict(trip=req.id,foods=len(came),late=late)
    return write(authorization,"trip",req,work)
class One(Dated): id:Annotated[str,Field(min_length=1,max_length=100)]
@router.post("/trips/remove")
def remove_trip(req:One,authorization:str|None=Header(None)):
    """Take a receipt and its prices out. What is in the kitchen stays."""
    def work(c,change):
        t = row(c,"food_trips",req.id) or fail(404,"No such receipt")
        for p in every(c,"food_prices","WHERE trip=?",req.id): change.drop("food_prices",p["id"])
        change.drop("food_trips",req.id)
        return f"Removed a receipt"+(f" from {t['store']}" if t["store"] else ""),dict(trip=req.id)
    return write(authorization,"untrip",req,work)
class Shelf(Dated):
    id:Id
    food:Id
    cents:Annotated[int,Field(strict=True,ge=1,le=1_000_000)]
    size:Text(20)=""
    store:Text(40)=""
@router.post("/price")
def shelf_price(req:Shelf,authorization:str|None=Header(None)):
    """Keep a price seen in a shop, and judge it against the owner's earlier ones."""
    def work(c,change):
        f = food(foods(c),req.food); amount,assumed = amount_of(req.size,f)
        if row(c,"food_prices",req.id): fail(409,"This price is saved already")
        earlier = prices(c,req.today).get(f["id"],[]); said = food_sums.judge(req.cents,amount,earlier)
        said["how_many"] = food_sums.how_many(food_sums.FROZEN if f["place"]=="freezer" else f["days"],[p for p in earlier if p["trip"]],amount) if said["word"] in ("lowest","good") and (f["place"]=="freezer" or f["days"] or not f["own"]) else None
        store_name = next((s for s, in c.execute("SELECT DISTINCT store FROM food_prices") if s.lower()==req.store.lower()),req.store)
        change.put("food_prices",req.id,trip=None,food=f["id"],day=req.today,store=store_name,label="",cents=req.cents,amount=amount,assumed=int(assumed),at=stamp())
        return f"Kept a price for {f['name']}",dict(food=f["id"],name=f["name"],size=food_sums.words(amount,f["base"]),cents=req.cents,assumed=assumed,**said)
    return write(authorization,"price",req,work)
@router.post("/names/forget")
def forget_name(req:One,authorization:str|None=Header(None)):
    def work(c,change):
        n = row(c,"food_names",req.id) or fail(404,"No such name")
        change.drop("food_names",req.id); return f"Forgot the name {n['label']}",dict(name=req.id)
    return write(authorization,"forget",req,work)

# ─── Recipes ─────────────────────────────────────────────────────────────────
GOES_WITH = re.compile(rf"^(?:({food_sums.AMOUNT})\s*({food_sums.UNIT})?\s+)?(.*)$",re.I)
def need(line,known):
    """One line of a recipe as the owner typed it. An amount that cannot be turned into the food's own unit is left unknown."""
    text = " ".join(line.split()); extra = bool(re.search(r"\(?optional\)?|to taste",text,re.I))
    amount,word,rest = GOES_WITH.match(food_sums.plain(text)).groups(); id = food_receipt.match(re.sub(r"\(.*?\)","",rest or text),known) or food_receipt.match(text,known)
    if not id: return dict(foods=[],amounts=[],text=text,extra=extra)
    f = known[id]; n = None
    if amount:
        kind = word and food_sums.unit(word)
        # A cup of rice weighs something else than a cup of flour, so only a volume of what is counted by volume is taken.
        if kind: n = food_sums.size(f"{amount} {word}",f["base"],f["piece"]) if kind[0]!="ml" or f["base"]=="ml" else None
        elif f["base"]=="each": n = food_sums.size(amount,"each")
        # "1 loaf of bread" is no single slice. How many it holds is not known, so nothing is claimed.
        if f["base"]=="each" and f["size"]>1 and packed(word if kind else re.sub(r"\(.*?\)","",text),f): n = None
    return dict(foods=[id],amounts=[0 if "to taste" in text.lower() else n],text=text,extra=extra)
class Recipe(Dated):
    id:Id
    new:bool=False
    name:Text(80,1)
    minutes:int=Field(strict=True,ge=1,le=1440)
    servings:int=Field(strict=True,ge=1,le=50)
    chop:int=Field(default=0,strict=True,ge=0,le=2)
    needs:Text(4000,1)
    steps:Text(8000)=""
def lines(text): return [l.strip(" -•*\t") for l in text.splitlines() if l.strip(" -•*\t")]
@router.post("/recipes")
def keep_recipe(req:Recipe,authorization:str|None=Header(None)):
    def work(c,change):
        old = row(c,"food_recipes",req.id)
        if req.new and old or req.id in RECIPES: fail(409,"This recipe is there already")
        if not req.new and not old: fail(404,"No such recipe")
        if req.new and c.execute("SELECT count(*) FROM food_recipes").fetchone()[0]>=MOST_RECIPES: fail(409,f"Atlas holds at most {MOST_RECIPES} recipes of your own")
        given = lines(req.needs)
        if len(given)>60: fail(422,"At most 60 ingredients")
        if not given: fail(422,"Type the ingredients, one on a line")
        known = foods(c)
        change.put("food_recipes",req.id,name=req.name,minutes=req.minutes,chop=req.chop,servings=req.servings,needs=json.dumps([need(l,known) for l in given]),steps=json.dumps(lines(req.steps)))
        return f"{'Added' if req.new else 'Changed'} {req.name}",dict(recipe=req.id)
    return write(authorization,"recipe",req,work)
@router.post("/recipes/remove")
def remove_recipe(req:One,authorization:str|None=Header(None)):
    def work(c,change):
        r = row(c,"food_recipes",req.id) or fail(404,"Only your own recipes can be removed. Hide this one instead")
        change.drop("food_recipes",req.id); change.drop("food_marks",req.id)
        return f"Removed {r['name']}",dict(recipe=req.id)
    return write(authorization,"unrecipe",req,work)
class Liked(Dated):
    id:Id
    what:Literal["favorite","not favorite","hidden","shown"]
@router.post("/recipes/mark")
def like(req:Liked,authorization:str|None=Header(None)):
    def work(c,change):
        r = recipes(c).get(req.id) or fail(404,"No such recipe")
        change.put("food_marks",req.id,**{"favorite":int(req.what=="favorite")} if "favorite" in req.what else {"hidden":int(req.what=="hidden")})
        return dict([("favorite",f"{r['name']} is a favorite"),("not favorite",f"{r['name']} is no favorite"),("hidden",f"Hid {r['name']}"),("shown",f"Showed {r['name']} again")])[req.what],dict(recipe=req.id)
    return write(authorization,"like",req,work)
@router.post("/recipes/want")
def want(req:One,authorization:str|None=Header(None)):
    """Put what a recipe lacks on the list."""
    def work(c,change):
        r = recipes(c).get(req.id) or fail(404,"No such recipe"); seen = {f["id"]:f for f in view(c,req.today)["foods"]}
        lacks = food_sums.stand(r,seen)["missing"]
        if not lacks: fail(409,"Nothing is missing for this")
        for id in lacks: change.put("food_stock",id,wanted=1)
        return f"Put {len(lacks)} on the list for {r['name']}",dict(recipe=req.id,foods=lacks)
    return write(authorization,"want",req,work)
# ─── Undo ────────────────────────────────────────────────────────────────────
class Undo(Dated): seq:int=Field(strict=True,ge=1,le=2**53)
@router.post("/undo")
def undo(req:Undo,authorization:str|None=Header(None)):
    """Put every row of the last change back as it was. Only the last one: the rows of an earlier one may have changed since."""
    def op(c,actor):
        last = c.execute("SELECT seq,said,rows FROM food_undo ORDER BY seq DESC LIMIT 1").fetchone()
        if not last or last[0]!=req.seq: fail(409,"Something else changed since. Look at the button again")
        rows = json.loads(last[2]); undone = {i for t,i,_ in rows if t=="food_prices"}
        for table,id,before in rows:
            # Shopping keeps prices of foods too. One kept since would lose its food, or be read in another unit.
            if table=="food_foods" and id not in BOOK and (not before or before["base"]!=(row(c,table,id) or before)["base"]) and any(p not in undone for p, in c.execute("SELECT id FROM food_prices WHERE food=?",(id,))):
                fail(409,"A price was kept for this food since. Take that back first")
        for table,id,before in rows:
            if table not in TABLES: continue
            c.execute(f"DELETE FROM {table} WHERE id=?",(id,))
            if before: c.execute(f"INSERT INTO {table}({','.join(before)}) VALUES({','.join('?'*len(before))})",list(before.values()))
        c.execute("DELETE FROM food_undo WHERE seq=?",(req.seq,))
        return dict(said=last[1])
    return written(mutate(authorization,"owner","food:undo",req,op),req.today)
