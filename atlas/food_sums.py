"""The sums of the Food app (FOOD-01): sizes, how much is left, what a food costs and which recipe comes first.

Nothing here reads the database or the clock. Amounts are in grams, milliliters or pieces. Money is in cents.
"""
import re
from datetime import date, timedelta
from statistics import median

UNITS = {"g":("g",1),"gram":("g",1),"kg":("g",1000),"oz":("g",28.3495),"ounce":("g",28.3495),"lb":("g",453.592),"pound":("g",453.592),
    "ml":("ml",1),"l":("ml",1000),"liter":("ml",1000),"floz":("ml",29.5735),"cup":("ml",236.588),"pt":("ml",473.176),"pint":("ml",473.176),"qt":("ml",946.353),"quart":("ml",946.353),
    "gal":("ml",3785.41),"gallon":("ml",3785.41),"tbsp":("ml",14.787),"tablespoon":("ml",14.787),"tsp":("ml",4.929),"teaspoon":("ml",4.929),
    "ct":("each",1),"count":("each",1),"pk":("each",1),"pack":("each",1),"ea":("each",1),"each":("each",1),"can":("each",1),"jar":("each",1),"box":("each",1),"bag":("each",1),"head":("each",1),"clove":("each",1),"slice":("each",1),"dozen":("each",12),"doz":("each",12),"dz":("each",12)}
NUMBER = r"(?:\d{1,5}(?:\.\d{1,3})?|\.\d{1,3})"
AMOUNT = rf"(?:{NUMBER}\s+\d/\d{{1,2}}|\d{{1,2}}/\d{{1,2}}|{NUMBER})"
UNIT = r"(?:fl\.?\s*oz|[a-z]+)\.?"
MOST = 100_000      # of anything in one package

def number(text):
    """"1 1/2", "3/4" or "2.5" as a number."""
    total = 0
    for part in text.split():
        top,_,bottom = part.partition("/")
        if bottom and not int(bottom): raise ValueError
        total += float(top)/int(bottom) if bottom else float(top)
    return total
def unit(word):
    """(kind, how many of the base) for a unit as it is written, or None."""
    w = re.sub(r"[.\s]","",word.lower())
    return UNITS.get(w) or (UNITS.get(w[:-1]) if w.endswith("s") else None) or (UNITS.get(w[:-2]) if w.endswith("es") else None)
def size(text,base,piece=None):
    """A package as typed, such as "16 oz", "2 x 15 oz", "1 gal" or "12", in the unit its food is counted in. None when it does not say.
    piece: what one weighs in grams, for a food that is counted and sold by weight, such as bananas."""
    t = re.sub(r"(?<=\d)-(?=[a-z])"," "," ".join(text.lower().split()))
    found = re.fullmatch(rf"(?:(\d{{1,3}})\s*x\s*)?({AMOUNT})\s*({UNIT})?",t)
    if not found: return None
    times,amount,word = found.groups()
    try: n = number(amount)*int(times or 1)
    except ValueError: return None
    if word is None: out = n if base=="each" else None
    else:
        known = unit(word)
        if not known: return None
        kind,many = known
        # Ounces on a bottle are of volume, and a cup of yogurt is near its weight in grams, so the two count as one.
        if kind=="g" and base=="ml" and "oz" in word.replace("ounce","oz"): kind,many = "ml",29.5735
        out = n*many if kind==base or {kind,base}=={"g","ml"} else n*many/piece if kind=="g" and piece else None
    return out if out and 0<out<=MOST else None
def counted_in(text):
    """What a new food is counted in, by the unit of its package: g, ml or each. None when it cannot be read."""
    word = re.search(r"[a-z][a-z.\s]*$",re.sub(r"(?<=\d)\s*x\s*(?=\d)"," ",text.lower().strip()))
    if not word: return "each" if size(text,"each") else None
    known = unit(word[0]); return known and known[0]
def words(amount,base):
    """An amount in the words of a package in an American shop."""
    def n(x): return f"{x:.2f}".rstrip("0").rstrip(".")
    if base=="each": return f"{n(amount)} ct"
    if base=="ml": return f"{n(amount/3785.41)} gal" if amount>=1800 else f"{n(round(amount/29.5735,1))} fl oz"
    return f"{n(amount/453.592)} lb" if amount>=900 else f"{n(round(amount/28.3495,1))} oz"

# ─── What is left ────────────────────────────────────────────────────────────
LOW,OUT = .35,.05      # of what was bought
LEVELS = ("plenty","low","out")
def level(held,used):
    left = 1-used/held if held else 1
    return "out" if left<=OUT else "low" if left<=LOW else "plenty"
def after(day,days): return (date.fromisoformat(day)+timedelta(days=days)).isoformat() if days is not None else None
def between(a,b): return (date.fromisoformat(b)-date.fromisoformat(a)).days
FROZEN = 120           # days a food keeps once it is frozen
def soon(until,bought,today):
    """"past" its rough date, "soon" in the last third of its time or the last two days, or nothing. Only for what is there."""
    if not until: return None
    left = between(today,until)
    if left<0: return "past"
    whole = between(bought,until) if bought else 0
    return "soon" if left<=min(7,max(2,whole//3)) else None

# ─── Prices ──────────────────────────────────────────────────────────────────
YEAR,ENOUGH = 365,3
def unit_price(p): return p["cents"]/p["amount"]
def judge(cents,amount,earlier):
    """One price against the owner's own of the last year: the word for it, and what it was held against."""
    if len(earlier)<ENOUGH: return dict(word="unknown",known=len(earlier))
    now,rates = cents/amount,[unit_price(p) for p in earlier]
    best,usual = min(rates),median(rates)
    # The price it always has is no reason to buy more, also when nothing was ever lower.
    word = "lowest" if now<=best*1.005 and now<=usual*.95 else "good" if now<=usual*.9 else "usual" if now<=usual*1.1 else "high"
    return dict(word=word,known=len(rates),best_cents=round(best*amount),usual_cents=round(usual*amount))
def how_many(days,bought,amount):
    """Packages worth buying at a good price: what goes by in the time it keeps, two months at most. None without three purchases
    on different days."""
    dates = sorted({b["day"] for b in bought})
    if len(dates)<ENOUGH or not (span := between(dates[0],dates[-1])): return None
    # What the last purchase brought is not used yet, so it does not count.
    a_day = sum(b["amount"] for b in bought if b["day"]!=dates[-1])/span
    return max(1,min(6,int(a_day*min(days or 60,60)/amount)))
def latest(prices):
    """The newest price at each store. prices run from old to new."""
    return {p["store"]:p for p in prices if p["store"]}
def best_store(prices):
    by = latest(prices)
    return min(by.values(),key=lambda p:(unit_price(p),p["store"])) if by else (prices[-1] if prices else None)
def one_stop(wanted):
    """What buying everything in one store costs beside the cheapest store for each. wanted: for each food, (usual package, its prices).
    Only foods with a price count, and only stores that have a price for every one of those."""
    known = [(amount,latest(prices)) for amount,prices in wanted]
    known = [(a,by) for a,by in known if by]
    if len(known)<2: return None
    split = sum(min(unit_price(p) for p in by.values())*a for a,by in known)
    stops = len({min(by.values(),key=lambda p:(unit_price(p),p["store"]))["store"] for a,by in known})
    every = set.intersection(*[set(by) for _,by in known])
    if stops<2: return None
    totals = sorted((round(sum(unit_price(by[s])*a for a,by in known)),s) for s in every)
    if totals and totals[0][0]<=round(split): return None      # one store is as cheap as the round trip
    return dict(foods=len(known),stores=stops,split_cents=round(split),store=totals[0][1] if totals else None,cents=totals[0][0] if totals else None)

# ─── Recipes ─────────────────────────────────────────────────────────────────
def stand(recipe,foods):
    """Which food serves each need, what is missing, what spoils soon, and what a serving costs. foods: id to food, as the page sees it."""
    uses,missing,finishing,check = [],[],[],[]
    cents = kcal = 0.0; unknown = 0; about = False; kcal_known = True
    for need in recipe["needs"]:
        known = [(f,a) for f,a in zip(need["foods"],need["amounts"]) if f in foods]
        nothing = bool(known) and all(a==0 for _,a in known)
        have = [(f,a) for f,a in known if foods[f]["have"]]
        # Of two that would do, the one that spoils first goes first.
        have.sort(key=lambda x:foods[x[0]]["soon"]!="soon")
        pick = have[0] if have else known[0] if known else None
        row = dict(text=need["text"],extra=need["extra"],food=pick and pick[0],have=bool(have),other=bool(pick and pick[0]!=need["foods"][0]),
            instead=[f for f,_ in known if pick and f!=pick[0]],amount=pick and pick[1],counted=not nothing)
        uses.append(row)
        if nothing: continue
        if not have and need["extra"]: continue
        if not pick: unknown += 1; kcal_known = False; continue      # the owner's own words that fit no food
        if not have: missing.append(pick[0])
        f,amount = foods[pick[0]],pick[1]
        if have and f["soon"]=="soon": finishing.append(f["id"])
        if have and f["soon"]=="past": check.append(f["id"])
        if amount is None or f["price"] is None: unknown += 1
        else: cents += f["price"]["rate"]*amount; about = about or f["price"]["assumed"]
        if amount is None or f["kcal"] is None: kcal_known = False
        else: kcal += f["kcal"]*amount/(1 if f["base"]=="each" else 100)
    n = recipe["servings"]
    return dict(uses=uses,missing=list(dict.fromkeys(missing)),finishing=list(dict.fromkeys(finishing)),check=list(dict.fromkeys(check)),
        cents=round(cents/n) if cents else None,unknown=unknown,about=about,kcal=round(kcal/n/10)*10 if kcal and kcal_known else None,
        per_dollar=round(kcal/cents*100/10)*10 if cents and not unknown and kcal and kcal_known else None)
def order(r,today):
    """What comes first: nothing missing, then what uses up food, then liked, little chopping, low cost and short time."""
    lately = bool(r["last"] and 0<=between(r["last"],today)<4)
    cost = r["cents"] if r["cents"] is not None and not r["unknown"] else 300      # unknown is neither cheap nor dear
    return (min(len(r["missing"]),3),len(r["missing"]),lately,-len(r["finishing"]),not r["favorite"],r["chop"],cost//75,r["minutes"],r["name"])
