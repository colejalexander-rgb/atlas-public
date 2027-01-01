"""What leaves for GitHub once the owner accepted it, and what became of it (LINE-04).

Atlas says what may be sent and keeps the outcome. It never talks to GitHub and never holds the key. deliver.py, a small
program without AI in a container of its own, asks here, opens the pull request and says how it went.
"""
import hashlib, re
from typing import Annotated, ClassVar, Literal
from fastapi import APIRouter, Header
from pydantic import Field, model_validator
import advisors, core, isolated, screen, shapes, workflow
from core import Request, Rev, Strict, authenticate, fail, mutate, store, stringify
from deliver import PROJECT, TO, Unfit, parse

router = APIRouter(prefix="/v1/deliveries")
KEPT,QUIET = 50,600      # how many the page lists, and seconds after which a silent program counts as gone
TROUBLE = ("key","right","limit","unreachable","repository")      # the page has the words for them
MAKERS = dict(claude=("Anthropic","Claude <noreply@anthropic.com>"),codex=("OpenAI","Codex <noreply@codex.invalid>"))
SPLIT = "A sign-in that sends finished work can do nothing else"

def tables(c):
    # state: asked (the owner wants it sent), sending, opened, there (main holds it already) or stopped. A digest stands for exactly what was accepted.
    c.execute("""CREATE TABLE IF NOT EXISTS deliveries(task TEXT NOT NULL, digest TEXT NOT NULL, number INTEGER NOT NULL, state TEXT NOT NULL, pull INTEGER, why TEXT, at REAL NOT NULL, PRIMARY KEY(task,digest))""")
    c.execute("CREATE TABLE IF NOT EXISTS delivery_switch(id INTEGER PRIMARY KEY CHECK(id=1), revision INTEGER NOT NULL, enabled INTEGER NOT NULL, since REAL, seen REAL, trouble TEXT)")
    c.execute("INSERT OR IGNORE INTO delivery_switch VALUES(1,1,0,NULL,NULL,NULL)")
def separate(scopes):
    if "deliver" in scopes and set(scopes)!={"deliver"}: fail(422,SPLIT)
def switch(c): return dict(zip(("revision","enabled","since","seen","trouble"),c.execute("SELECT revision,enabled,since,seen,trouble FROM delivery_switch").fetchone()))

# What may leave
def part(c,id,number):
    """One accepted result as it is needed here, or None when nothing was kept of it."""
    row = c.execute("""SELECT t.title,a.provider,a.model,a.simulated,a.agent,r.diff,t.project FROM tasks t JOIN attempts a ON a.task=t.id JOIN results r ON r.task=a.task AND r.number=a.number
        WHERE t.id=? AND a.number=?""",(id,number)).fetchone()
    return row and dict(zip(("title","provider","model","simulated","agent","diff","project"),row),task=id,attempt=number)
def whole(c,id):
    """(attempt, digest, its inputs) of an accepted job, or None if anything it was made from is no longer what is accepted.
    A job without a workflow only waited for what it needs. It was made without that work, so none of it goes along."""
    if not (last := workflow.latest(c,id)): return None
    behind = workflow.behind(c,id,last[0]) if workflow.name(c,id) else []
    if not all(i["current"] for i in behind): return None
    return last[0],hashlib.sha256(stringify([id,last[1],*((i["task"],i["digest"]) for i in behind)]).encode()).hexdigest(),behind
def finished(c,id):
    """Whether a job is the end of its work: no design or tests, and no other job of its workflow is still built on it."""
    t = dict(id=id,output=c.execute("SELECT output FROM tasks WHERE id=?",(id,)).fetchone()[0])
    return not isolated.design(t) and not isolated.first(t) and not c.execute("SELECT 1 FROM task_needs n JOIN tasks t ON t.id=n.task WHERE n.needs=? AND t.status<>'cancelled' AND t.workflow IS NOT NULL",(id,)).fetchone()
def real(c,id,number): return bool(c.execute("SELECT 1 FROM attempts a JOIN results r ON r.task=a.task AND r.number=a.number WHERE a.task=? AND a.number=? AND a.simulated=0",(id,number)).fetchone())
def candidates(c):
    """(job, attempt, digest, inputs, state) of all that is accepted and could be sent, the oldest first."""
    for id, in c.execute("SELECT id FROM tasks WHERE status='accepted' AND project=? ORDER BY accepted_at,rowid",(PROJECT,)).fetchall():
        if finished(c,id) and (w := whole(c,id)) and real(c,id,w[0]):
            row = c.execute("SELECT state FROM deliveries WHERE task=? AND digest=?",(id,w[1])).fetchone(); yield id,*w,row and row[0]
def due(c,since):
    for id,number,digest,behind,state in candidates(c):
        at = c.execute("SELECT accepted_at FROM tasks WHERE id=?",(id,)).fetchone()[0]
        if state in ("asked","sending") or state is None and at is not None and at>since: return id,number,digest,behind

def added(diff):
    """The name of each file and the text that a change adds to it, read by the program that sends it, so that nothing reads differently there."""
    for f in parse(diff):
        yield f["new"] or f["old"],[f["old"] or "",f["new"] or "",*"".join(f["plus"]).split("\n")]
def stopped(parts,text):
    """Why this may not leave, or None. It names the file and never the word."""
    if advisors.words() is None: return advisors.NO_WORDS
    for p in parts:
        if p is None: return "A job that this was built on was typed in by hand, so there is no change to send"
        if p["project"]!=PROJECT: return "It was built on work of another project, and that stays here"
        if p["simulated"]: return f"{p['task']} was made by the practice AI"
        if isolated.CUT in p["diff"] or not p["diff"].startswith("diff --git "): return f"The change of {p['task']} is too long to be kept whole in Atlas, so it cannot be sent by itself"
        if screen.adds(p["diff"],screen.cover(p["diff"],diff=True)[1]): return f"{p['task']} adds what looks like a password, token or key"
        try: files = list(added(p["diff"]))
        except Unfit as e: return str(e)
        for file,lines in files:
            if screen.strict("\n".join(lines),file) is not None: return f"{p['task']} adds what looks like a password, token or key"
            if advisors.private("\n".join(lines),TO) or advisors.private(" ".join(lines),TO): return f"{screen.tidy(file)[:150] if not advisors.private(file,TO) else 'The name of a file'} holds something from your private list"
            if found := next((r[0] for x in lines if (r := shapes.reasons(x))),None): return f"{screen.tidy(file)[:150]} holds {found}"
    for x in text:
        if screen.hidden(x) or advisors.private(x,TO) or any(map(shapes.reasons,x.split("\n"))): return "The title or the name of an agent holds something private. Give the work a new job with another title"
def plain(text):
    """One line that does nothing at GitHub: it names nobody, and after a merge it closes no issue."""
    return re.sub(r"(?i)\bgh-(?=\d)","GH ",re.sub(r"#(?=\d)","number ",re.sub(r"(?i)\bhttps?://","",screen.tidy(text)).replace("@","(at)")))
def model(name):
    m = re.fullmatch(r"claude-([a-z]+)-(\d+)(?:-(\d{1,2}))?(?:-\d{8})?",name or ""); return f"Claude {m[1].title()} {m[2]}"+(f".{m[3]}" if m[3] else "") if m else name
def message(p):
    maker = MAKERS.get(p["provider"]); return dict(author=maker[1] if maker else "Atlas <noreply@atlas.invalid>",text=f"{plain(p['title'])}\n\nAtlas job {p['task']}, attempt {p['attempt']}\n\n"+(f"AI-Provider: {maker[0]}\n" if maker else "")+(f"AI-Model: {plain(model(p['model']))}\n" if p["model"] else ""))
def body(c,parts,id,number):
    name = lambda agent:plain((row := c.execute("SELECT name FROM crew WHERE id=?",(agent,)).fetchone()) and row[0] or "an agent" if agent else "an agent")
    checked = c.execute("SELECT agent FROM task_reviews WHERE task=? AND number=? AND verdict='approved'",(id,number)).fetchone(); last = parts[-1]
    lines = [plain(last["title"]),"",f"Made by {name(last['agent'])}{' with '+plain(model(last['model'])) if last['model'] else ''}, "+(f"checked by {name(checked[0])} and " if checked else "")+"accepted by the owner in Atlas.","","| Part | Made by |","|---|---|"]
    lines += [f"| {plain(p['title']).replace('|','/')} | {name(p['agent'])}{', '+plain(model(p['model'])) if p['model'] else ''} |" for p in parts]
    return "\n".join([*lines,"","Atlas's own program opened this. It runs no AI and never merges. The tests ran on the owner's computer, and GitHub's checks run here again.","",f"Task: {id}"])
def packed(c,found):
    id,number,digest,behind = found; parts = [part(c,i["task"],i["attempt"]) for i in behind]+[part(c,id,number)]
    if None in parts or any(p["simulated"] or p["project"]!=PROJECT for p in parts): return stopped(parts,[]),None
    title = plain(parts[-1]["title"]); said = body(c,parts,id,number); at = c.execute("SELECT accepted_at FROM tasks WHERE id=?",(id,)).fetchone()[0]
    return stopped(parts,[title,said,*(message(p)["text"] for p in parts)]),dict(task=id,number=number,digest=digest,title=title,body=said,at=int(at),branch=f"agents/{re.sub('[^A-Za-z0-9_-]','-',id)}-{number}-{digest[:8]}",parts=[dict(message(p),task=p["task"],diff=p["diff"]) for p in parts])
def put(c,task,digest,number,state,pull=None,why=None):
    c.execute("INSERT OR REPLACE INTO deliveries VALUES(?,?,?,?,?,?,?)",(task,digest,number,state,pull,why,core.now()))

class Look(Strict):
    trouble:Literal[TROUBLE]|None=None
@router.post("/next")
def next_(req:Look,authorization:str|None=Header(None)):
    """What the program is to send now, or nothing. What may not leave is stopped here and never handed out. Asked again, it gives the same."""
    with store() as c:
        authenticate(c,authorization,"deliver"); s = switch(c); c.execute("UPDATE delivery_switch SET seen=?,trouble=?",(core.now(),req.trouble))
        while s["enabled"] and (found := due(c,s["since"])):
            why,ready = packed(c,found)
            if why==advisors.NO_WORDS: break      # the page says that it is missing. Nothing is lost by waiting
            if why: put(c,found[0],found[2],found[1],"stopped",why=why); continue
            put(c,found[0],found[2],found[1],"sending"); return dict(on=True,delivery=ready)
        return dict(on=bool(s["enabled"]),delivery=None)
class Done(Request):
    digest:str=Field(pattern=r'^[0-9a-f]{64}$')
    state:Literal["opened","there","stopped"]
    pull:int|None=Field(default=None,ge=1,le=10**9)
    why:str|None=Field(default=None,min_length=1,max_length=400)
    @model_validator(mode="after")
    def fits(self):
        if (self.state=="opened")!=(self.pull is not None) or (self.state=="stopped")!=(self.why is not None): raise ValueError("An opened one has its number and a stopped one its reason")
        return self
@router.post("/{task}/done")
def done(task:str,req:Done,authorization:str|None=Header(None)):
    """Only what was handed out can end. It counts even if the owner took the acceptance back meanwhile, because the pull request is there."""
    def op(c,actor):
        row = c.execute("SELECT number,state FROM deliveries WHERE task=? AND digest=?",(task,req.digest)).fetchone()
        if not row or row[1]!="sending": fail(409,"This is not being sent")
        why = req.why and ("The reason is left out: it looked like it holds something private" if screen.hidden(req.why) or advisors.private(req.why,TO) else screen.tidy(req.why))
        put(c,task,req.digest,row[0],req.state,req.pull,why); return dict(task=task,state=req.state,pull=req.pull)
    return mutate(authorization,"deliver",f"delivery:{task}",req,op)

# The owner's part
@router.get("")
def listing(authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner"); s = switch(c); rows = {}
        for t,d,n,state,pull,why,at in c.execute("SELECT task,digest,number,state,pull,why,at FROM deliveries ORDER BY at DESC LIMIT ?",(KEPT,)):
            rows.setdefault(t,[]).append(dict(task=t,number=n,digest=d,state=state,pull=pull,url=pull and f"https://github.com/{TO}/pull/{pull}",why=why,at_epoch=at))
        out = []
        for id,number,digest,_,state in candidates(c):
            at = c.execute("SELECT accepted_at FROM tasks WHERE id=?",(id,)).fetchone()[0]
            if state is None: out.append(dict(task=id,number=number,digest=digest,state="waiting" if s["enabled"] and at is not None and at>s["since"] else "older",pull=None,url=None,why=None,at_epoch=None))
        now = {t:whole(c,t) for t in rows}
        return dict(revision=s["revision"],enabled=bool(s["enabled"]),repository=TO,project=PROJECT,words=advisors.words() is not None,seen_epoch=s["seen"],listening=s["seen"] is not None and -60<=core.now()-s["seen"]<=QUIET,trouble=s["trouble"],
            deliveries=[*out,*(dict(r,current=bool(now[t]) and now[t][1]==r["digest"]) for t,all_ in rows.items() for r in all_)])
class Switch(Rev):
    enabled:bool
@router.post("/switch")
def flip(req:Switch,authorization:str|None=Header(None)):
    """On counts from now. What was accepted before is sent only when the owner asks for it."""
    def op(c,actor):
        s = switch(c)
        if s["revision"]!=req.revision: fail(409,"This changed. Refresh first")
        if req.enabled and advisors.words() is None: fail(409,advisors.NO_WORDS)
        if req.enabled and not s["enabled"]: c.execute("DELETE FROM deliveries WHERE state IN ('asked','sending')")      # begun before this yes, so it is older work now
        if req.enabled!=bool(s["enabled"]): c.execute("UPDATE delivery_switch SET revision=revision+1,enabled=?,since=?",(req.enabled,core.now()))
        return dict(enabled=req.enabled)
    return mutate(authorization,"owner","delivery-switch",req,op)
class Send(Request):
    digest:str=Field(pattern=r'^[0-9a-f]{64}$')
@router.post("/{task}/send")
def send(task:str,req:Send,authorization:str|None=Header(None)):
    """The owner sends an older result, or tries one again that was stopped."""
    def op(c,actor):
        if not switch(c)["enabled"]: fail(409,"Sending to GitHub is switched off")
        found = next((x for x in candidates(c) if x[0]==task),None)
        if not found or found[2]!=req.digest: fail(409,"This is not what is accepted now. Refresh first")
        if found[4] not in (None,"stopped"): fail(409,"This was sent already")
        put(c,task,found[2],found[1],"asked"); return dict(task=task,state="asked")
    return mutate(authorization,"owner",f"delivery-send:{task}",req,op)
