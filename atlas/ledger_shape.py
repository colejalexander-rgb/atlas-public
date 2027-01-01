"""What the older finance app's files look like, and how each record is kept in Atlas. Nothing here opens a file.

In that app a positive transaction amount is money out. In Atlas a positive amount is money in. take() and give() turn
the sign round, once each way, and nothing else may. A balance keeps the sign the bank gave it.

Whatever a column cannot give back exactly as it was, such as an unknown field or "12.50" where the app would write
"12.5", is kept beside the record in `extra`. Code that changes a column later has to remove its field from there.
"""
import json, math, re, unicodedata
from functools import lru_cache
from datetime import date
from urllib.parse import unquote
from screen import SHAPES

class Problem(Exception): pass

RECORDS = "finance-data"
FILES = (RECORDS,"analysis-settings","transaction-overrides","budget-settings","projection-settings","card-payment-decisions")
# Column, the older app's field and what it holds. "out" is a transaction amount as text, "text money" and "money" are
# balances and prices as text and as a number.
TABLES = dict(
    ledger_accounts=(("institution","institution","text"),("name","name","text"),("kind","type","text"),("subtype","subtype","text"),("currency","currency","text"),
        ("source","source","text"),("balance_cents","ledger","text money"),("available_cents","available","text money"),("balance_day","balanceDate","text")),
    ledger_transactions=(("account","accountId","text"),("day","date","day"),("cents","amount","out"),("description","description","text"),
        ("counterparty","counterparty","text"),("category","category","text"),("status","status","text"),("source","source","text")),
    ledger_balances=(("account","accountId","text"),("cents","rawBalance","money"),("day","providerBalanceDate","text"),("seen","capturedAt","text")),
    ledger_edits=(("category","category","text"),("counterparty","counterparty","text"),("note","note","text"),("loan","loanId","text")),
    ledger_marks=(("value","value","text"),),
    ledger_categories=(("label","label","text"),("color","color","text")),
    ledger_rules=(("match","match","text"),("value","classification","text")),
    ledger_bills=(("name","name","text"),("cents","amount","money"),("due_day","dueDay","whole")))
# What the records are called here, their file and section, how they are listed there, and their table. "own" records
# carry the ID they are listed under, "other" ones are listed under another record's ID, and "word" is an ID and a word.
SECTIONS = (
    ("accounts",RECORDS,"accounts","own","ledger_accounts"),
    ("transactions",RECORDS,"transactions","own","ledger_transactions"),
    ("card balances",RECORDS,"cardBalanceSnapshots","list","ledger_balances"),
    ("edits","transaction-overrides",None,"other","ledger_edits"),
    ("reclassified transactions","analysis-settings","overrides","word","ledger_marks"),      # "ignore" hides one
    ("needs and wants","analysis-settings","spendingTypeOverrides","word","ledger_marks"),
    ("recategorized transactions","analysis-settings","expenseCategoryOverrides","word","ledger_marks"),
    ("account types","analysis-settings","accountTypeOverrides","word","ledger_marks"),
    ("categories","analysis-settings","expenseCategories","list","ledger_categories"),
    ("rules","analysis-settings","rules","list","ledger_rules"),
    ("needs and wants rules","analysis-settings","spendingTypeRules","list","ledger_rules"),
    ("category rules","analysis-settings","expenseCategoryRules","list","ledger_rules"),
    ("bills","analysis-settings","manualBills","list","ledger_bills"))
NEEDED = dict(ledger_transactions=("accountId","date","amount"))
PLAIN = re.compile(r"(-?)([0-9]{1,13})(?:\.([0-9]+))?")
DEEPEST = 40
# What a bank connection said about itself. It is no record and can carry a sign-in, so it stays behind.
LEFT = (("providerErrors","message","messages from the bank connection"),("institutions","organizationUrl","web addresses of banks"))
# Sections without a table that hold records too. A replacement that empties one says so.
LISTS = ((RECORDS,"institutions"),(RECORDS,"balanceSnapshots"),(RECORDS,"expectedReimbursements"),(RECORDS,"manualLoans"),(RECORDS,"historyImports"),
    ("analysis-settings","settledWorkCharges"),("analysis-settings","transferPairs"),("analysis-settings","dismissedBills"),("analysis-settings","runway","items"),("analysis-settings","runway","checks"),
    ("budget-settings","categoryBudgets"),("card-payment-decisions",))
# Listed by an ID or by a category the owner named, so there "secret-santa" or an ID with "Key" in it is no field name.
BY_ID = {*((file,section) if section else (file,) for _,file,section,form,_ in SECTIONS if form!="list"),(RECORDS,"institutions"),(RECORDS,"unsupportedAccounts"),
    (RECORDS,"expectedReimbursements"),(RECORDS,"manualLoans"),(RECORDS,"delayedCardReconciliations"),("card-payment-decisions",)}
WORDS = set("key keys pwd pass auth session sessions jwt signature sig pin pins otp totp".split())
WITHIN = ("password","passwd","passphrase","passcode","secret","token","credential","authorization","cookie","bearer","encrypted","accessurl","sessionid","apikey","connectionstring","privatekey","accesskey")
SIGNED_IN = re.compile(r"://[^\s/?#]*@")
# A name and its value count in an address or in JSON only. Bank text such as "B&KEY=1" cannot be edited, so it must pass.
ADDRESS = re.compile(r"(?:\w://|(?<![\w.-])(?:localhost|[\w-]+(?:\.[\w-]+)+)(?::[0-9]+)?[/?#])\S*")
GIVEN = re.compile(r"[?&;#]([^\s=?&;#/]{1,80})=[^\s&]")
JSON = re.compile(r"[\"']([^\"'\n]{1,80})[\"']\s{0,9}:\s{0,9}[\"']?[^\s\"',}]")
# screen.py's shape for these also fits ASIAEXPRESSRESTAURANT. A real one has 20 characters, with digits among the letters.
CLOUD = ("AKIA","ASIA")
CLOUD_KEY = re.compile(r"(?<![0-9A-Za-z])A[KS]IA(?=[0-9A-Z]*[0-9][0-9A-Z]*[A-Z])[0-9A-Z]{16}(?![0-9A-Za-z])")

def write(value):
    """As JSON in plain ASCII, so that half a character cut off by the older app survives too."""
    return json.dumps(value,separators=(",",":"))
def same(a,b): return a==b if type(a) is type(b) in (str,int) else json.dumps(a,sort_keys=True)==json.dumps(b,sort_keys=True)      # 1, 1.0 and true differ here
def load(text):
    def once(pairs):
        if len(dict(pairs))!=len(pairs): raise Problem("holds the same name twice")
        return dict(pairs)
    def finite(word):
        if not math.isfinite(n := float(word)): raise Problem("holds a number that is too large or not a number")
        return n
    try: value = json.loads(text,object_pairs_hook=once,parse_constant=finite,parse_float=finite)
    except RecursionError: raise Problem("is nested too deeply") from None
    except ValueError: raise Problem("cannot be read") from None
    level = [value]
    for _ in range(DEEPEST):
        level = [v for x in level if isinstance(x,(dict,list)) for v in (x.values() if isinstance(x,dict) else x)]
        if not level: return value
    raise Problem("is nested too deeply")

SHORT,MANY = 200,1<<18      # letters of a text whose answer is remembered, and how many answers
def remembered(judge):
    """Every save looks at all texts and names again, and nearly all are as before (SPEED-02). This is in memory only."""
    kept = lru_cache(MANY)(judge)
    def asked(text): return (kept if len(text)<=SHORT else judge)(text)
    asked.judge,asked.kept,asked.__doc__ = judge,kept,judge.__doc__; return asked
@remembered
def named(name):
    """Whether a field with this name would hold a secret, however the name is written."""
    name = unicodedata.normalize("NFKC",name)
    whole = re.sub(r"[\W_]","",name).lower()
    return whole in WORDS or any(w in whole for w in WITHIN) or any(w.lower() in WORDS for w in re.findall("[A-Z]+(?![a-z])|[A-Z]?[a-z]+",name))
@remembered
def shaped(text):
    """Whether a text carries a secret. Free text may talk about keys and tokens, so words alone do not count."""
    forms = [text]
    while len(forms)<6 and (plain := unquote(forms[-1]))!=forms[-1]: forms.append(plain)
    return any(CLOUD_KEY.search(t) or any(not m[0].startswith(CLOUD) for shape in (*SHAPES,SIGNED_IN) for m in shape.finditer(t))
        or any(named(k) for address in ADDRESS.findall(t) for k in GIVEN.findall(address)) or any(named(k) for k in JSON.findall(t.replace("\\",""))) for t in forms)
def secret(value,path):
    """The place of the first secret as entry numbers, or None. The names on the way could be the secret, so they are not given."""
    if isinstance(value,str): return () if shaped(value) else None
    if not isinstance(value,(dict,list)): return None
    for n,(key,inner) in enumerate(value.items() if isinstance(value,dict) else ((None,v) for v in value),1):
        # An ID has a digit in it, and only a category has a plain amount beside it.
        an_id = path in BY_ID and re.search("[0-9]",key or "") or path==("budget-settings","categoryBudgets") and type(inner) in (int,float)
        if key is not None and (shaped(key) or not an_id and named(key)): return (n,)
        if (found := secret(inner,(*path,key))) is not None: return (n,*found)
    return None
def leave_out(files):
    """The files without LEFT, and how many of each there were."""
    files,left = dict(files),{}
    if not isinstance(files.get(RECORDS),dict): return files,left
    data = files[RECORDS] = dict(files[RECORDS])
    for section,field,name in LEFT:
        given = data.get(section)
        if not isinstance(given,(dict,list)): continue
        rest = lambda r:{k:v for k,v in r.items() if k!=field} if isinstance(r,dict) else r
        if n := sum(isinstance(r,dict) and field in r for r in (given.values() if isinstance(given,dict) else given)):
            left[name] = n; data[section] = {k:rest(r) for k,r in given.items()} if isinstance(given,dict) else [rest(r) for r in given]
    return files,left

def cents(value):
    """Exact, or refused. None when nothing was given."""
    if value is None or value=="": return None
    if isinstance(value,bool) or not isinstance(value,(int,float,str)): raise Problem("is not an amount")
    found = PLAIN.fullmatch(value if isinstance(value,str) else repr(value))
    if not found: raise Problem("is not a plain amount")
    part = (found[3] or "").rstrip("0")
    if len(part)>2: raise Problem("is not a whole number of cents")
    n = int(found[2]+part.ljust(2,"0"))
    return -n if found[1] else n
def number(n): return n//100 if n%100==0 else n/100
def take(kind,value):
    """The value for a column, or None where the column cannot hold it."""
    if kind in ("money","text money"): return cents(value)
    if kind=="out": n = cents(value); return n if n is None else -n
    if kind=="whole": return value if type(value) is int and abs(value)<2**53 else None
    if kind=="day":
        try: real = date.fromisoformat(value).isoformat()==value
        except (TypeError,ValueError): real = False
        if not real: raise Problem("is not a day")
    try: return value if isinstance(value,str) and value.encode() is not None else None
    except UnicodeEncodeError: return None
def give(kind,value):
    if kind=="money": return number(value)
    if kind=="text money": return str(number(value))
    return str(number(-value)) if kind=="out" else value

def split(table,record):
    row,extra = {},dict(record)
    for field in NEEDED.get(table,()):
        if record.get(field) in (None,""): raise Problem(f"{field} is missing")
    for column,field,kind in TABLES[table]:
        try: row[column] = value = take(kind,record[field]) if field in record else None
        except Problem as why: raise Problem(f"{field} {why}") from None
        if value is None and field in NEEDED.get(table,()): raise Problem(f"{field} cannot be kept")
        if value is not None and same(give(kind,value),record[field]): del extra[field]
    return row,extra
def join(table,row,extra):
    return {**{field:give(kind,row[column]) for column,field,kind in TABLES[table] if row[column] is not None},**extra}

def lay(files):
    """The files as rows for each kind of record, and what is left of each file, kept as it was written."""
    if not isinstance(files,dict) or not {RECORDS}<=set(files)<=set(FILES): raise Problem("These are not the six record files")
    for file,doc in files.items():
        if not isinstance(doc,dict): raise Problem(f"{file} does not have the expected form")
        if (place := secret(doc,(file,))) is not None: raise Problem(f"{file} holds what looks like a password, token or key, which is never carried over. Its place is entry {', then '.join(map(str,place))}")
    if left := leave_out(files)[1]: raise Problem(f"{RECORDS} still holds {' and '.join(left)}, which are not records")
    if RECORDS not in files or not {"accounts","transactions"}<=set(files[RECORDS]): raise Problem(f"{RECORDS} has no accounts or no transactions")
    rows,kept = {},{file:dict(held=[],data=dict(doc)) for file,doc in files.items()}
    for name,file,section,form,table in SECTIONS:
        if file not in files or section and section not in files[file]: continue
        given = files[file][section] if section else files[file]
        if not isinstance(given,list if form=="list" else dict): raise Problem(f"The {name} do not have the expected form")
        rows[name] = []
        for n,(key,record) in enumerate(enumerate(given) if form=="list" else given.items(),1):
            try:
                if form=="word":
                    if not isinstance(record,str): raise Problem("is not a word")
                    record = dict(value=record)
                if not isinstance(record,dict): raise Problem("does not have the expected form")
                id = record.get("id") if form=="list" else key
                if form=="own" and record.get("id")!=id: raise Problem("is stored under another ID")
                if form!="list" and not id: raise Problem("has no ID")
                row,extra = split(table,record)
                if form!="list" and take("text",id) is None: raise Problem("has an ID that cannot be kept")
                id = take("text",id)
                if form in ("own","list") and id is not None: del extra["id"]
            except Problem as why: raise Problem(f"Number {n} of the {name}: {why}") from None
            rows[name].append(dict(id=id,**row,extra=extra))
        kept[file]["held"].append(name)
        if section: del kept[file]["data"][section]
        else: kept[file]["data"] = {}
    return rows,kept
def build(rows,kept):
    """The files again, from what lay() made of them."""
    files = {file:dict(k["data"]) for file,k in kept.items()}
    for name,file,section,form,table in SECTIONS:
        if name not in kept.get(file,{}).get("held",()): continue
        out = [] if form=="list" else {}
        for row in rows[name]:
            record = join(table,row,row["extra"])
            if form in ("own","list") and row["id"] is not None: record = dict(id=row["id"],**record)
            if form=="list": out.append(record)
            else: out[row["id"]] = record["value"] if form=="word" else record
        if section: files[file][section] = out
        else: files[file] = out
    return files

def emptied(held,new):
    """What a replacement would empty: first what is refused, whole files, accounts and transactions, then the rest."""
    def count(files,path):
        for step in path: files = files.get(step) if isinstance(files,dict) else None
        return len(files) if isinstance(files,(dict,list)) else 0
    places = [(name,(file,section) if section else (file,)) for name,file,section,*_ in SECTIONS]+[(" ".join(path),path) for path in LISTS]
    gone = {name:f"{name}: {n} before, 0 after" for name,path in places if (n := count(held,path)) and not count(new,path)}
    return [f"the file {file}" for file in held if file not in new]+[gone.pop(k) for k in ("accounts","transactions") if k in gone],list(gone.values())
def differences(given,here):
    """How the files differ, in counts and section names only."""
    out = []
    for name,file,section,form,_ in SECTIONS:
        a,b = ((doc.get(section,{}) if section else doc) for doc in (given.get(file,{}),here.get(file,{})))
        if form=="list": a,b = dict(enumerate(a)),dict(enumerate(b))
        for n,word in ((len(a.keys()-b.keys()),"not in Atlas"),(len(b.keys()-a.keys()),"only in Atlas"),(sum(not same(a[k],b[k]) for k in a.keys()&b.keys()),"different")):
            if n: out.append(f"{name}: {n} {word}")
        if a.keys()==b.keys() and list(a)!=list(b): out.append(f"{name}: in another order")
    typed = {(file,section) for _,file,section,*_ in SECTIONS}
    for file in FILES:
        if (file in given)!=(file in here): out.append(f"{file}: {'not' if file in given else 'only'} in Atlas")
        if (file,None) in typed: continue
        a,b = given.get(file,{}),here.get(file,{})
        # What has no table is kept as text, so its order counts too.
        if n := sum((k in a)!=(k in b) or (file,k) not in typed and write(a.get(k))!=write(b.get(k)) for k in a.keys()|b.keys()): out.append(f"{file}: {n} other sections differ")
        elif (file,) in BY_ID and list(a)!=list(b): out.append(f"{file}: in another order")
    return out
