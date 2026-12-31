"""The diff, test and log behind an attempt. Shown as text, never executed."""
from typing import Annotated
from fastapi import APIRouter, Header
from pydantic import Field, StringConstraints, field_serializer
import screen
from core import Strict, authenticate, fail, store
from isolated import CUT

router = APIRouter(prefix="/v1/tasks")
class Result(Strict):
    base:str=Field(pattern=r'^[0-9a-f]{40,64}$')
    commit:str=Field(pattern=r'^[0-9a-f]{40,64}$')
    diff:Annotated[str,StringConstraints(strip_whitespace=False)]=Field(max_length=65536)      # Git refuses a change without its last line break
    log:str=Field(max_length=65536)
    command:str=Field(min_length=1,max_length=400)
    exit_code:int
    @field_serializer("diff")
    def told(self,diff): return diff.strip()      # as the request log always had it, so that a repeat of an older request is still one. save() keeps it whole
FIELDS = tuple(Result.model_fields)

def tables(c):
    c.execute("""CREATE TABLE IF NOT EXISTS results(task TEXT NOT NULL, number INTEGER NOT NULL, base TEXT NOT NULL, commit_id TEXT NOT NULL,
        diff TEXT NOT NULL, log TEXT NOT NULL, command TEXT NOT NULL, exit_code INTEGER NOT NULL, PRIMARY KEY(task,number))""")
def check(outcome,result,first=False):
    """first: the job writes tests before the work is done, so they have to fail (LINE-03). Atlas knows that from the job and not from the worker."""
    if outcome=="passed" and (bool(result.exit_code)!=first or not result.diff.strip()): fail(422,"A pass needs a change and tests that fail, as the work is not done yet" if first else "A pass needs a change and a passing test")
def cover(r):
    """The result without lines that look like they hold a secret, and whether the change itself adds one. Refusing it would lose the run and start it again."""
    diff,went = screen.cover(r.diff,diff=True)
    return r.model_copy(update=dict(diff=diff,log=screen.cover(r.log)[0],command=screen.cover(r.command)[0])),screen.adds(r.diff,went)
def save(c,id,number,r):
    c.execute("INSERT INTO results VALUES(?,?,?,?,?,?,?,?)",(id,number,*(getattr(r,k) for k in FIELDS)))
    c.execute("UPDATE attempts SET commit_id=?,command=? WHERE task=? AND number=?",(r.commit,r.command,id,number))

@router.get("/{id}/attempts/{number}/result")
def result(id:str,number:int,authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"read")
        row = c.execute("SELECT base,commit_id,diff,log,command,exit_code FROM results WHERE task=? AND number=?",(id,number)).fetchone()
        if not row: fail(404,"No stored result for this attempt")
        return dict(zip(FIELDS,row),task=id,number=number)
