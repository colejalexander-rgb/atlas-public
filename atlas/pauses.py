"""Each provider's on switch, and the pause that follows used-up allowance or unclear billing."""
from typing import Literal
from fastapi import APIRouter, Header
from pydantic import Field
import providers
from core import Request, Rev, Strict, fail, mutate, stamp

router = APIRouter(prefix="/v1/providers")
Name = Literal["claude","codex"]
import costs, screen
class Pause(Strict):
    reason:Literal["quota","billing"]
    detail:str=Field(min_length=1,max_length=200)
    resets_at:float|None=Field(default=None,ge=0,le=1e11)
LEFT_OUT = "The provider's own words are left out, as they looked like they hold a password, token or key"
def cover(p):
    """A pause without words that look like a secret. Refusing it would leave the provider running."""
    return p.model_copy(update=dict(detail=LEFT_OUT)) if screen.hidden(p.detail) else p
class PauseNow(Request,Pause): pass
class Switch(Rev):
    enabled:bool

def tables(c):
    c.execute("""CREATE TABLE IF NOT EXISTS providers(name TEXT PRIMARY KEY, revision INTEGER NOT NULL, enabled INTEGER NOT NULL,
        paused TEXT, detail TEXT, resets_at REAL, at TEXT)""")
    for name in Name.__args__: c.execute("INSERT OR IGNORE INTO providers(name,revision,enabled) VALUES(?,1,0)",(name,))
def ran(c,name):
    """How often this provider's own program worked, checked, advised, looked after an area or drafted an application, and when it last began. Everything else was the pretend one (TEAM-02)."""
    n,last = c.execute("""SELECT count(*),max(at) FROM (SELECT recorded_at AS at FROM attempts WHERE provider=:p AND simulated=0
        UNION ALL SELECT began FROM task_checks WHERE provider=:p AND real=1
        UNION ALL SELECT sent FROM advisor_questions WHERE :p='claude' AND real=1
        UNION ALL SELECT began FROM owner_runs WHERE provider=:p AND real=1
        UNION ALL SELECT began FROM draft_runs WHERE provider=:p AND real=1)""",dict(p=name)).fetchone()
    return dict(simulated=not n,real_runs=n,last_real_epoch=last)
def really(req,provider):
    """Refuse the word real for a program that has no way to run here."""
    if req.real and provider not in providers.REAL: fail(422,f"{provider}'s own program cannot run in this version, so this is no real run")
def listing(c):
    return [dict(name=n,revision=r,enabled=bool(e),paused=p,detail=d,resets_at_epoch=t,paused_at=at,**ran(c,n))
            for n,r,e,p,d,t,at in c.execute("SELECT name,revision,enabled,paused,detail,resets_at,at FROM providers ORDER BY name")]
def one(c,name): return next(p for p in listing(c) if p["name"]==name)
def may_run(c,name):
    p = one(c,name)
    if not p["enabled"]: fail(409,f"{name} is switched off")
    if p["paused"]: fail(409,f"{name} is paused: {p['detail']}. The owner must resume it")
def pause(c,name,p):
    c.execute("UPDATE providers SET revision=revision+1,paused=?,detail=?,resets_at=?,at=? WHERE name=?",(p.reason,p.detail,p.resets_at,stamp(),name))
    costs.paused(c,name)
    return one(c,name)

@router.post("/{name}/pause")
def pause_now(name:Name,req:PauseNow,authorization:str|None=Header(None)):
    req = cover(req)
    return mutate(authorization,"worker",f"pause:{name}",req,lambda c,actor:pause(c,name,req))
def current(c,name,revision):
    if one(c,name)["revision"]!=revision: fail(409,"This provider changed. Refresh first")
@router.post("/{name}/resume")
def resume(name:Name,req:Rev,authorization:str|None=Header(None)):
    def op(c,actor):
        current(c,name,req.revision)
        c.execute("UPDATE providers SET revision=revision+1,paused=NULL,detail=NULL,resets_at=NULL,at=NULL WHERE name=?",(name,))
        costs.resumed(c,name)
        return one(c,name)
    return mutate(authorization,"owner",f"resume:{name}",req,op)
@router.post("/{name}/switch")
def switch(name:Name,req:Switch,authorization:str|None=Header(None)):
    def op(c,actor):
        current(c,name,req.revision)
        c.execute("UPDATE providers SET revision=revision+1,enabled=? WHERE name=?",(req.enabled,name))
        return one(c,name)
    return mutate(authorization,"owner",f"switch:{name}",req,op)
