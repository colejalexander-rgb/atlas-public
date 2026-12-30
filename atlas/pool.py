"""How many workers may run at once, and which jobs would get in each other's way.

One slot is the default, so an upgrade changes nothing until the owner asks for more. Everything here is read and
decided inside the claim's own transaction, so two workers can never both take the last slot.
"""
from fastapi import APIRouter, Header
from pydantic import Field
import core, isolated
from core import Rev, add_columns, fail, mutate

router = APIRouter(prefix="/v1/pool")
MOST = 8

def tables(c):
    c.execute("CREATE TABLE IF NOT EXISTS pool(id INTEGER PRIMARY KEY, revision INTEGER NOT NULL, slots INTEGER NOT NULL, heavy INTEGER NOT NULL)")
    c.execute("INSERT OR IGNORE INTO pool VALUES(1,1,1,1)")
    add_columns(c,"tasks",output="TEXT")

def setup(c,id,output): c.execute("UPDATE tasks SET output=? WHERE id=?",(output,id))
def details(c,id): return dict(output=c.execute("SELECT output FROM tasks WHERE id=?",(id,)).fetchone()[0])
def settings(c): return dict(zip(("revision","slots","heavy"),c.execute("SELECT revision,slots,heavy FROM pool WHERE id=1").fetchone()))

def view(c):
    """Who runs now, for anyone who may read tasks. A lease that ran out, or whose worker lost access, holds no slot."""
    import modes
    rows = c.execute("""SELECT l.task,l.actor,l.adapter,l.attempt,l.started,l.expires,coalesce(i.revoked,0),t.output FROM worker_leases l JOIN tasks t ON t.id=l.task
        LEFT JOIN identities i ON i.name=l.actor WHERE l.status='active' ORDER BY l.started,l.rowid""").fetchall()
    leases = [dict(task=t,worker=w,adapter=a,load=(load:=modes.load(c,t,a) or "heavy"),heavy=load!="light",attempt=n,started_epoch=s,expires_epoch=e,expired=e<=core.now() or bool(gone),output=out) for t,w,a,n,s,e,gone,out in rows]
    return dict(settings(c),busy=sum(not l["expired"] for l in leases),leases=leases,simulated=True)

def may_start(c,actor,id,heavy):
    """Refuse a claim that has no slot or would write where another worker is writing. Dead leases are already gone."""
    pool,leases = settings(c),view(c)["leases"]
    if any(l["worker"]==actor for l in leases): fail(409,"This worker already holds a lease")
    if len(leases)>=pool["slots"]: fail(409,"A worker lease is already active" if pool["slots"]==1 else f"All {pool['slots']} slots are in use")
    if heavy and sum(l["heavy"] for l in leases)>=pool["heavy"]: fail(409,f"No slot is free for a heavy job. {pool['heavy']} may run at once")
    mine = details(c,id)["output"]
    for l in leases:
        if isolated.clash(mine,l["output"]): fail(409,f"{l['task']} is writing to {l['output']} now")

class Size(Rev):
    slots:int=Field(ge=1,le=MOST)
    heavy:int=Field(ge=0,le=MOST)
@router.post("")
def change(req:Size,authorization:str|None=Header(None)):
    if req.heavy>req.slots: fail(422,"Heavy jobs cannot have more slots than there are")
    def op(c,actor):
        if settings(c)["revision"]!=req.revision: fail(409,"The number of workers changed. Refresh first")
        # With fewer slots, what runs goes on. Nothing new starts until enough of it has ended.
        c.execute("UPDATE pool SET revision=revision+1,slots=?,heavy=? WHERE id=1",(req.slots,req.heavy))
        return settings(c)
    return mutate(authorization,"owner","pool",req,op)
