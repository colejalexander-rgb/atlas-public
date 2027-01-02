"""The older finance app's records, kept in Atlas. ledger_shape.py says what each column holds and which way the sign goes.

These are the owner's own records, not sample data, so only the owner's sign-in reads or writes them. An import, bank.py
and ledger_edit.py write here. Once the bank has added records or the owner has changed one, an import of another copy is
refused, so that it cannot undo them.
"""
import json, re
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import ClassVar
from fastapi import APIRouter, Header
from pydantic import Field
from core import Request, add_columns, authenticate, fail, mutate, stamp, store
import ledger_shape as shape

router = APIRouter(prefix="/v1/ledger")
MOST_SETTINGS = 400_000     # characters of the private settings

def tables(c):
    for table,columns in shape.TABLES.items():
        c.execute(f"CREATE TABLE IF NOT EXISTS {table}(part TEXT NOT NULL, seq INTEGER NOT NULL, id TEXT, "+
            "".join(f"{column} {'TEXT' if kind in ('text','day') else 'INTEGER'}{' NOT NULL' if field in shape.NEEDED.get(table,()) else ''}, " for column,field,kind in columns)+"extra TEXT NOT NULL, PRIMARY KEY(part,seq))")
    c.execute("CREATE UNIQUE INDEX IF NOT EXISTS ledger_transactions_once ON ledger_transactions(id)")
    c.execute("CREATE TABLE IF NOT EXISTS ledger_kept(file TEXT PRIMARY KEY, held TEXT NOT NULL, data TEXT NOT NULL)")
    # When the records came in, and the private words figures.js sorts them by. One row.
    c.execute("CREATE TABLE IF NOT EXISTS ledger_about(id INTEGER PRIMARY KEY CHECK(id=1), imported TEXT, settings TEXT, settings_at TEXT)")
    c.execute("INSERT OR IGNORE INTO ledger_about(id) VALUES(1)")
    # The last time the bank gave records, and until which day each account was read (bank_reads.py). In the database, so a
    # restored copy knows too.
    add_columns(c,"ledger_about",synced="TEXT",reads="TEXT")

class Import(Request):
    records:str=Field(max_length=64_000_000)   # the six files as one JSON object. The request log keeps its digest only
    replace:bool=False
    digested:ClassVar=("records",)

class Settings(Request):
    settings:str=Field(max_length=MOST_SETTINGS)   # one JSON object. The request log keeps its digest only
    digested:ClassVar=("settings",)
PARTS = {"profile","words","plan"}
def private(text):
    """The owner's settings, read but not judged: figures.js says on the page whether it can use them."""
    try: given = shape.load(text)
    except shape.Problem as why: fail(422,f"The settings file {why}. Nothing was changed")
    if not isinstance(given,dict) or not given or set(given)-PARTS or not all(isinstance(v,dict) for v in given.values()): fail(422,"The settings file has to hold profile, words and plan, as in apps/finance/owner.sample.json. Nothing was changed")
    if shape.secret(given,()) is not None: fail(422,"The settings file holds something that looks like a password, token or key. Nothing was changed")
    return given
def number(value): return sum(map(number,value.values())) if isinstance(value,dict) else 1

def columns(table): return ("id",*(column for column,_,_ in shape.TABLES[table]),"extra")
def held(c):
    """The older app's files, rebuilt. Empty when nothing was imported."""
    kept = {file:dict(held=json.loads(names),data=json.loads(data)) for file,names,data in c.execute("SELECT file,held,data FROM ledger_kept ORDER BY rowid")}
    rows = {}
    for name,_,_,_,table in shape.SECTIONS:
        rows[name] = [dict(zip(columns(table),row)) for row in c.execute(f"SELECT {','.join(columns(table))} FROM {table} WHERE part=? ORDER BY seq",(name,))]
        for row in rows[name]: row["extra"] = json.loads(row["extra"])
    return shape.build(rows,kept)
def keep(c,rows,kept):
    """Store these in place of what is here. Only what differs is written: what has to go first, as an ID stands once in all of them."""
    for table in shape.TABLES:
        parts = [name for name,*_,home in shape.SECTIONS if home==table]; c.execute(f"DELETE FROM {table} WHERE part NOT IN ({','.join('?'*len(parts))})",parts)      # of a section that is no more
    for name,_,_,_,table in shape.SECTIONS:
        names = columns(table)
        new = [(n,*(shape.write(row[k]) if k=="extra" else row[k] for k in names)) for n,row in enumerate(rows.get(name,()),1)]
        here = c.execute(f"SELECT seq,{','.join(names)} FROM {table} WHERE part=? ORDER BY seq",(name,)).fetchall()
        same = set(new)&set(here)
        c.executemany(f"DELETE FROM {table} WHERE part=? AND seq=?",[(name,row[0]) for row in here if row not in same])
        c.executemany(f"INSERT INTO {table}(part,seq,{','.join(names)}) VALUES(?,?{',?'*len(names)})",[(name,*row) for row in new if row not in same])
    new = [(file,shape.write(k["held"]),shape.write(k["data"])) for file,k in kept.items()]
    if new!=c.execute("SELECT file,held,data FROM ledger_kept ORDER BY rowid").fetchall():      # in the order of their files
        c.execute("DELETE FROM ledger_kept"); c.executemany("INSERT INTO ledger_kept VALUES(?,?,?)",new)
def counts(c):
    n = {name:c.execute(f"SELECT count(*) FROM {table} WHERE part=?",(name,)).fetchone()[0] for name,_,_,_,table in shape.SECTIONS}
    return dict(files=c.execute("SELECT count(*) FROM ledger_kept").fetchone()[0],records={k:v for k,v in n.items() if v})

@router.get("")
def view(authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner")
        return dict(simulated=False,positive="money in",**counts(c))
@router.get("/records")
def every(authorization:str|None=Header(None)):
    """The files in the older app's own form and sign, for its calculations, a copy or a comparison. As text, so that every
    character survives the way."""
    with store(False) as c:
        authenticate(c,authorization,"owner")
        return dict(records=shape.write(held(c)))
# Kept for later calculations. The screen has no use for them, and a phone should not have to load them.
UNSEEN = ("balanceSnapshots","cardBalanceSnapshots","historyImports","institutions")
KEPT_DAYS = 120      # the page shows 90 at most, counted from its own today
DATE = re.compile(r"\d{4}-\d\d-\d\d")
def balances(records):
    """The cash less cards kept for a day, as [day, cents], in the order of the days. A day that cannot be read is left out, so it shows as a gap."""
    found = {}
    kept = records.get("balanceSnapshots")
    for s in kept if isinstance(kept,list) else []:
        if not isinstance(s,dict) or not isinstance(s.get("date"),str) or not DATE.fullmatch(s["date"]): continue
        try: date.fromisoformat(s["date"]); cents = Decimal(str(s.get("netLiquidPosition")))*100
        except (ValueError,ArithmeticError): continue
        if cents.is_finite() and abs(cents)<Decimal(10)**15: found[s["date"]] = int(cents.to_integral_value(ROUND_HALF_UP))
    return [[d,found[d]] for d in sorted(found)][-KEPT_DAYS:]
@router.get("/screen")
def screen(authorization:str|None=Header(None)):
    """What the Finance page needs: the records and the settings as text, and when they came in."""
    with store(False) as c:
        authenticate(c,authorization,"owner")
        import ledger_edit      # it imports this module
        files = held(c)
        edit = ledger_edit.state(c,files) if files else None
        imported,settings,at = c.execute("SELECT imported,settings,settings_at FROM ledger_about").fetchone()
        kept = balances(files[shape.RECORDS]) if files else []
        if files: files[shape.RECORDS] = {k:v for k,v in files[shape.RECORDS].items() if k not in UNSEEN}
        return dict(records=shape.write(files) if files else None,imported=imported,settings=settings,settings_at=at,edit=edit,balances=kept)
@router.get("/settings")
def settings(authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner")
        return dict(zip(("settings","at"),c.execute("SELECT settings,settings_at FROM ledger_about").fetchone()))
# What a change returns is written to the audit list, so it never holds more than counts.
@router.post("/import")
def bring(req:Import,authorization:str|None=Header(None)):
    """A whole copy of the older app's records, all of it or nothing. The same copy again adds nothing."""
    def op(c,actor):
        try: files = shape.load(req.records); rows,kept = shape.lay(files)
        except shape.Problem as why: fail(422,f"{why}. Nothing was imported")
        now = held(c)
        changes = shape.differences(files,now) if now else []
        if now and not changes: return dict(result="same",changes=[],emptied=[],**counts(c))
        if c.execute("SELECT synced FROM ledger_about").fetchone()[0]: fail(409,"Atlas holds records from the bank now, and another copy would undo them. Nothing was imported")
        if now and c.execute("SELECT 1 FROM ledger_changes WHERE undone IS NULL AND what<>'answer'").fetchone(): fail(409,"Atlas holds changes you made here, and another copy would undo them. Nothing was imported")
        if now and not req.replace: fail(409,f"Atlas already holds another copy of these records ({', '.join(changes)}). Nothing was imported")
        lost,empty = shape.emptied(now,files)
        if lost: fail(409,f"This copy would empty what Atlas holds: {', '.join(lost)}. Nothing was imported")
        keep(c,rows,kept)
        c.execute("UPDATE ledger_about SET imported=?",(stamp(),))
        if shape.differences(files,held(c)): fail(422,"Atlas cannot give these records back unchanged. Nothing was imported")
        return dict(result="replaced" if now else "imported",changes=changes,emptied=empty,**counts(c))
    return mutate(authorization,"owner","ledger:import",req,op)
@router.post("/settings")
def set_settings(req:Settings,authorization:str|None=Header(None)):
    """The whole file, in place of the one before."""
    def op(c,actor):
        given = private(req.settings)
        c.execute("UPDATE ledger_about SET settings=?,settings_at=?",(shape.write(given),stamp()))
        # The new file replaces what the page answered, so an undo must not bring an old answer back over it.
        c.execute("UPDATE ledger_changes SET undone=? WHERE undone IS NULL AND what='answer'",(stamp(),))
        return dict(settings=number(given))
    return mutate(authorization,"owner","ledger:settings",req,op)
