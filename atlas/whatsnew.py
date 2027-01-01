"""What is new since the owner last looked. NEWS-01.

Each change the owner can see brings a file in whats-new/, so an installed Atlas shows what it holds, with no network and no AI.
The files the owner has not been shown become one entry, made when they look and never at a start: a write at every start would
make each update look like one that changes stored data (trial.py).
"""
import json, re
from datetime import date
from pathlib import Path
from fastapi import APIRouter, Header
from pydantic import Field
import core
from core import Request, authenticate, mutate, store

router = APIRouter(prefix="/v1/whats-new")
FOLDER = Path(__file__).parent/"whats-new"
NAME = re.compile(r"(\d{4}-\d\d-\d\d)-[a-z0-9]+(?:-[a-z0-9]+)*\.json")
MOST = dict(title=60,text=300)

def read(path):
    """One note, or ValueError that says what is wrong with its file."""
    found = NAME.fullmatch(path.name)
    if not found: raise ValueError(f"{path.name}: name it YYYY-MM-DD-short-name.json")
    date.fromisoformat(found[1])
    note = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(note,dict) or set(note)!=set(MOST): raise ValueError(f"{path.name}: it holds a title and a text, nothing else")
    for key,most in MOST.items():
        if not isinstance(note[key],str) or not 0<len(note[key].strip())<=most or not note[key].isprintable(): raise ValueError(f"{path.name}: {key} is one line of up to {most} characters")
    return note
def notes():
    """Every note of this version by its file name, newest first. A bad file is left out, and the checks name it."""
    out = {}
    for path in sorted(FOLDER.glob("*.json"),reverse=True):
        try: out[path.name] = read(path)
        except (ValueError,OSError): pass
    return out

def tables(c): c.execute("CREATE TABLE IF NOT EXISTS whats_new(id INTEGER PRIMARY KEY, at REAL NOT NULL, notes TEXT NOT NULL, closed REAL)")

def view(c,known):
    entries = []
    for id,at,names,closed in c.execute("SELECT id,at,notes,closed FROM whats_new ORDER BY id DESC").fetchall():
        # After going back to an older version its entries may name notes it does not have.
        here = [known[n] for n in json.loads(names) if n in known]
        if here: entries.append(dict(id=id,at_epoch=at,closed=closed is not None,notes=here))
    return dict(entries=entries)

@router.post("/look")
def look(req:Request,authorization:str|None=Header(None)):
    """The page asks once after signing in. Repeating it changes nothing, so it is no part of the request ledger."""
    with store() as c:
        authenticate(c,authorization,"owner"); known = notes()
        told = {n for row in c.execute("SELECT notes FROM whats_new").fetchall() for n in json.loads(row[0])}
        new = [n for n in known if n not in told]
        if new: c.execute("INSERT INTO whats_new(at,notes) VALUES(?,?)",(core.now(),json.dumps(new)))
        return view(c,known)

class Close(Request):
    upto:int=Field(ge=1,le=2**53)
@router.post("/close")
def close(req:Close,authorization:str|None=Header(None)):
    """Got it. It closes what the page showed, and nothing that came after."""
    def op(c,actor):
        c.execute("UPDATE whats_new SET closed=? WHERE closed IS NULL AND id<=?",(core.now(),req.upto)); return view(c,notes())
    return mutate(authorization,"owner","whats-new:close",req,op)
