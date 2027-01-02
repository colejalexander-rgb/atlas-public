"""One private conversation that can move between AIs. CHAT-01, and the model on the owner's desktop, LOCAL-01.

Off unless ATLAS_CHAT is on or the desktop's model is set up. ChatGPT needs ATLAS_CHAT. Only the owner reads or writes
it. It has no tools and starts no work. Nothing is sent except for a message or a Try again from the owner, and never to
another AI than the one chosen for it. A chat that holds a message for the desktop stays there.
"""
import asyncio, html, secrets, time
from contextlib import aclosing
from threading import Lock, Thread
from typing import Annotated, ClassVar, Literal
from fastapi import APIRouter, Header
from fastapi import Request as Web
from fastapi.responses import HTMLResponse
from pydantic import AfterValidator, Field
import chatgpt, controls, core, local_model, pauses, screen
from core import Request, authenticate, fail, mutate, store
from settings import setting

router = APIRouter(prefix="/v1/chat")
TICK = 0.5            # seconds between two looks at Stop, and between two saves of a growing answer
LONGEST_TURN = 900    # seconds
WHOLE = 400_000       # characters of one conversation that may be sent
LOCAL_WHOLE = 90_000  # the same for My PC, whose model reads 32,768 tokens
# The names the providers' pauses use, so that a pause counts for the chat and for agents alike. The switch beside the
# pause is for agents only.
LABELS = {"codex":"ChatGPT","claude":"Claude","local":"My PC"}
NOT_ON = "The connection to ChatGPT is off (ATLAS_CHAT)"
STAYS = "This chat holds messages for My PC only. Start a new chat to use another AI"
NO_CLAUDE = "Waits for Anthropic to confirm that a private app for one person may use the Claude plan"
ABOUT = ("You are talking with one person in Atlas, their private app. You have no tools and cannot open files, browse or act. "
         "Say so when asked to. Earlier answers in this conversation may come from another AI.")

def tables(c):
    c.execute("CREATE TABLE IF NOT EXISTS chats(id TEXT PRIMARY KEY, title TEXT NOT NULL, created REAL NOT NULL, updated REAL NOT NULL)")
    # state: done, or for an answer also writing, stopped, failed and interrupted. why says what happened.
    c.execute("""CREATE TABLE IF NOT EXISTS chat_messages(seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT UNIQUE NOT NULL, chat TEXT NOT NULL, role TEXT NOT NULL,
        text TEXT NOT NULL, provider TEXT NOT NULL, model TEXT NOT NULL, state TEXT NOT NULL, why TEXT, at REAL NOT NULL, ended REAL, tokens_in INTEGER, tokens_out INTEGER)""")
    c.execute("CREATE INDEX IF NOT EXISTS messages_of_chat ON chat_messages(chat)")      # without it the list of chats read every message once for each chat
def on(): return setting("CHAT").lower()=="on"
def shown(): return on() or local_model.configured()
def enabled(): return shown() or fail(404,"The chat is off")
def chatgpt_on(): return on() or fail(404,NOT_ON)
def sweep():
    """At a start of Atlas nothing is being written any more."""
    with store() as c: c.execute("UPDATE chat_messages SET state='interrupted',why='Atlas restarted',ended=? WHERE state='writing'",(core.now(),))

def writable(text):
    try: text.encode()
    except UnicodeEncodeError: raise ValueError("This text has a character that cannot be stored")
    if not text.strip(): raise ValueError("Write something first")
    return text
Model = Annotated[str,Field(pattern=r'^[A-Za-z0-9_.:-]{1,100}$')]
class Turn(Request):
    provider:Literal["codex","claude","local"]
    model:Model
    last:int=Field(ge=0)      # the newest message the page had seen
class Send(Turn):
    chat:str|None=Field(default=None,pattern=r'^[0-9a-f]{16}$')
    text:Annotated[str,Field(min_length=1,max_length=40_000),AfterValidator(writable)]
    digested:ClassVar=("text",)
class SignIn(Request):
    other:bool=False

def may_send(c,provider):
    if provider=="claude": fail(409,"Claude is off. "+NO_CLAUDE)
    if controls.stopped(c): fail(409,controls.STOPPED)
    if c.execute("SELECT 1 FROM chat_messages WHERE state='writing'").fetchone(): fail(409,"An answer is still being written. Wait for it or stop it")
    if provider=="local":
        if (why := local_model.view(c)["why"]) or not local_model.configured(): fail(409,why or "The desktop's model is not set up")
        return
    if not on(): fail(409,NOT_ON)
    if (p := pauses.one(c,provider))["paused"]: fail(409,f"{LABELS[provider]} is paused: {p['detail']}")
    if not chatgpt.account(): fail(409,"Sign in with ChatGPT first")
def rows(c,chat,after=0):
    if not c.execute("SELECT 1 FROM chats WHERE id=?",(chat,)).fetchone(): fail(404,"No such chat")
    names = "seq","id","role","text","provider","model","state","why","at","tokens_in","tokens_out"
    return [dict(zip(names,r)) for r in c.execute(f"SELECT {','.join(names)} FROM chat_messages WHERE chat=? AND seq>? ORDER BY seq",(chat,after))]
def seen(messages,last):
    if (messages[-1]["seq"] if messages else 0)!=last: fail(409,"This chat went on somewhere else. Refresh first")
def stays(messages,provider):
    """What was written for the desktop never goes to another AI, also not as part of a longer chat."""
    if provider!="local" and any(m["provider"]=="local" for m in messages): fail(409,STAYS)
def history(messages):
    """What an AI is sent, up to the owner's last message. An answer that was tried again counts once, in its newest form with text."""
    out = []
    for m in messages:
        if not m["text"]: continue
        if out and out[-1]["role"]==m["role"]=="assistant": out.pop()
        out.append(dict(role=m["role"],content=m["text"]))
    if out and out[-1]["role"]=="assistant": out.pop()
    return out
def fits(messages,more="",provider=None):
    if sum(len(m["content"]) for m in history([*messages,dict(role="user",text=more)]))>(LOCAL_WHOLE if provider=="local" else WHOLE): fail(422,"This chat is too long to send. Start a new one")
def add(c,chat,role,text,req,state):
    id,at = secrets.token_hex(8),core.now()
    seq = c.execute("INSERT INTO chat_messages(id,chat,role,text,provider,model,state,at) VALUES(?,?,?,?,?,?,?,?)",(id,chat,role,text,req.provider,req.model,state,at)).lastrowid
    c.execute("UPDATE chats SET updated=? WHERE id=?",(at,chat))
    return id,seq

def turn(authorization,action,req,prepare):
    """Store a turn and start its answer. The same request again only reads what the first one gave."""
    enabled(); new = []
    def op(c,actor):
        may_send(c,req.provider)
        chat = prepare(c)
        id,seq = add(c,chat,"assistant","",req,"writing"); new.append(id)
        return dict(chat=chat,answer=id,seq=seq)
    result = mutate(authorization,"owner",action,req,op)
    for id in new: start(id)
    return result

@router.get("")
def listed(authorization:str|None=Header(None)):
    enabled()
    with store(False) as c:
        authenticate(c,authorization,"owner")
        paused,account,stopped = pauses.one(c,"codex"),chatgpt.account(),controls.stopped(c)
        state,why = ("paused",paused["detail"]) if paused["paused"] else ("ready",None) if account else ("signed out",None)
        if not on(): state,why,account = "off",NOT_ON,None
        ways = [dict(name="codex",label="ChatGPT",state=state,why=why,revision=paused["revision"],account=account,allowance_left=None),
                dict(name="claude",label="Claude",state="off",why=NO_CLAUDE,revision=None,account=None,allowance_left=None)]
        if local_model.configured():
            m = local_model.view(c); ways.append(dict(name="local",label="My PC",state=m["state"],why=m["why"],model=m["model"],revision=None,account=None,allowance_left=None))
        return dict(stopped=stopped,ways=ways,
            chats=[dict(id=i,title=t,updated=u,writing=bool(w)) for i,t,u,w in c.execute("""SELECT id,title,updated,
                EXISTS(SELECT 1 FROM chat_messages WHERE chat=chats.id AND state='writing') FROM chats ORDER BY updated DESC,id""")])

@router.get("/models")
def models(authorization:str|None=Header(None)):
    chatgpt_on()
    with store(False) as c: authenticate(c,authorization,"owner")
    try: return {"models":chatgpt.models()}
    except chatgpt.Problem as e:
        if e.kind in ("quota","billing"):
            with store() as c: hold(c,e)
        fail(409,e.text)

@router.post("/send")
def send(req:Send,authorization:str|None=Header(None)):
    def prepare(c):
        if screen.secret(req.text): fail(422,screen.MESSAGE)
        chat,before = req.chat,rows(c,req.chat) if req.chat else []
        seen(before,req.last); stays(before,req.provider); fits(before,req.text,req.provider)
        if not chat:
            chat,at = secrets.token_hex(8),core.now()
            c.execute("INSERT INTO chats VALUES(?,?,?,?)",(chat,screen.tidy(req.text)[:60] or "New chat",at,at))
        add(c,chat,"user",req.text,req,"done")
        return chat
    return turn(authorization,"chat-send",req,prepare)

@router.post("/{id}/retry")
def retry(id:str,req:Turn,authorization:str|None=Header(None)):
    def prepare(c):
        before = rows(c,id); seen(before,req.last)
        if not before or before[-1]["role"]!="assistant" or before[-1]["state"]=="done": fail(409,"There is nothing to try again")
        stays(before,req.provider); fits(before,provider=req.provider)
        return id
    return turn(authorization,f"chat-retry:{id}",req,prepare)

@router.post("/{id}/stop")
def stop(id:str,req:Request,authorization:str|None=Header(None)):
    enabled()
    return mutate(authorization,"owner",f"chat-stop:{id}",req,lambda c,actor:{"stopped":c.execute(
        "UPDATE chat_messages SET state='stopped',why='Stopped by you',ended=? WHERE chat=? AND state='writing'",(core.now(),id)).rowcount})

@router.post("/{id}/delete")
def delete(id:str,req:Request,authorization:str|None=Header(None)):
    enabled()
    def op(c,actor):
        if any(m["state"]=="writing" for m in rows(c,id)): fail(409,"Stop the answer first")
        c.execute("DELETE FROM chat_messages WHERE chat=?",(id,)); c.execute("DELETE FROM chats WHERE id=?",(id,))
        return {"deleted":id}
    return mutate(authorization,"owner",f"chat-delete:{id}",req,op)

@router.post("/chatgpt/sign-in")
def sign_in(req:SignIn,web:Web,authorization:str|None=Header(None)):
    # Not in the request record, as the address can name the account. A repeat only makes another address.
    chatgpt_on()
    with store() as c:
        authenticate(c,authorization,"owner"); core.note(c,"owner","chat sign-in begun",{"provider":"codex"})
    if req.other and chatgpt.account(): fail(409,"Sign out of ChatGPT first")
    # At the private address this port is the published one. OpenAI sends the browser back to this computer only.
    port = web.url.port if web.url.hostname in ("127.0.0.1","localhost") and web.url.port else 8876
    return {"address":chatgpt.begin(port,req.other)}

@router.get("/chatgpt/callback")
def callback(web:Web):
    """The browser comes back from OpenAI without a key. The state it carries, made for the owner, is what lets it in."""
    chatgpt_on()
    said = {k:v for k,v in web.query_params.items() if k in ("state","code","scope","client_id","error")}
    if any(len(v)>8192 for v in said.values()): said = {}
    try: chatgpt.finish(**said); good,text = True,"ChatGPT is connected. Close this page and go back to Atlas."
    except chatgpt.Problem as e: good,text = False,e.text+"."
    if good:
        with store() as c: core.note(c,"owner","chat signed in",{"provider":"codex"})
    return HTMLResponse(f'<!doctype html><html lang="en"><meta name="viewport" content="width=device-width"><meta name="color-scheme" content="dark light"><title>Atlas</title><h1>Atlas</h1><p>{html.escape(text)}</p>',200 if good else 400)

@router.post("/chatgpt/sign-out")
def sign_out(req:Request,authorization:str|None=Header(None)):
    import advisors
    enabled()
    with store(False) as c: authenticate(c,authorization,"owner")
    data = chatgpt.forget()      # first, so that no message can begin after the open answer is ended
    try:
        with store() as c:
            c.execute("UPDATE chat_messages SET state='stopped',why='You signed out',ended=? WHERE state='writing' AND provider='codex'",(core.now(),)); advisors.signed_out(c)
            core.note(c,"owner","chat signed out",{"provider":"codex"})
    finally: sure = chatgpt.end(data)      # also when the database is busy, as the key is only known here now
    return {"confirmed":sure}

@router.get("/{id}")
def read(id:str,after:int=0,authorization:str|None=Header(None)):
    enabled()
    with store(False) as c:
        authenticate(c,authorization,"owner")
        return {"id":id,"messages":rows(c,id,after)}

# Answers are written on a loop of their own, so closing the page or locking the phone does not end one.
_loop,_loop_lock,_last = None,Lock(),None
def start(id):
    global _loop,_last
    with _loop_lock:
        if not _loop:
            _loop = asyncio.new_event_loop(); Thread(target=_loop.run_forever,daemon=True,name="chat").start()
    _last = asyncio.run_coroutine_threadsafe(watch(id),_loop)

class Ended(Exception):
    """This answer is not wanted any more, and its row already says why or is told by args."""
def hold(c,e):
    if e.kind in ("quota","billing"): pauses.pause(c,"codex",pauses.Pause(reason=e.kind,detail=e.text))
def keep(id,parts,state="writing",why=None,used=None,problem=None):
    """Save an answer that is still open. An allowance or payment problem pauses ChatGPT in the same step."""
    used = {k:v for k,v in (used or {}).items() if type(v) is int and 0<=v<2**53}
    text = "".join(parts).encode("utf-8","replace").decode()
    with store() as c:
        done = c.execute("UPDATE chat_messages SET text=?,state=?,why=?,ended=?,tokens_in=?,tokens_out=? WHERE id=? AND state='writing'",
            (text,state,why,None if state=="writing" else core.now(),used.get("input_tokens"),used.get("output_tokens"),id)).rowcount
        # Stop ended it between two saves. What had arrived by then is kept too.
        if not done: c.execute("UPDATE chat_messages SET text=? WHERE id=? AND state='stopped'",(text,id))
        if problem: hold(c,problem)
def wanted(c,id):
    if controls.stopped(c): raise Ended("stopped",controls.STOPPED)
    row = c.execute("SELECT provider FROM chat_messages WHERE id=? AND state='writing'",(id,)).fetchone()
    if not row: raise Ended("stopped","Stopped by you")
    if row[0]=="local" and not local_model.view(c)["enabled"]: raise Ended("stopped","The model was switched off")
def may_go(id):
    """Asked right before a message leaves: renewing a key can take a while, and the owner may have changed their mind."""
    with store(False,patient=True) as c:
        wanted(c,id)
        if c.execute("SELECT provider FROM chat_messages WHERE id=?",(id,)).fetchone()[0]=="local":
            if why := local_model.view(c)["why"]: raise chatgpt.Problem("again",why)
            return
        if (p := pauses.one(c,"codex"))["paused"]: raise chatgpt.Problem("again",f"ChatGPT is paused: {p['detail']}")
    if not chatgpt.account(): raise chatgpt.Problem("sign-in",chatgpt.SIGN_IN)

async def watch(id):
    """Write one answer, and end it when the owner does or it takes too long."""
    parts,saved,ends = [],0,time.monotonic()+LONGEST_TURN
    work = asyncio.ensure_future(write(id,parts))
    over = None
    while not over and not (await asyncio.wait({work},timeout=TICK))[0]:
        if time.monotonic()>ends: over = dict(state="failed",why="It took too long"); break
        try:
            with store(False) as c: wanted(c,id)
            # Saved here and not as a piece arrives, so what came before a long silence is shown during it.
            if (n := len(parts))>saved: keep(id,parts); saved = n
        except Ended as e: over = dict(zip(("state","why"),e.args))
        except Exception: pass      # such as a busy database. The next look is soon
    work.cancel()
    try: said = await work
    except Ended as e: said = dict(zip(("state","why"),e.args))
    except (asyncio.CancelledError,Exception): said = dict(state="failed",why="Atlas could not go on with this answer")
    # An answer is never left open, and a pause is never lost: this goes on until the database takes it.
    wait = TICK
    while True:
        try: return keep(id,parts,**(over or said))
        except Exception: await asyncio.sleep(wait); wait = min(30,wait*2)
async def write(id,parts):
    """Collect the answer in parts. Returns how it ended."""
    with store(False,patient=True) as c:
        chat,provider,model,seq = c.execute("SELECT chat,provider,model,seq FROM chat_messages WHERE id=?",(id,)).fetchone()
        messages = history([m for m in rows(c,chat) if m["seq"]<seq])
    try:
        way = local_model.answer if provider=="local" else chatgpt.answer
        async with aclosing(way(model,ABOUT,messages,lambda:may_go(id))) as pieces:
            async for piece in pieces:
                if isinstance(piece,str): parts.append(piece)
                elif parts: return dict(state="done",used=piece)
                else: return dict(state="failed",why=f"{LABELS[provider]} sent no text",used=piece)
    except chatgpt.Problem as e: return dict(state="failed",why=e.text,problem=e)
