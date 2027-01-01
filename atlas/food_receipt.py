"""Reads the text of a shop's receipt (FOOD-01). Nothing is stored here, and a row is only a proposal until the owner has seen it.

A phone that reads a receipt may give the names and the prices line by line, or all names and then all prices. Both are read.
"""
import re
from datetime import date
from functools import lru_cache
from string import capwords
import food_sums

LONGEST,MOST_ROWS = 20_000,150
PRICE = r"(-?\s?\$?\s?-?\d{1,4}[.,]\s?\d{2}-?)"
ENDS = re.compile(rf"^(.*?)\s*{PRICE}\s*(?:[A-Z*]{{1,3}}|\d)?$")
TOTALS = re.compile(r"(?:grand |order |net )?total(?: due| sale| amount| to pay)?|balance(?: due)?|amount due")
SUBTOTALS = ("subtotal","sub total","sub-total")
# A payment, or what a shop says about itself. Words such as chip, snap and change also stand in the names of foods, so they count only as a payment writes them.
PAYS = re.compile(r"^\W*(?:sub\s?-?total|total\W*$|(?:grand |order )?total (?:sav|items?|number|due|sale|amount|purch|tend)|balance\b(?! bar)|cash\b|change\W*$|change due|amount\b|you saved|items? sold|items?\W*$|number of items|item count|points|rewards?\b)|"
    r"\b(?:debit|credit|visa|mastercard|master card|amex|american express|discover|ebt|tender(?:ed)?|payment|approved|auth(?:orization)?|account|acct|balance due|contactless|emv)\b|"
    r"\bsnap (?:food|ben|bal|paid|tend|purch|card)|\bchip (?:read|card|insert)|\bcard\W*(?:#|no\b|num|x{2,}|\*|\d|$)|\b(?:aid|tid|ref|tvr)\W*(?:[a-f]*\d)",re.I)
NOISE = re.compile(r"\b(?:cashier|register|store\s*#|thank|www|http|receipt|survey|phone|tel|served)\b",re.I)
# Bought, but never food.
FEE = re.compile(r"\b(?:deposit|dep|crv|bag fee|bag charge)\b",re.I)
# The parts of a shop, printed between the names.
HEADING = re.compile(r"\W*(?:dairy|produce|grocery|groceries|meat|seafood|deli|bakery|frozen|frozen foods?|beverages?|drinks|snacks|pantry|household|health|beauty|general|general merchandise|gm|taxable|non-?taxable|food|nonfood|misc|items?|qty|price|description)\W*",re.I)
DISCOUNT = re.compile(r"\b(?:savings?|coupon|discount|markdown|mfr)\b|^\W*(?:sale|sc|promo|promotion)\W*$|\boff\W*$",re.I)
WEIGHED = re.compile(r"(\d{1,3}\.\d{1,3})\s*(lbs?|kg|oz)\b\.?\s*(?:net)?\s*(?:@|x|/|at)",re.I)
COUNTED = re.compile(r"^\s*(\d{1,2})\s*(?:@|x|ea\b|at)\s*(?:\d{1,2}\s*/\s*)?\$?\d{1,3}[.,]\d{2}",re.I)
INLINE = re.compile(r"^(.*[A-Za-z]{2}.*?)\s+(\d{1,2})\s*(?:@|x)\s*(?:\d{1,2}\s*/\s*)?\$?\d{1,3}[.,]\d{2}$",re.I)      # "BLK BEANS 3 @ 0.99" before its price
LEADING = re.compile(r"^([2-9])\s+(?!(?:grain|cheese|bean|way|layer|musketeers|lit|ltr|piece|pc|pack|pk|ct|count|roll|ply|in|inch|doz|alarm|minute|min|percent)[a-z]*\b)(?=[A-Za-z]{3})",re.I)
SIZE = re.compile(r"(?<![\w.])((?:\d{1,2}\s?x\s?)?(?:\d/\d|\d{1,3}(?:\.\d{1,2})?)\s?-?(?:fl\s?oz|oz|lbs?|gal|qt|pt|ct|pk|kg|g|ml|l|dz|doz))\b",re.I)
WORD = re.compile(r"\b(half\s?|hlf\s?)?(gallon|gal|dozen|doz|dz)\b",re.I)      # a size without a number
DAY = re.compile(r"(?<!\d)(\d{1,2})[/-](\d{1,2})[/-](\d{4}|\d{2})(?!\d)")
ISO = re.compile(r"(?<!\d)(\d{4})-(\d\d)-(\d\d)(?!\d)")
# How shops shorten words.
SHORT = {k:v for v,ks in {"milk":"mlk","chicken":"chkn chk ckn chix","breast":"brst brest","thigh":"thgh thghs","ground":"grnd gr gnd","beef":"bf","cheddar":"chdr ched chd","cheese":"chs chz ches","butter":"btr bttr buttr",
    "peanut":"pnt pnut pb","yogurt":"yog ygrt yogrt","tomato":"tom tmto toma","tomatoes":"toms","potato":"pot ptto","potatoes":"potatos ptoes","banana":"banan ban","bananas":"bnnas","spaghetti":"spag spgh","onion":"onin","onions":"onins","bread":"brd","whole":"whl","white":"wht",
    "wheat":"whe","frozen":"frz frzn fzn","vegetables":"veg vegs vegetable veggies","shredded":"shrd shred shrdd","mozzarella":"mozz","cream":"crm","juice":"jce jc","tortilla":"tort","tortillas":"torts","strawberries":"strawb strwbry","broccoli":"broc brocc",
    "pepper":"ppr pepr","green":"grn","spinach":"spin spnch","sausage":"saus ssg","noodles":"ndl noodle","sauce":"sce sc","beans":"bns","black":"blk","corn":"crn","large":"lg lrg","macaroni":"mac","turkey":"trky tky","greek":"grk","cereal":"crl","crackers":"crkr","carrots":"carr"}.items() for k in ks.split()}

def cents(text):
    """A price as printed, in cents. A minus may stand in front or behind."""
    n = int(re.sub(r"\D","",text))
    return -n if "-" in text else n
def key(label):
    """What is the same about a name from one receipt to the next: its words without codes, signs and capitals."""
    return " ".join(w for w in re.findall(r"[a-z0-9%]+",label.lower()) if not re.fullmatch(r"\d{4,}",w))[:80]
def stem(w): return w[:-3]+"y" if w.endswith("ies") and len(w)>4 else w[:-2] if w.endswith("oes") else w[:-1] if w.endswith("s") and not w.endswith("ss") and len(w)>3 else w
# What holds the name of a food and is something else. Atlas then asks instead of guessing.
OTHER = """potato chips, kettle chips, corn chips, chips potato, tomato paste, almond milk, oat milk, soy milk, rice milk, milk chocolate, chocolate milk, rice krispies, rice cakes, peanut butter cups, apple sauce, apple pie, banana bread, bread crumbs,
    corn starch, corn bread, corn dogs, cream soda, coffee creamer, coffee filters, ice cream cone, dog food, cat food, baby food, butter crackers, butter cookies, egg rolls, egg noodles, garlic bread frozen, onion rings, cheese puffs, cheese crackers,
    chicken nuggets, chicken broth cubes, beef jerky, turkey bacon, fruit snacks, lemon pepper, tea towels, potato salad, pasta salad, chicken salad, tuna salad, egg salad""".split(",")
@lru_cache(4096)
def told(text): return [stem(SHORT.get(w,w)) for w in key(text).split()]
def match(label,foods):
    """The food whose words are all in the name. The one with most words wins, then the longest."""
    have,best = set(told(label)),None
    for said in OTHER:
        if (w := set(told(said)))<=have and (score := (len(w),sum(map(len,w))))>(best or ((0,0),))[0]: best = (score,None)
    # Dry beans have to be soaked and boiled for long, so they are never taken for a can. Neither is a pound of beans.
    dry = bool(have & {"dry","dried"} or re.search(r"\d\s*lbs?\b",label,re.I))
    for f in foods.values():
        if dry and f["name"].endswith(", canned"): continue
        for said in (f["name"],*f["words"]):
            w = set(told(said))
            if w and w<=have and (score := (len(w),sum(map(len,w))))>(best or ((0,0),))[0]: best = (score,f["id"])
    return best and best[1]

def idle(line):
    """Between the names of a column and no name: a part of the shop, a day, a time or the letter of a tax."""
    return bool(HEADING.fullmatch(line)) or not re.search(r"[A-Za-z]{3}",re.sub(r"\b(?:mon|tue|wed|thu|fri|sat|sun)[a-z]*\b","",line,flags=re.I))
def pair(lines):
    """(text, cents or None) for each line of names, whichever way the columns came, and whether the two columns were not of one length."""
    out,names,uneven = [],[],False
    def flush():
        out.extend((n,None) for n in names); names.clear()
    at = 0
    while at<len(lines):
        line = lines[at]; found = ENDS.match(line)
        if aside(line) and found and re.search(r"\d[.,]\d{2}",found[1].partition("@")[2]):      # "1.24 lb @ 0.59 0.73" under a name without a price
            if names and not aside(names[-1]): name = names.pop(); flush(); out.append((name,cents(found[2])))
            else: flush()
            out.append((found[1],None)); at += 1; continue
        if found and re.search(r"[A-Za-z]{2}",found[1]) and not aside(line):
            flush(); out.append((found[1],cents(found[2]))); at += 1
        elif found and not re.search(r"[A-Za-z]{2}",found[1]) and not aside(line):
            prices = []
            while at<len(lines) and (f := ENDS.match(lines[at])) and not re.search(r"[A-Za-z]{2}",f[1]) and not COUNTED.match(lines[at]): prices.append(cents(f[2])); at += 1
            # Lines that only say a weight or a count have no price of their own. What stands above the first item is the shop's heading.
            own = sum(not aside(n) and not idle(n) for n in names); uneven = uneven or len(prices)>1 and own!=len(prices); skip,seen,given = max(0,own-len(prices)),0,iter(prices)
            for n in names:
                if aside(n) or idle(n): out.append((n,None)); continue
                out.append((n,next(given,None) if seen>=skip else None)); seen += 1
            names.clear(); out.extend(("",p) for p in given)
        else: names.append(line); at += 1
    flush()
    return out,uneven
def by_weight(size):
    """A weight such as 1.24 lb is of one purchase, and not the size of a package."""
    return bool(re.fullmatch(r"\d{1,3}\.\d{1,3}\s*(?:lbs?|kg|oz)",size.strip(),re.I))
def aside(line): return bool(WEIGHED.search(line) or COUNTED.match(line))
def comes_to(line):
    """What a weight or a count with its price comes to, in cents, or None."""
    m = re.search(r"(\d{1,3}(?:\.\d{1,3})?)\s*(?:lbs?|kg|oz|ea)?\b\.?\s*(?:net)?\s*(?:@|x|at)\s*(?:1\s*lb\s*/\s*|(\d{1,2})\s*/\s*)?\$?\s?(\d{1,3})[.,](\d{2})",line,re.I)
    return m and round(float(m[1])*int(m[3]+m[4])/(int(m[2] or 1) or 1))
def when(text,today):
    """The day on the receipt, if it is a real one that is not in the future and not older than a year."""
    for m in ISO.finditer(text):
        try: d = date(int(m[1]),int(m[2]),int(m[3]))
        except ValueError: continue
        if 0<=(date.fromisoformat(today)-d).days<=365: return d.isoformat()
    for m in DAY.finditer(text):
        try: d = date(int(m[3]) if len(m[3])==4 else 2000+int(m[3]),int(m[1]),int(m[2]))
        except ValueError: continue
        if 0<=(date.fromisoformat(today)-d).days<=365: return d.isoformat()

def read(text,today,foods,names,stores):
    """What the receipt seems to say. names: what the owner taught, as key to (food or "", size). stores: the owner's own."""
    lines = [" ".join(l.split())[:300] for l in text.splitlines()]; lines = [l for l in lines if l]
    first = lines[0] if lines else ""
    rows,total,subtotal,tax,left,off,hint = [],None,None,0,[],[],None
    paired,uneven = pair(lines)
    for label,price in paired:
        bare = re.sub(r"[^a-z -]","",label.lower()).strip()
        if price is not None and bare in SUBTOTALS: subtotal = price; continue
        if price is not None and TOTALS.fullmatch(bare): total = price if total is None else total; continue
        if price is not None and re.search(r"\btax\b",label,re.I): tax += price; continue
        if price is None and aside(label):
            # Most shops print the weight under the name, and some above it. Under a row that has its price it belongs to that row.
            about = dict(size=" ".join(WEIGHED.search(label).groups()),qty=1) if WEIGHED.search(label) else dict(qty=int(COUNTED.match(label)[1]))
            worth = comes_to(label)
            if rows and not rows[-1]["said"] and (worth is None or abs(worth-rows[-1]["cents"])<=1): rows[-1].update(about,said=True)
            else: hint = about
            continue
        if PAYS.search(label): continue
        if price is None:
            if NOISE.search(label) or idle(label): continue
            if re.search(r"[A-Za-z]{3}",label): left.append(label[:80])
            continue
        if price<0 or (DISCOUNT.search(label) and not match(label,foods)):
            if rows: off.append((len(rows)-1,-abs(price)))
            continue
        if not label: left.append(f"${price//100}.{price%100:02}"); continue
        many = 1
        if m := INLINE.match(label): label,many = m[1],max(1,int(m[2]))
        elif m := LEADING.match(label): label,many = label[m.end():],int(m[1])
        inside = SIZE.search(label); name = re.sub(r"^\W*\d{5,}\s*|\s+\d{5,}\b.*$","",label).strip(" *.-")[:80] or label[:80]
        bare = None if inside else WORD.search(label)
        row = dict(label=name,cents=price,qty=many,size=" ".join(inside[1].split()) if inside else ("1/2 " if bare[1] else "1 ")+bare[2].lower() if bare else "",said=many>1)
        if hint: row.update(hint,said=True); hint = None
        rows.append(row)
    def adds(rows): return sum(r["cents"] for r in rows)
    target = subtotal if subtotal is not None else total-tax if total is not None else None
    # Some shops print the price before a saving, and some after it. The sum says which.
    if off and not (target is not None and adds(rows)==target):
        for n,cut in off: rows[n]["cents"] = max(0,rows[n]["cents"]+cut)
    cutoff = rows[:MOST_ROWS]
    for r in cutoff:
        r.pop("said"); known = names.get(key(r["label"]))
        if known: r.update(food=known[0] or None,skip=not known[0],sure=True,size=r["size"] or known[1])
        elif FEE.search(r["label"]): r.update(food=None,skip=True,sure=True)
        else: r.update(food=match(r["label"],foods),skip=False,sure=False)
        if r["food"] and r["food"] in foods and r["size"] and food_sums.size(r["size"],foods[r["food"]]["base"],foods[r["food"]]["piece"]) is None: r["size"] = ""
        if r["food"] and r["food"] not in foods: r["food"],r["sure"] = None,False
    low = text.lower(); store = next((s for s in sorted(stores,key=len,reverse=True) if re.search(rf"(?<!\w){re.escape(s.lower())}(?!\w)",low)),"")
    # A store that is new here is most likely the first line, above anything with a price. The owner sees it and can change it.
    if not store and first and re.fullmatch(r"[A-Za-z][A-Za-z '&.-]{2,39}",first) and first in left: left.remove(first); store = capwords(first) if first.isupper() else first
    return dict(rows=cutoff,left=list(dict.fromkeys(left))[:40],day=when(text,today),store=store,total=total,
        differs=adds(rows)-target if target is not None and rows else None,uneven=uneven,more=max(0,len(rows)-MOST_ROWS))
