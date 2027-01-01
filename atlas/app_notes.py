"""What a Product Owner knows about its app, one statement at a time, each with its source (NOTES-01).

A statement about a file keeps a mark of that file as it was when the statement was last checked. When the installed file
differs, the statement reads as unchecked until someone looks again. That needs no AI, no Git and no network.
Nothing here is private by rule: a text that matches the private words or looks like a secret is refused.
"""
import hashlib
from pathlib import Path, PurePosixPath
from typing import Annotated, ClassVar, Literal
from fastapi import APIRouter, Header
from pydantic import AfterValidator, Field
import advisors, core, screen
from first_notes import FIRST
from core import Request, Rev, authenticate, fail, mutate, store

router = APIRouter(prefix="/v1/app-notes")
ROOT = Path(__file__).resolve().parent.parent      # the repository, or /srv in Atlas's own image
APPS = {"job-search":"Job Search","finance":"Finance","food":"Food","income":"Income experiments","burble":"Burble","atlas":"Atlas itself"}
PARTS = {"purpose":"What it is for","map":"Which file does what","rules":"How it works, and what must stay true","said":"What you have said about it","open":"Open problems"}
ROOM = 8000       # characters of the statements that are in use, for one app

def tables(c):
    # by: who wrote the words that are there now. path and mark are empty for a statement that rests on no file.
    c.execute("""CREATE TABLE IF NOT EXISTS app_notes(id INTEGER PRIMARY KEY AUTOINCREMENT, app TEXT NOT NULL, revision INTEGER NOT NULL, part TEXT NOT NULL, text TEXT NOT NULL,
        path TEXT, mark TEXT, checked REAL, by TEXT NOT NULL, locked INTEGER NOT NULL, archived INTEGER NOT NULL, added REAL NOT NULL, changed REAL NOT NULL)""")
    c.execute("CREATE TABLE IF NOT EXISTS app_note_history(seq INTEGER PRIMARY KEY AUTOINCREMENT, note INTEGER NOT NULL, revision INTEGER NOT NULL, part TEXT NOT NULL, text TEXT NOT NULL, path TEXT, by TEXT NOT NULL, at REAL NOT NULL)")
    # Once, while no statement was ever written here. SQLite remembers that one was, also after it is deleted.
    if c.execute("SELECT 1 FROM sqlite_sequence WHERE name='app_notes'").fetchone(): return
    now = core.now()
    for app,rows in FIRST.items():
        for part,text,path in rows:
            m = mark(path) if path else None
            c.execute("INSERT INTO app_notes(app,revision,part,text,path,mark,checked,by,locked,archived,added,changed) VALUES(?,1,?,?,?,?,?,'atlas',0,0,?,?)",(app,part,text,path,m,now if m else None,now,now))

def line(text):
    if any(ord(x)<32 for x in text): raise ValueError("One statement is one line of plain text")
    if screen.secret(text): raise ValueError(screen.MESSAGE)
    return text
def place(path):
    p = PurePosixPath(path)
    if not path.isprintable() or p.is_absolute() or "\\" in path or ".." in p.parts or str(p)!=path: raise ValueError("Name a file of Atlas, such as atlas/job_list.py")
    return path
Text = Annotated[str,Field(min_length=1,max_length=600),AfterValidator(line)]
File = Annotated[str,Field(min_length=1,max_length=200),AfterValidator(place)]
Part = Literal["purpose","map","rules","said","open"]

class Note(Request):
    part:Part
    text:Text
    file:File|None=None
    digested:ClassVar=("text",)      # deleting is how the owner takes words out, so no log holds them
class Change(Rev):
    part:Part
    text:Text
    file:File|None=None
    locked:bool=False
    digested:ClassVar=("text",)

def mark(path):
    """A mark of the installed file, or None when there is no such file here."""
    at = ROOT/path
    try: return hashlib.sha256(at.read_bytes().replace(b"\r\n",b"\n")).hexdigest()[:16] if at.resolve().is_relative_to(ROOT.resolve()) else None
    except OSError: return None
def fit(path):
    if path is None: return None
    return mark(path) or fail(422,f"{path} is not a file of the installed Atlas")
def public(text):
    """Refuses what matches the private list. Without a list nothing is refused here, and nothing of the notes is handed on (see told)."""
    if advisors.words() is not None and advisors.private(text,None): fail(422,advisors.PRIVATE)
def state(n): return "plain" if n["path"] is None else "checked" if n["mark"] and mark(n["path"])==n["mark"] else "unchecked"
COLS = ("id","app","revision","part","text","path","mark","checked","by","locked","archived","added","changed")
def every(c,where,*args): return [dict(zip(COLS,r)) for r in c.execute(f"SELECT {','.join(COLS)} FROM app_notes WHERE {where} ORDER BY id",args).fetchall()]
def one(c,id): return next(iter(every(c,"id=?",id)),None) or fail(404,"No such statement")
def match(c,id,revision):
    n = one(c,id)
    if n["revision"]!=revision: fail(409,"Stale revision")
    return n
def shown(n): return {**{k:n[k] for k in ("id","revision","part","text","by","checked","changed")},"file":n["path"],"locked":bool(n["locked"]),"archived":bool(n["archived"]),"state":state(n)}
def done(n): return {k:v for k,v in shown(n).items() if k!="text"}      # what a write answers, as that is logged
def known(app): return app if app in APPS else fail(404,"No such app")
def used(c,app,but=0): return c.execute("SELECT COALESCE(SUM(LENGTH(text)),0) FROM app_notes WHERE app=? AND archived=0 AND id<>?",(app,but)).fetchone()[0]
def room(c,app,text,but=0):
    if used(c,app,but)+len(text)>ROOM: fail(409,f"The notes for {APPS[app]} are full ({ROOM} characters). Set an older statement aside first")
def kept(c,n): c.execute("INSERT INTO app_note_history(note,revision,part,text,path,by,at) VALUES(?,?,?,?,?,?,?)",(n["id"],n["revision"],n["part"],n["text"],n["path"],n["by"],n["changed"]))

def told(c,app):
    """What a builder of this app is given: every statement in use, by part, with its mark. None without a private list, or with nothing to say.
    A statement that a newer list matches is left out."""
    if advisors.words() is None: return None
    rows = [n for n in every(c,"app=? AND archived=0",app) if not advisors.private(n["text"],None) and not screen.secret(n["text"])]
    if not rows: return None
    out = []
    for part,title in PARTS.items():
        these = [n for n in rows if n["part"]==part]
        if these: out += [title]+[f"- {n['text']}"+(f" [{n['path']}]" if n["path"] else "")+(" (unchecked: the file changed since)" if state(n)=="unchecked" else "") for n in these]
    return "\n".join(out)

@router.get("")
def apps(authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"read")
        return dict(room=ROOM,parts=PARTS,apps=[dict(id=id,name=name,used=used(c,id),unchecked=sum(state(n)=="unchecked" for n in every(c,"app=? AND archived=0",id))) for id,name in APPS.items()])
@router.get("/for/{task}")
def for_job(task:str,authorization:str|None=Header(None)):
    """What the one who does a job is given: the notes of the app whose Product Owner proposed its ticket. A job added by hand is given none."""
    with store(False) as c:
        authenticate(c,authorization,"read")
        row = c.execute("SELECT o.area FROM tickets t JOIN owners o ON o.agent=t.agent WHERE t.task IN (?,?)",(task,task.removesuffix("-design").removesuffix("-tests"))).fetchone()
        return dict(text=told(c,row[0]) if row else None)
@router.get("/{app}")
def read(app:str,authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner")      # unfiltered, to be corrected. Anyone else is handed told() alone
        return dict(app=known(app),name=APPS[app],room=ROOM,used=used(c,app),notes=[shown(n) for n in every(c,"app=?",app)])
@router.get("/line/{id}/history")
def history(id:int,authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner"); one(c,id)
        return dict(earlier=[dict(zip(("revision","part","text","path","by","at"),r)) for r in c.execute("SELECT revision,part,text,path,by,at FROM app_note_history WHERE note=? ORDER BY seq DESC",(id,))])

@router.post("/{app}")
def add(app:str,req:Note,authorization:str|None=Header(None)):
    def fn(c,actor):
        known(app); public(req.text); room(c,app,req.text); m = fit(req.file); now = core.now()
        id = c.execute("INSERT INTO app_notes(app,revision,part,text,path,mark,checked,by,locked,archived,added,changed) VALUES(?,1,?,?,?,?,?,?,0,0,?,?)",
            (app,req.part,req.text,req.file,m,now if m else None,actor,now,now)).lastrowid
        return done(one(c,id))
    return mutate(authorization,"owner",f"app-note-add:{app}",req,fn)
@router.post("/line/{id}/change")
def change(id:int,req:Change,authorization:str|None=Header(None)):
    """The owner's own words count from now: the statement is theirs, and checked against its file as it is."""
    def fn(c,actor):
        n = match(c,id,req.revision); public(req.text)
        if not n["archived"]: room(c,n["app"],req.text,id)
        m = fit(req.file); now = core.now(); kept(c,n)
        c.execute("UPDATE app_notes SET revision=revision+1,part=?,text=?,path=?,mark=?,checked=?,by=?,locked=?,changed=? WHERE id=?",(req.part,req.text,req.file,m,now if m else None,actor,int(req.locked),now,id))
        return done(one(c,id))
    return mutate(authorization,"owner",f"app-note-change:{id}",req,fn)
@router.post("/line/{id}/check")
def check(id:int,req:Rev,authorization:str|None=Header(None)):
    """The owner looked again and the statement still holds."""
    def fn(c,actor):
        n = match(c,id,req.revision)
        if n["path"] is None: fail(409,"This statement rests on no file")
        now = core.now(); c.execute("UPDATE app_notes SET revision=revision+1,mark=?,checked=? WHERE id=?",(fit(n["path"]),now,id))
        return done(one(c,id))
    return mutate(authorization,"owner",f"app-note-check:{id}",req,fn)
def aside(id,req,authorization,yes):
    def fn(c,actor):
        n = match(c,id,req.revision)
        if bool(n["archived"])==yes: fail(409,"It is set aside already" if yes else "It is in use already")
        if not yes: room(c,n["app"],n["text"])
        c.execute("UPDATE app_notes SET revision=revision+1,archived=? WHERE id=?",(int(yes),id))
        return done(one(c,id))
    return mutate(authorization,"owner",f"app-note-{'aside' if yes else 'back'}:{id}",req,fn)
@router.post("/line/{id}/aside")
def set_aside(id:int,req:Rev,authorization:str|None=Header(None)): return aside(id,req,authorization,True)
@router.post("/line/{id}/back")
def bring_back(id:int,req:Rev,authorization:str|None=Header(None)): return aside(id,req,authorization,False)
@router.post("/line/{id}/delete")
def delete(id:int,req:Rev,authorization:str|None=Header(None)):
    def fn(c,actor):
        n = match(c,id,req.revision)
        c.execute("DELETE FROM app_note_history WHERE note=?",(id,)); c.execute("DELETE FROM app_notes WHERE id=?",(id,))
        return dict(id=id,app=n["app"],deleted=True)
    return mutate(authorization,"owner",f"app-note-delete:{id}",req,fn)
