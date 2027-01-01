"""The strategy lab: tests many rules for buying weather event contracts, on paper only (INCOME-07).

Off until the owner switches it on. It then reads the exchange's two public daily files, each day once, one request
at a time, into strategy-lab.db beside the database, which no backup carries: it can all be read again. Every rule
ever scored, and every live result, is kept in the database itself. Nothing here signs in, orders, pays or sends
anything. The switch is a file beside the database, as the auction key is, and in no backup: a copy restored elsewhere is
off, and one restored over the same folder leaves the switch as it was.
"""
import asyncio, csv, json, re, sqlite3, sys, threading
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import httpx
from fastapi import APIRouter, Header
from pydantic import Field
import core, outside, lab_engine as engine
from core import Request, authenticate, mutate, store
from settings import database

router = APIRouter(prefix="/v1/lab")
ADDRESS = "https://forecastex-public-data.s3.amazonaws.com/"
FILES = dict(pairs="pairs/pairs_{}.csv",prices="prices/daily_prices_{}.csv")
COLUMNS = dict(pairs={"event_contract","expiration_date","yes_price","pair_time"},prices={"event_contract","subtype","expiration_date","settlement_price"})
PREFIXES = ("UH","UL")          # daily highs and lows of US cities
BACK,ENOUGH = 150,90            # days read at first, and days with results needed before rules are scored
EVERY,LOOK,LATE = 6*3600,60,4   # seconds between reads, between looks at the clock, and days a file may be late
MOST = 40<<20
LINE = 1000                     # characters in a row
NAME = re.compile(r"[A-Za-z0-9_.-]{1,64}")      # of a contract. A rule is written with | between its parts
LIVE_DAYS,LIVE_N,REPEAT_N = 28,300,600
DEADLINE,LEAST = "2027-02-28",2      # the plan's date, and the cents a live rule must make by then
TRANSPORT = None                # tests put a pretend service here
_lock,_running,_thread = threading.Lock(),False,None

class Trouble(Exception): pass

def tables(c):
    c.execute("CREATE TABLE IF NOT EXISTS income_lab_state(one INTEGER PRIMARY KEY CHECK(one=1), data TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS income_lab_rules(rule TEXT PRIMARY KEY, stage TEXT NOT NULL, why TEXT NOT NULL, older TEXT, locked TEXT, whole TEXT, since REAL, again REAL)")
    c.execute("CREATE TABLE IF NOT EXISTS income_lab_predictions(rule TEXT NOT NULL, contract TEXT NOT NULL, day TEXT NOT NULL, at REAL NOT NULL, price INTEGER NOT NULL, gain INTEGER NOT NULL, PRIMARY KEY(rule,contract))")

def switch(): return Path(database()).with_name("strategy-lab.on")
def state(c):
    row = c.execute("SELECT data FROM income_lab_state").fetchone()
    return json.loads(row[0]) if row else {}
def keep(**part):
    with store() as c: c.execute("INSERT OR REPLACE INTO income_lab_state VALUES(1,?)",(json.dumps({**state(c),**part}),))

# ─── The prices, in a file of their own ──────────────────────────────────────
def prices():
    db = sqlite3.connect(Path(database()).with_name("strategy-lab.db"),timeout=30)
    # main. marks these as the tables of this file: none of them is in Atlas's database.
    db.executescript("""CREATE TABLE IF NOT EXISTS main.trades(contract TEXT, city TEXT, day TEXT, ends REAL, at REAL, yes INTEGER);
        CREATE TABLE IF NOT EXISTS main.outcomes(contract TEXT PRIMARY KEY, won INTEGER); CREATE TABLE IF NOT EXISTS main.files(day TEXT PRIMARY KEY, found INTEGER);
        CREATE INDEX IF NOT EXISTS main.trades_at ON trades(at); CREATE TABLE IF NOT EXISTS main.scored(at REAL)""")
    return db
async def ask(url):
    async with httpx.AsyncClient(trust_env=False,follow_redirects=False,timeout=httpx.Timeout(60,connect=10),transport=TRANSPORT) as http:
        async with http.stream("GET",url,headers={"User-Agent":"price-reader/1.0","Accept-Encoding":"identity"}) as r:
            got = bytearray()
            if r.status_code==200:
                async for part in r.aiter_raw():
                    got += part
                    if len(got)>MOST: raise Trouble("A file is too large")
            return r.status_code,bytes(got)
def fetch(kind,day):
    """The rows of one day's file, or None when there is none."""
    try: code,body = outside.wait(ask(ADDRESS+FILES[kind].format(day.strftime("%Y%m%d"))),90)
    except TimeoutError: raise Trouble("The exchange took too long to answer") from None
    except (httpx.HTTPError,OSError,ValueError): raise Trouble("The exchange could not be reached") from None
    if code==404: return None
    if code!=200: raise Trouble(f"The exchange did not give a file ({code})")
    # One line is one row, and a very long one is left out, so that no row can stop the reading of a file.
    lines = (line for line in body.decode("utf-8","replace").splitlines() if len(line)<=LINE)
    rows = csv.DictReader(lines,quoting=csv.QUOTE_NONE)
    # A page or a changed file must not pass for a day without trades.
    if not COLUMNS[kind]<=set(rows.fieldnames or ()): raise Trouble("The exchange sent a file of another shape")
    return rows
def moment(text): return datetime.fromisoformat(text).timestamp()
def parse(pairs,daily,day):
    """(trades, results) of the weather contracts in one day's two files. A row of another shape is left out."""
    trades,results = [],[]
    for r in pairs:
        try:
            contract = r["event_contract"]; city,when,_ = contract.split("_",2)
            if not city.startswith(PREFIXES) or not NAME.fullmatch(contract): continue
            yes = round(float(r["yes_price"])*100)
            if 0<yes<100: trades.append((contract,city,datetime.strptime(when,"%m%d%y").date().isoformat(),moment(r["expiration_date"]),moment(r["pair_time"]),yes))
        except (KeyError,ValueError,TypeError,AttributeError,OverflowError): continue
    for r in daily:
        try:
            if r["event_contract"].startswith(PREFIXES) and r["subtype"]=="YES" and r["expiration_date"][:10]==day.isoformat() and float(r["settlement_price"]) in (0,1):
                results.append((r["event_contract"],int(float(r["settlement_price"]))))
        except (KeyError,ValueError,TypeError,AttributeError,OverflowError): continue
    return trades,results
def read(today):
    """Every day not read yet, oldest first. Stops when switched off or at a file that is not there yet."""
    with closing(prices()) as db:
        done = {d for d, in db.execute("SELECT day FROM files")}
        gone = []      # days without files. Kept as read only once a later day is there
        # Up to yesterday: a day's file is written until about 22:20 UTC of that day.
        for back in range(BACK,0,-1):
            day = today-timedelta(back)
            if day.isoformat() in done: continue
            if not switch().exists(): return
            pairs = fetch("pairs",day); daily = pairs is not None and fetch("prices",day)
            if pairs is None or daily is None:
                if back<=LATE: return      # it may come yet, and the days after it wait for it
                gone.append(day.isoformat()); continue
            trades,results = parse(pairs,daily,day)
            with db:
                db.executemany("INSERT INTO trades VALUES(?,?,?,?,?,?)",trades)
                db.executemany("INSERT OR REPLACE INTO outcomes VALUES(?,?)",results)
                db.execute("INSERT INTO files VALUES(?,1)",(day.isoformat(),))
                db.executemany("INSERT INTO files VALUES(?,0)",[(d,) for d in gone]); gone = []
def held():
    with closing(prices()) as db: return dict(db.execute("SELECT contract,won FROM outcomes"))
def filled(results,since=0):
    """The fills of every contract that has its result, one by one: months of trades are millions of rows."""
    with closing(prices()) as db:
        rows = db.execute("SELECT contract,city,day,ends,at,yes FROM trades WHERE at>? ORDER BY at",(since,))
        yield from engine.fills((t for t in rows if t[0] in results),since)
def marked():
    with closing(prices()) as db: return bool(db.execute("SELECT 1 FROM scored").fetchone())

# ─── Scoring ─────────────────────────────────────────────────────────────────
def score(results):
    """The one scoring of every rule, beside the same on made-up markets with no edge."""
    with closing(prices()) as db: days = sorted({day for contract,day in db.execute("SELECT DISTINCT contract,day FROM trades") if contract in results})
    if len(days)<ENOUGH: return
    cut,end = days[len(days)*2//3],days[-1]
    out = engine.batch(engine.tally(filled(results),lambda c,_:bool(results[c])),cut,end)
    control = engine.batch(engine.tally(filled(results),engine.made_up),cut,end)
    false = sum(x["stage"]=="live" for x in control.values())
    now = core.now(); dumps = lambda f:f and json.dumps(f)
    with store() as c:
        if c.execute("SELECT 1 FROM income_lab_rules LIMIT 1").fetchone(): return
        for rule,x in out.items():
            # Winners in a market without an edge mean the lab itself is at fault, so nothing goes on.
            if false and x["stage"]=="live": x.update(stage="locked",why="Void: the made-up markets had winners too")
            c.execute("INSERT INTO income_lab_rules VALUES(?,?,?,?,?,?,?,NULL)",(rule,x["stage"],x["why"],dumps(x["older"]),dumps(x["locked"]),dumps(x["whole"]),now if x["stage"]=="live" else None))
        c.execute("INSERT OR REPLACE INTO income_lab_state VALUES(1,?)",(json.dumps({**state(c),"batch":dict(at=now,cut=cut,end=end,days=len(days),control=false)}),))
    if out:
        with closing(prices()) as db, db: db.execute("INSERT INTO scored VALUES(?)",(now,))
def follow(results,today):
    """Add what each live rule would have bought since it was frozen, then judge it. A result once written stays."""
    with store(False) as c: live = c.execute("SELECT rule,stage,since,again FROM income_lab_rules WHERE stage IN ('live','repeat')").fetchall()
    # The long read comes first, so that nothing else in Atlas waits for it.
    wanted = {}
    for rule,_,since,_ in live:
        w,side,band,city = rule.split("|"); wanted.setdefault(since,{}).setdefault(int(w),[]).append((rule,side,int(band),city))
    bought = []
    for since,windows in wanted.items():
        for contract,window,where,day,at,yes in filled(results,since):
            for rule,side,band,city in windows.get(window,()):
                if city not in ("ALL",where): continue
                t = engine.trade(yes,side,bool(results[contract]))
                if t and t[0]==band: bought.append((rule,contract,day,at,yes if side=="yes" else 100-yes,t[1]))
    with store() as c:
        c.executemany("INSERT OR IGNORE INTO income_lab_predictions VALUES(?,?,?,?,?,?)",bought)
        count = c.execute("SELECT count(*) FROM income_lab_rules").fetchone()[0]
        for rule,stage,since,again in live:
            # Compare exact cents over all paper trades before either promotion.
            if today.isoformat()>DEADLINE:
                gain,n = c.execute("SELECT sum(gain),count(*) FROM income_lab_predictions WHERE rule=? AND at>?",
                                   (rule,since)).fetchone()
                if n and gain < LEAST*n:
                    c.execute("UPDATE income_lab_rules SET stage='stopped',why=? WHERE rule=?",
                              (f"Under {LEAST} cents a contract after February 28",rule))
                    continue
            f = figures(c,rule,again or since)
            # The deadline looks at everything since the rule was frozen, and never at no trades. It comes first: a rule
            # that passes its check on the same day is stopped by it all the same.
            every,why = figures(c,rule,since),None
            if today.isoformat()>DEADLINE and every["n"] and every["mean"]<LEAST: why = f"Under {LEAST} cents a contract after February 28"
            elif stage=="live" and f["n"]>=LIVE_N and core.now()-since>=LIVE_DAYS*86400:
                if engine.good(f): c.execute("UPDATE income_lab_rules SET stage='repeat',again=? WHERE rule=?",(core.now(),rule)); continue
                why = "Did not make money live on paper"
            elif stage=="repeat" and f["n"]>=REPEAT_N:
                if engine.good(f,engine.bar(count)): c.execute("UPDATE income_lab_rules SET stage='yours',why='' WHERE rule=?",(rule,)); continue
                why = "Did not pass the fresh repeat"
            if why: c.execute("UPDATE income_lab_rules SET stage='stopped',why=? WHERE rule=?",(why,rule))
def figures(c,rule,since):
    days = c.execute("SELECT sum(gain),count(*) FROM income_lab_predictions WHERE rule=? AND at>? GROUP BY day",(rule,since)).fetchall()
    return engine.figures(days,int(rule.split("|")[2]))

def run():
    today = datetime.fromtimestamp(core.now(),timezone.utc).date()
    try:
        read(today)
        if not switch().exists(): return
        results = held()
        with store(False) as c: scored = c.execute("SELECT 1 FROM income_lab_rules LIMIT 1").fetchone()
        if scored: follow(results,today)
        elif marked(): raise Trouble("These records are older than the first scoring, so rules are not scored a second time")
        # Only with the history complete, so that the locked days are the newest.
        else: score(results)
        keep(last=dict(at=core.now(),ok=True,why=""))
    except Trouble as error: keep(last=dict(at=core.now(),ok=False,why=str(error)))
def work():
    global _running
    try: run()
    except Exception as error:
        print("Strategy lab failed:",type(error).__name__,file=sys.stderr); keep(tried=core.now(),last=dict(at=core.now(),ok=False,why="The lab could not finish"))
    finally: _running = False
def start():
    global _running,_thread
    with _lock:
        if _running or not switch().exists(): return
        _running = True
        try:
            keep(tried=core.now()); _thread = threading.Thread(target=work,daemon=True); _thread.start()
        except BaseException: _running = False; raise
def tick():
    if _running or not switch().exists(): return
    with store(False) as c: tried = state(c).get("tried",0)
    if not 0<=core.now()-tried<EVERY: start()
async def forever():
    while True:
        await asyncio.sleep(LOOK)
        try: await asyncio.to_thread(tick)
        except Exception as error: print("Strategy lab timer failed:",type(error).__name__,file=sys.stderr)

# ─── Routes, for the owner only ──────────────────────────────────────────────
def view(c):
    held = state(c)
    rules = c.execute("SELECT rule,stage,why,older,locked,whole,since,again FROM income_lab_rules").fetchall()
    stages,reasons,best = {},{},[]
    for rule,stage,why,older,locked,whole,since,again in rules:
        stages[stage] = stages.get(stage,0)+1
        if why: reasons[why] = reasons.get(why,0)+1
        if stage!="screen": best.append(dict(rule=engine.describe(rule),stage=stage,why=why,older=json.loads(older or "null"),locked=json.loads(locked or "null"),
            live=figures(c,rule,again or since) if since else None))
    order = ("yours","repeat","live","stopped","locked")
    best.sort(key=lambda x:(order.index(x["stage"]),-(x["locked"] or {}).get("mean",0),x["rule"]))
    last = held.get("last")
    return dict(on=switch().exists(),running=_running,last=last and dict(last,at=datetime.fromtimestamp(last["at"],timezone.utc).isoformat(timespec="seconds")),
        batch=held.get("batch"),tried=len(rules),bar=round(engine.bar(len(rules)),2) if rules else None,stages=stages,reasons=reasons,best=best[:30],needed=ENOUGH)

@router.get("")
def show(authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner")
        return view(c)
class Switch(Request): on:bool=Field(strict=True)
@router.post("")
def flip(req:Switch,authorization:str|None=Header(None)):
    def op(c,actor):
        if req.on: switch().touch()
        else: switch().unlink(missing_ok=True)
        return dict(on=req.on)
    said = mutate(authorization,"owner","lab:switch",req,op)
    if req.on: tick()
    return said
