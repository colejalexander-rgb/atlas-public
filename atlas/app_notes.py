"""What Atlas knows about an area is the area's page in docs/human/areas, the same text a coding tool reads (NOTES-02).

The page is public. Atlas shows it and hands it to its agents, and never writes it. The tables hold what the owner wrote in Atlas
before that. It is shown and still handed to builders, and only the owner sets it aside or deletes it. Statements that Atlas
itself wrote stay stored and are read by nobody.
"""
import hashlib
from pathlib import Path
from fastapi import APIRouter, Header
import advisors, core, screen
from core import Rev, authenticate, fail, mutate, store

router = APIRouter(prefix="/v1/app-notes")
ROOT = Path(__file__).resolve().parent.parent      # the repository, or /srv in Atlas's own image
APPS = {"job-search":"Job Search","finance":"Finance","food":"Food","income":"Income experiments","burble":"Burble","atlas":"Atlas itself"}
PAGES = {"job-search":"Job-Search","finance":"Finance","food":"Food","income":"Income-Experiments","burble":"Burble","atlas":"Atlas"}
ROOM = 8000       # characters of one page, which tools/docs.py holds it to
PARTS = {"purpose":"What it is for","map":"Which file does what","rules":"How it works, and what must stay true","said":"What you have said about it","open":"Open problems"}

def tables(c):
    # by: who wrote the words that are there now. "atlas" is a statement Atlas wrote itself, which is no longer read.
    c.execute("""CREATE TABLE IF NOT EXISTS app_notes(id INTEGER PRIMARY KEY AUTOINCREMENT, app TEXT NOT NULL, revision INTEGER NOT NULL, part TEXT NOT NULL, text TEXT NOT NULL,
        path TEXT, mark TEXT, checked REAL, by TEXT NOT NULL, locked INTEGER NOT NULL, archived INTEGER NOT NULL, added REAL NOT NULL, changed REAL NOT NULL)""")
    c.execute("CREATE TABLE IF NOT EXISTS app_note_history(seq INTEGER PRIMARY KEY AUTOINCREMENT, note INTEGER NOT NULL, revision INTEGER NOT NULL, part TEXT NOT NULL, text TEXT NOT NULL, path TEXT, by TEXT NOT NULL, at REAL NOT NULL)")

def file(app): return f"docs/human/areas/{PAGES[app]}.md"
def page(app):
    """The area's page, or None when this copy of Atlas has none."""
    try: return (ROOT/file(app)).read_text(encoding="utf-8").strip() or None
    except (OSError,UnicodeDecodeError): return None

def mark(path):
    """A mark of the installed file, or None when there is no such file here."""
    at = ROOT/path
    try: return hashlib.sha256(at.read_bytes().replace(b"\r\n",b"\n")).hexdigest()[:16] if at.resolve().is_relative_to(ROOT.resolve()) else None
    except OSError: return None
def stale(n):
    """Whether the file a statement is about has changed since it was last checked against it."""
    return n["path"] is not None and (not n["mark"] or mark(n["path"])!=n["mark"])
COLS = ("id","app","revision","part","text","path","mark","by","archived","changed")
def every(c,where,*args): return [dict(zip(COLS,r)) for r in c.execute(f"SELECT {','.join(COLS)} FROM app_notes WHERE {where} ORDER BY id",args).fetchall()]
def yours(c,app,but=""): return every(c,"app=? AND by<>'atlas'"+but,app)
def one(c,id): return next(iter(every(c,"id=?",id)),None) or fail(404,"No such statement")
def match(c,id,revision):
    n = one(c,id)
    if n["revision"]!=revision: fail(409,"Stale revision")
    return n
def shown(n): return {**{k:n[k] for k in ("id","revision","part","text","by","changed")},"file":n["path"],"archived":bool(n["archived"]),"stale":stale(n)}
def done(n): return {k:v for k,v in shown(n).items() if k!="text"}      # what a write answers, as that is logged
def known(app): return app if app in APPS else fail(404,"No such app")

def told(c,app):
    """What a builder of this app is given: its page, then the statements of the owner's that are in use. None with nothing to give.
    A statement is handed on only with a private list, and never when that list or the secret shapes match it."""
    out = [text] if (text := page(app)) else []
    rows = [] if advisors.words() is None else [n for n in yours(c,app," AND archived=0") if not advisors.private(n["text"],None) and not screen.secret(n["text"])]
    if rows:
        out.append("What the owner wrote in Atlas about this area")
        for part,title in PARTS.items():
            these = [n for n in rows if n["part"]==part]
            if these: out += [title]+[f"- {n['text']}"+(f" [{n['path']}]" if n["path"] else "")+(" (unchecked: the file changed since)" if stale(n) else "") for n in these]
    return "\n".join(out) or None

@router.get("")
def apps(authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"read")
        return dict(apps=[dict(id=id,name=name,file=file(id),yours=len(yours(c,id," AND archived=0"))) for id,name in APPS.items()])
@router.get("/for/{task}")
def for_job(task:str,authorization:str|None=Header(None)):
    """What the one who does a job is given: the page of the app whose Product Owner proposed its ticket. A job added by hand is given none."""
    with store(False) as c:
        authenticate(c,authorization,"read")
        row = c.execute("SELECT o.area FROM tickets t JOIN owners o ON o.agent=t.agent WHERE t.task IN (?,?)",(task,task.removesuffix("-design").removesuffix("-tests"))).fetchone()
        return dict(text=told(c,row[0]) if row else None)
@router.get("/{app}")
def read(app:str,authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner")      # the owner's statements unfiltered. Anyone else is handed told() alone
        return dict(app=known(app),name=APPS[app],file=file(app),text=page(app),handed=advisors.words() is not None,notes=[shown(n) for n in yours(c,app)])
@router.get("/line/{id}/history")
def history(id:int,authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner"); one(c,id)
        return dict(earlier=[dict(zip(("revision","part","text","path","by","at"),r)) for r in c.execute("SELECT revision,part,text,path,by,at FROM app_note_history WHERE note=? ORDER BY seq DESC",(id,))])

def aside(id,req,authorization,yes):
    def fn(c,actor):
        n = match(c,id,req.revision)
        if bool(n["archived"])==yes: fail(409,"It is set aside already" if yes else "It is in use already")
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
