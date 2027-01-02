"""The owner's shops, one shopping list with Food's in it, and what was paid where (SHOP-01).

Only the owner's sign-in reads or writes any of it. Atlas asks no shop for anything, buys nothing and spends nothing: a search
link is only stored and shown, and the owner's browser opens it. Food's list is read from Food and ticked there, so that it is
never a second copy. A price of a food is kept with Food's prices. Finance is read and not changed.
"""
import json, re
from datetime import date
from typing import Annotated, Literal
from urllib.parse import urlsplit
from fastapi import APIRouter, Header
from pydantic import Field
import food, food_receipt, food_sums
from core import Request, Strict, authenticate, fail, mutate, stamp, store

router = APIRouter(prefix="/v1/shops")
MOST_SHOPS,MOST_ITEMS,MOST_PRICES,UNDO,SHOWN = 200,500,5000,30,200
TABLES = {
    "shop_places":"name TEXT NOT NULL, kind TEXT NOT NULL, good_for TEXT NOT NULL, link TEXT NOT NULL, search TEXT NOT NULL, notes TEXT NOT NULL, bank TEXT NOT NULL, was TEXT NOT NULL",      # was: earlier names, which Food's prices may still carry
    "shop_items":"name TEXT NOT NULL, shop TEXT NOT NULL, note TEXT NOT NULL, at TEXT NOT NULL",      # what Food does not know
    "shop_prices":"key TEXT NOT NULL, name TEXT NOT NULL, day TEXT NOT NULL, store TEXT NOT NULL, cents INTEGER NOT NULL, size TEXT NOT NULL, at TEXT NOT NULL",
    "shop_food":"shop TEXT NOT NULL"}      # where the owner buys a food. The ID is the food's
UNDONE = {*TABLES,"food_prices"}      # a price of a food is a new row of Food's, which undo only takes out again

def tables(c):
    for name,columns in TABLES.items(): c.execute(f"CREATE TABLE IF NOT EXISTS {name}(id TEXT PRIMARY KEY, {columns})")
    c.execute("CREATE TABLE IF NOT EXISTS shop_undo(seq INTEGER PRIMARY KEY AUTOINCREMENT, said TEXT NOT NULL, rows TEXT NOT NULL)")
    c.execute("CREATE INDEX IF NOT EXISTS shop_prices_key ON shop_prices(key,day)")

class Change(food.Change):
    """One change of the owner, kept apart from Food's own changes."""
    def done(self,said):
        rows = [[t,i,b] for (t,i),b in self.before.items() if b!=food.row(self.c,t,i)]
        if rows:
            self.c.execute("INSERT INTO shop_undo(said,rows) VALUES(?,?)",(said,json.dumps(rows)))
            self.c.execute("DELETE FROM shop_undo WHERE seq<=(SELECT max(seq) FROM shop_undo)-?",(UNDO,))

# ─── Prices ──────────────────────────────────────────────────────────────────
def measured(p):
    """What a price can be held against: a size that can be read gives a rate, and anything else only the same words."""
    base = food_sums.counted_in(p["size"]) if p["size"] else None
    amount = base and food_sums.size(p["size"],base)
    return (base,p["cents"]/amount) if amount else (" "+p["size"].casefold(),p["cents"])
def standing(rows,today):
    """The last price paid, and the cheapest of the last year among each shop's newest of a like size. rows run from old to new."""
    said = lambda p: p and {k:p[k] for k in ("cents","size","store","day")}
    last = rows[-1]; kind = measured(last)[0]; since = food_sums.after(today,-food_sums.YEAR)
    newest = {p["store"].casefold():p for p in rows if since<=p["day"]<=today and measured(p)[0]==kind}
    best = min(newest.values(),key=lambda p:(measured(p)[1],p["store"])) if len(newest)>1 else None
    return dict(last=said(last),best=said(best))

# ─── Finance, read only ──────────────────────────────────────────────────────
PAYMENTS = re.compile(r"\b(?:payment|pymt|autopay|transfer)\b")
NOT_SPENT = ("ignore","transfer","debt_payment")
def spending(c,today):
    """This month's bank entries as (cents spent, words). None when there is none, which is not the same as nothing spent.
    The owner's own mark counts first, then their rules, then what the entry says about itself. Finance's figures may differ."""
    rows = c.execute("""SELECT t.cents,t.description,t.counterparty,e.counterparty,m.value,e.category,t.category FROM ledger_transactions t
        LEFT JOIN ledger_edits e ON e.part='edits' AND e.id=t.id
        LEFT JOIN ledger_marks m ON m.part='reclassified transactions' AND m.id=t.id
        WHERE t.part='transactions' AND t.day>=? AND t.day<=?""",(today[:8]+"01",today)).fetchall()
    if not rows: return None
    rules = [(" ".join(str(m).split()).casefold(),v) for m,v in c.execute("SELECT match,value FROM ledger_rules WHERE part='rules' ORDER BY seq") if m]
    out = []
    for cents,description,who,renamed,mark,category,given in rows:
        words = " ".join(" ".join(str(x) for x in (description,who,renamed) if x).split()).casefold()
        searched = " ".join(f"{words} {category or given or ''}".split()).casefold()      # a rule looks at the category too
        said = mark or next((v for m,v in rules if m in searched),None)
        left = said in NOT_SPENT if said else (category or given) in NOT_SPENT or PAYMENTS.search(words)
        if cents is not None and not left: out.append((-cents,words))      # money out is negative in Atlas
    return out
def spent(entries,shop):
    term = (shop["bank"] or shop["name"]).casefold().strip()
    if entries is None or len(term)<3: return None
    found = re.compile(rf"(?<![a-z0-9]){re.escape(term)}(?![a-z])")
    mine = [cents for cents,words in entries if found.search(words)]
    return dict(cents=sum(mine),entries=len(mine))

# ─── What the page reads ─────────────────────────────────────────────────────
def current_names(shops):
    """What a shop was or is called, to what it is called now."""
    return {old.casefold():s["name"] for s in shops for old in json.loads(s["was"])} | {s["name"].casefold():s["name"] for s in shops}
def view(c,today):
    kitchen = food.view(c,today); foods = {f["id"]:f for f in kitchen["foods"]}
    entries = spending(c,today)
    shops = [dict(s,spent=spent(entries,s)) for s in food.every(c,"shop_places","ORDER BY name COLLATE NOCASE")]
    by_id,by_name = {s["id"]:s for s in shops},{s["name"].casefold():s["id"] for s in shops}
    paid = {}
    for p in food.every(c,"shop_prices","ORDER BY day,at,id"): paid.setdefault(p["key"],[]).append(p)
    names = {f["name"].casefold():f["id"] for f in foods.values()}
    now = current_names(shops)      # Food's rows stay as they are, and are read under the shop's name of today
    known = food.foods(c)
    for id,rows in food.prices(c,today).items():
        if id not in foods: continue
        rows = [dict(p,store=now.get(p["store"].casefold(),p["store"])) for p in rows]
        foods[id]["price"],foods[id]["best"] = food.shown_price(rows[-1],known[id]),food.shown_price(food_sums.best_store(rows),known[id])
    for s in shops: del s["was"]
    items,twins = [],{}
    for i in food.every(c,"shop_items","ORDER BY at,id"):
        price = standing(paid[k],today) if (k := food_receipt.key(i["name"])) in paid else None
        row = dict(id=i["id"],name=i["name"],shop=i["shop"] if i["shop"] in by_id else "",note=i["note"],price=price)
        # One that Food has come to know since is that food, and stands on the list once.
        if id := names.get(i["name"].casefold()): twins[id] = row
        else: items.append(row)
    placed = {p["id"]:p["shop"] for p in food.every(c,"shop_food")}
    wanted = []
    for id in [*kitchen["shopping"],*(t for t in twins if t not in kitchen["shopping"])]:
        f,twin = foods[id],twins.get(id,{}); best = f["best"] or f["price"]
        # What the owner chose counts, also "no shop".
        if id in placed: shop = placed[id] if placed[id] in by_id else ""
        else: shop = twin.get("shop") or (by_name.get(best["store"].casefold(),"") if best else "")
        wanted.append(dict(id=id,name=f["name"],shop=shop,wanted=f["wanted"],staple=f["staple"],have=f["have"],item=twin.get("id"),note=twin.get("note",""),
            price=dict(last=f["price"],best=f["best"]) if f["price"] else twin.get("price")))
    things = [dict(name=rows[-1]["name"],**standing(rows,today),rows=[{k:p[k] for k in ("id","cents","size","store","day")} for p in reversed(rows[-20:])])
        for rows in sorted(paid.values(),key=lambda r:(r[-1]["day"],r[-1]["at"]),reverse=True)[:SHOWN]]
    kept = {s for s, in c.execute("SELECT DISTINCT store FROM food_prices WHERE store<>''")}|{p["store"] for rows in paid.values() for p in rows}
    undo = c.execute("SELECT seq,said FROM shop_undo ORDER BY seq DESC LIMIT 1").fetchone()
    kitchen_undo = kitchen["undo"]
    return dict(today=today,food_undo=kitchen_undo,many=len(paid),shops=shops,items=items,food=wanted,things=things,foods=[dict(id=f["id"],name=f["name"]) for f in foods.values()],
        food_prices=[dict(name=f["name"],last=f["price"],best=f["best"]) for f in foods.values() if f["price"]],
        stores=sorted({now.get(x.casefold(),x) for x in kept}|{s["name"] for s in shops},key=str.casefold),undo=undo and dict(seq=undo[0],said=undo[1]))
def written(result,today):
    with store(False) as c: return dict(result,view=view(c,today))
@router.get("")
def read(today:food.Day,authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner")
        return view(c,today)
def write(authorization,name,req,work):
    """One change by the owner. work(c,change) gives (what the undo button says, what to answer). The answer holds IDs and counts only."""
    def op(c,actor):
        change = Change(c); said,result = work(c,change); change.done(said)
        return result
    return written(mutate(authorization,"owner","shops:"+name,req,op),req.today)

# ─── Shops ───────────────────────────────────────────────────────────────────
HOST = re.compile(r"(?:[a-z0-9_](?:[a-z0-9_-]*[a-z0-9_])?\.)+[a-z][a-z0-9-]*[a-z0-9]\.?")
def address(text,what):
    """A link the owner may open. Atlas never does. Only what every browser can read is kept."""
    if not text: return ""
    try: u = urlsplit(text); u.port; good = u.scheme=="https" and HOST.fullmatch((u.hostname or "").encode("idna").decode()) and "@" not in u.netloc and "{" not in u.netloc
    except (ValueError,UnicodeError): good = False
    if not good or any(x.isspace() or x in "\\\"<>" or not x.isprintable() for x in text): fail(422,f"{what}: paste a whole address that starts with https://")
    return text
def searching(text):
    """The shop's own search with {q} where the item goes. zzz stands for it in a pasted results page."""
    if not text: return ""
    if "{q}" not in text: text,found = re.subn("(?i)zzz","{q}",text)
    if "{q}" not in text: fail(422,"Search link: search the shop for zzz, then paste the address of the results")
    return address(text,"Search link")
def shop_of(c,id): return food.row(c,"shop_places",id) or fail(404,"No such shop")
class Shop(food.Dated):
    id:food.Id
    new:bool=False
    name:food.Text(40,1)      # as long as the shop of a price may be
    kind:Literal["online","local"]
    good_for:food.Text(120)=""
    link:food.Text(300)=""
    search:food.Text(500)=""
    notes:food.Text(500)=""
    bank:food.Text(60)=""
@router.post("/shop")
def keep_shop(req:Shop,authorization:str|None=Header(None)):
    def work(c,change):
        old = food.row(c,"shop_places",req.id)
        if req.new and old: fail(409,"This shop was added already")
        if not req.new and not old: fail(404,"No such shop")
        others = [s for s in food.every(c,"shop_places") if s["id"]!=req.id]
        if any(s["name"].casefold()==req.name.casefold() for s in others): fail(409,f"{req.name} is there already")
        if req.new and len(others)>=MOST_SHOPS: fail(409,f"Atlas holds at most {MOST_SHOPS} shops")
        if req.bank and len(req.bank)<3: fail(422,"Name on bank entries: at least 3 letters")
        was = json.loads(old["was"]) if old else []
        if old and old["name"].casefold()!=req.name.casefold(): was = [*was,old["name"]][-10:]
        change.put("shop_places",req.id,name=req.name,kind=req.kind,good_for=req.good_for,link=address(req.link,"Link"),search=searching(req.search),notes=req.notes,bank=req.bank,was=json.dumps(was))
        # Its prices go by its name, and follow it.
        before = {x.casefold() for x in (req.name,old["name"] if old else req.name)}
        for id,store in c.execute("SELECT id,store FROM shop_prices").fetchall():
            if store.casefold() in before and store!=req.name: change.put("shop_prices",id,store=req.name)
        return f"{'Added' if req.new else 'Changed'} {req.name}",dict(shop=req.id)
    return write(authorization,"shop",req,work)
class One(food.Dated): id:Annotated[str,Field(min_length=1,max_length=100)]
@router.post("/shop/remove")
def remove_shop(req:One,authorization:str|None=Header(None)):
    """The shop goes. What is on the list stays, and so do the prices."""
    def work(c,change):
        s = shop_of(c,req.id)
        for id, in c.execute("SELECT id FROM shop_items WHERE shop=?",(req.id,)).fetchall(): change.put("shop_items",id,shop="")
        for id, in c.execute("SELECT id FROM shop_food WHERE shop=?",(req.id,)).fetchall(): change.drop("shop_food",id)
        change.drop("shop_places",req.id)
        return f"Removed {s['name']}",dict(shop=req.id)
    return write(authorization,"unshop",req,work)

# ─── The list ────────────────────────────────────────────────────────────────
def named(c): return {f["name"].casefold():f for f in food.foods(c).values()}
class Item(food.Dated):
    id:food.Id
    name:food.Text(80,1)
    shop:food.Id|Literal[""]=""
    note:food.Text(120)=""
@router.post("/items")
def add_item(req:Item,authorization:str|None=Header(None)):
    def work(c,change):
        if f := named(c).get(req.name.casefold()): fail(409,f"{f['name']} is a food. It goes on Food's list")
        if food.row(c,"shop_items",req.id): fail(409,"This was added already")
        if any(i["name"].casefold()==req.name.casefold() for i in food.every(c,"shop_items")): fail(409,f"{req.name} is on the list already")
        if c.execute("SELECT count(*) FROM shop_items").fetchone()[0]>=MOST_ITEMS: fail(409,f"The list holds at most {MOST_ITEMS} things")
        if req.shop: shop_of(c,req.shop)
        change.put("shop_items",req.id,name=req.name,shop=req.shop,note=req.note,at=stamp())
        return f"Added {req.name} to the list",dict(item=req.id)
    return write(authorization,"item",req,work)
class Move(food.Dated):
    id:food.Id
    food:Annotated[bool,Field(strict=True)]
    shop:food.Id|Literal[""]
@router.post("/place")
def place(req:Move,authorization:str|None=Header(None)):
    """Say where one thing on the list is bought."""
    def work(c,change):
        shop = shop_of(c,req.shop)["name"] if req.shop else "no shop"
        if req.food:
            name = food.food(food.foods(c),req.id)["name"]
            change.put("shop_food",req.id,shop=req.shop)
        else:
            name = (food.row(c,"shop_items",req.id) or fail(404,"No longer on the list"))["name"]
            change.put("shop_items",req.id,shop=req.shop)
        return f"Put {name} under {shop}",dict(item=req.id)
    return write(authorization,"place",req,work)
@router.post("/items/remove")
def remove_item(req:One,authorization:str|None=Header(None)):
    """Got, or not wanted any more."""
    def work(c,change):
        i = food.row(c,"shop_items",req.id) or fail(404,"No longer on the list")
        change.drop("shop_items",req.id)
        return f"Took {i['name']} off the list",dict(item=req.id)
    return write(authorization,"unitem",req,work)

# ─── Prices paid ─────────────────────────────────────────────────────────────
EXTRA = re.compile(r"(?i)\b(?:shipping|handling|delivery|gift ?wrap|service fee|bag fee|tip|deposit)\b")      # charged, and nothing to buy again
class Pasted(Strict):
    request_id:str|None=Field(default=None,max_length=96)      # the page sends one with everything. This keeps nothing
    today:food.Day
    text:str=Field(max_length=food_receipt.LONGEST)
@router.post("/read")
def read_text(req:Pasted,authorization:str|None=Header(None)):
    """The rows a pasted receipt or order confirmation seems to hold. Nothing of it is kept."""
    with store(False) as c:
        authenticate(c,authorization,"owner")
        text = "".join(x if x.isprintable() or x=="\n" else " " for x in req.text.replace("\r","\n"))
        got = food_receipt.read(text,req.today,{},{},[s["name"] for s in food.every(c,"shop_places")])
        return dict(rows=[dict(name=r["label"],cents=round(r["cents"]/r["qty"]),size=r["size"],keep=not EXTRA.search(r["label"])) for r in got["rows"] if r["cents"]>0],
            **{k:got[k] for k in ("day","store","more","uneven","differs","left")})
class Paid(Strict):
    name:food.Text(80,1)
    cents:Annotated[int,Field(strict=True,ge=1,le=1_000_000)]
    size:food.Text(20)=""
class Prices(food.Dated):
    id:food.Id
    day:food.Day
    store:food.Text(40,1)
    rows:Annotated[list[Paid],Field(min_length=1,max_length=food_receipt.MOST_ROWS)]
@router.post("/prices")
def add_prices(req:Prices,authorization:str|None=Header(None)):
    def work(c,change):
        if req.day>req.today: fail(422,"The day is in the future")
        if food.row(c,"shop_prices",req.id+".0") or food.row(c,"food_prices",req.id+".0"): fail(409,"These prices are saved already")
        known,at = named(c),stamp()
        more = sum(r.name.casefold() not in known for r in req.rows)
        if more and c.execute("SELECT count(*) FROM shop_prices").fetchone()[0]+more>MOST_PRICES: fail(409,f"Atlas holds at most {MOST_PRICES} prices here")
        where = current_names(food.every(c,"shop_places")).get(req.store.casefold(),req.store)
        for n,r in enumerate(req.rows):
            if f := known.get(r.name.casefold()):
                amount,assumed = food.amount_of(r.size,f)
                change.put("food_prices",f"{req.id}.{n}",trip=None,food=f["id"],day=req.day,store=where,label="",cents=r.cents,amount=amount,assumed=int(assumed),at=at)
            else: change.put("shop_prices",f"{req.id}.{n}",key=food_receipt.key(r.name) or r.name.casefold(),name=r.name,day=req.day,store=where,cents=r.cents,size=r.size,at=at)
        return f"Kept {len(req.rows)} price{'' if len(req.rows)==1 else 's'} from {where}",dict(prices=len(req.rows))
    return write(authorization,"prices",req,work)
@router.post("/prices/remove")
def remove_price(req:One,authorization:str|None=Header(None)):
    def work(c,change):
        p = food.row(c,"shop_prices",req.id) or fail(404,"No such price")
        change.drop("shop_prices",req.id)
        return f"Removed a price of {p['name']}",dict(price=req.id)
    return write(authorization,"unprice",req,work)

# ─── Undo ────────────────────────────────────────────────────────────────────
class Undo(food.Dated): seq:int=Field(strict=True,ge=1,le=2**53)
@router.post("/undo")
def undo(req:Undo,authorization:str|None=Header(None)):
    """Put every row of the last change back as it was. Only the last one: the rows of an earlier one may have changed since."""
    def op(c,actor):
        last = c.execute("SELECT seq,said,rows FROM shop_undo ORDER BY seq DESC LIMIT 1").fetchone()
        if not last or last[0]!=req.seq: fail(409,"Something else changed since. Look at the button again")
        for table,id,before in json.loads(last[2]):
            if table not in UNDONE: continue
            c.execute(f"DELETE FROM {table} WHERE id=?",(id,))
            if before: c.execute(f"INSERT INTO {table}({','.join(before)}) VALUES({','.join('?'*len(before))})",list(before.values()))
        c.execute("DELETE FROM shop_undo WHERE seq=?",(req.seq,))
        return {}
    return written(mutate(authorization,"owner","shops:undo",req,op),req.today)
