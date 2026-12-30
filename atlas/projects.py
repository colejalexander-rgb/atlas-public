"""A short index per project (roadmap F2), and a way back to an earlier shared-memory note (F6).

Native Docs stay the authority. This index is a pointer: what was last verified, what blocks it, what is next.
"""
from fastapi import APIRouter, Header
from pydantic import Field
import core, screen
from core import Request, Rev, Strict, authenticate, fail, mutate, stamp, store

router = APIRouter(prefix="/v1")
NAME = r'^[A-Za-z0-9_.-]+$'
MOST = 50

def tables(c):
    c.execute("""CREATE TABLE IF NOT EXISTS project_index(project TEXT PRIMARY KEY, revision INTEGER NOT NULL, at TEXT NOT NULL,
        source TEXT NOT NULL, verified TEXT NOT NULL, blocker TEXT NOT NULL, next TEXT NOT NULL)""")
FIELDS = ("project","revision","at","source","verified","blocker","next")
def view(c): return [dict(zip(FIELDS,r)) for r in c.execute(f"SELECT {','.join(FIELDS)} FROM project_index ORDER BY project")]

class Entry(Rev):
    project:str=Field(min_length=1,max_length=64,pattern=NAME)
    source:str=Field(min_length=1,max_length=200)
    verified:str=Field(min_length=1,max_length=300)
    blocker:str=Field(default="",max_length=300)
    next:str=Field(min_length=1,max_length=300)
class Back(Rev):
    project:str=Field(min_length=1,max_length=64,pattern=NAME)
    to:int=Field(ge=2)

@router.post("/projects")
def save(req:Entry,authorization:str|None=Header(None)):
    text = (req.source,req.verified,req.blocker,req.next)
    if screen.secret("\n".join(text)): fail(422,screen.MESSAGE)
    def op(c,actor):
        row = c.execute("SELECT revision FROM project_index WHERE project=?",(req.project,)).fetchone()
        revision = row[0] if row else 1
        if revision!=req.revision: fail(409,"Stale index revision")
        if not row and c.execute("SELECT count(*) FROM project_index").fetchone()[0]>=MOST: fail(409,"Too many projects")
        c.execute("INSERT OR REPLACE INTO project_index VALUES(?,?,?,?,?,?,?)",(req.project,revision+1,stamp(),*text))
        return dict(project=req.project,revision=revision+1)
    return mutate(authorization,"owner","project-index",req,op)

@router.get("/projects")
def projects(authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"read")
        return view(c)

@router.get("/memory/{project}/history")
def history(project:str,authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner")
        return [dict(revision=r,note=n) for r,n in c.execute("SELECT revision,note FROM project_history WHERE project=? ORDER BY revision DESC",(project,))]

@router.post("/memory/rollback")
def rollback(req:Back,authorization:str|None=Header(None)):
    def op(c,actor):
        row = c.execute("SELECT revision FROM project_memory WHERE project=?",(req.project,)).fetchone()
        if not row or row[0]!=req.revision: fail(409,"Stale project revision")
        old = c.execute("SELECT note FROM project_history WHERE project=? AND revision=?",(req.project,req.to)).fetchone()
        if not old: fail(404,"No such earlier revision")
        if screen.secret(old[0]): fail(422,screen.MESSAGE)
        # Going back is a new revision, so nothing is lost and a stale page still cannot overwrite it.
        c.execute("UPDATE project_memory SET revision=?,note=? WHERE project=?",(req.revision+1,old[0],req.project))
        c.execute("INSERT INTO project_history VALUES(?,?,?)",(req.project,req.revision+1,old[0]))
        return dict(project=req.project,revision=req.revision+1,restored=req.to)
    return mutate(authorization,"owner","memory-rollback",req,op)
