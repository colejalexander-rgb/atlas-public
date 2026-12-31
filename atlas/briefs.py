"""What a job says beyond its one line: the project it is for, the test that checks it, and details as long as a page (TEAM-01).

A project and a test are only names here. What they mean, a folder and a command, stands on the worker's own computer
(projects_here.py), so nothing written in Atlas ever becomes a path, a command or an option.
"""
import hashlib
from fastapi import APIRouter, Header
import core, screen
from core import add_columns, authenticate, fail, store

router = APIRouter(prefix="/v1/tasks")

def tables(c):
    add_columns(c,"tasks",project="TEXT",test="TEXT")
    c.execute("CREATE TABLE IF NOT EXISTS task_details(task TEXT PRIMARY KEY, text TEXT NOT NULL)")

def lines(text):
    """Lines of visible text, which is what is kept, shown and given to an agent."""
    return "\n".join(screen.visible(line).rstrip() for line in text.replace("\r\n","\n").split("\n")).strip()
def check(req):
    """Refuse a job whose names or details cannot be used, before anything is stored."""
    if (req.project is None)!=(req.test is None): fail(422,"Name the project and its test together")
    if screen.secret(f"{req.project} {req.test}"): fail(422,screen.MESSAGE)
    if req.details is None: return
    if screen.hidden(req.details) or screen.secret(lines(req.details)): fail(422,screen.MESSAGE)
    if not lines(req.details): fail(422,"The details have no visible text")
def setup(c,id,req):
    if req.workflow:      # each job of a workflow is built on the results before it, and those are commits of one project
        for other, in c.execute("SELECT DISTINCT project FROM tasks WHERE workflow=? AND id<>?",(req.workflow,id)).fetchall():
            if other!=req.project: fail(409,f"The workflow {req.workflow} belongs to "+(f"the project {other}" if other else "no project"))
    c.execute("UPDATE tasks SET project=?,test=? WHERE id=?",(req.project,req.test,id))
    if req.details: c.execute("INSERT INTO task_details VALUES(?,?)",(id,lines(req.details)))
def text(c,id): row = c.execute("SELECT text FROM task_details WHERE task=?",(id,)).fetchone(); return row and row[0]
def job(c,id):
    """The names, whether there are details, and a mark of all three that a worker brings back. The details have their own address, so that the overview stays short."""
    project,test = c.execute("SELECT project,test FROM tasks WHERE id=?",(id,)).fetchone(); more = text(c,id)
    return dict(project=project,test=test,has_details=more is not None,brief=mark(project,test,more))
def mark(project,test,details): return None if project is None and details is None else hashlib.sha256(core.stringify([project,test,details]).encode()).hexdigest()[:16]
def claimed(c,id,brought):
    """A worker that does not know of the project or the details would do another job than the one that was given."""
    if brought!=job(c,id)["brief"]: fail(409,"This job names a project or has details that this worker did not read. Update the worker" if brought is None else "This job reads differently now. Look again")

@router.get("/{id}/details")
def details(id:str,authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"read"); core.task(c,id)
        return dict(task=id,**job(c,id),details=text(c,id))
