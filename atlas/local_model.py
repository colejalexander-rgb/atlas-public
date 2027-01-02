"""A model on the owner's own desktop. LOCAL-01. Off until the owner turns it on, and never set up by Atlas itself.

The desktop's helper (install/model_host.py) says how it is and asks whether the model is wanted. Atlas sends text only
to the address in its own settings, which has to be a Tailscale address. No page and no report can give another.
"""
import ipaddress, json
from typing import Literal
from urllib.parse import urlsplit
import httpx
from fastapi import APIRouter, Header
import chatgpt, controls, core
from core import Request, Rev, acting, authenticate, fail, mutate, note, store
from settings import setting

router = APIRouter(prefix="/v1/local")
FRESH = 60            # seconds a report counts for
LONGEST = 200_000     # characters in one answer
LINE = 1<<20          # bytes in one event
WAKE = 180            # seconds to wait for a word. A model that went to sleep takes a while to load again
KEY_LEAST = 32
TAILSCALE = tuple(ipaddress.ip_network(n) for n in ("100.64.0.0/10","fd7a:115c:a1e0::/48","127.0.0.0/8"))      # the last is this computer
WHY = dict(off="The model is switched off on the desktop",starting="The model is starting",game="A game is running on the desktop",
    trouble="The desktop could not start the model. Its log.txt says why",away="The desktop is off, asleep or not signed in")

def tables(c):
    c.execute("CREATE TABLE IF NOT EXISTS local_model(id INTEGER PRIMARY KEY CHECK(id=1), revision INTEGER NOT NULL, enabled INTEGER NOT NULL, state TEXT, model TEXT, heard REAL)")
    c.execute("INSERT OR IGNORE INTO local_model(id,revision,enabled) VALUES(1,1,0)")

def address():
    """The model's address from the settings, or None. A name is not taken, as it could come to mean another computer."""
    url = setting("MODEL_URL").rstrip("/")
    try:
        u = urlsplit(url); ip = ipaddress.ip_address(u.hostname or "")
        if u.scheme!="http" or not u.port or u.path or u.query or u.fragment or u.username or not any(ip in n for n in TAILSCALE): return None
    except ValueError: return None
    return url
def configured(): return bool(address()) and len(setting("MODEL_KEY"))>=KEY_LEAST

def view(c):
    revision,enabled,state,model,heard = c.execute("SELECT revision,enabled,state,model,heard FROM local_model").fetchone()
    fresh = heard is not None and 0<=core.now()-heard<=FRESH
    state = "off" if not enabled else state if fresh else "away"
    return dict(configured=configured(),revision=revision,enabled=bool(enabled),state=state,model=model if fresh else None,
        why=None if state=="ready" else "The model is switched off in Atlas's settings" if not enabled else WHY[state])

class Switch(Rev):
    enabled:bool
class Report(Request):
    state:Literal["off","starting","ready","game","trouble"]
    model:str|None=None

@router.get("")
def read(authorization:str|None=Header(None)):
    with store(False) as c:
        authenticate(c,authorization,"owner")
        return view(c)
@router.post("")
def switch(req:Switch,authorization:str|None=Header(None)):
    def op(c,actor):
        if view(c)["revision"]!=req.revision: fail(409,"This setting changed. Refresh first")
        if req.enabled and not configured(): fail(409,"The model's address and key are not in Atlas's settings yet. HOST.md says how to add them")
        c.execute("UPDATE local_model SET revision=revision+1,enabled=?",(req.enabled,))
        return view(c)
    return mutate(authorization,"owner","local-model",req,op)
@router.post("/report")
def report(req:Report,authorization:str|None=Header(None)):
    """The helper's word on itself, and the answer to whether the model is wanted. The same report again changes nothing."""
    if req.model is not None and not (0<len(req.model)<=100 and all(x.isascii() and (x.isalnum() or x in "_.:-") for x in req.model)): fail(422,"That is not a model's name")
    with store() as c, acting(authenticate(c,authorization,"report")) as actor:
        before = c.execute("SELECT state FROM local_model").fetchone()[0]
        c.execute("UPDATE local_model SET state=?,model=?,heard=?",(req.state,req.model,core.now()))
        # Only a change is noted. A report every few seconds would push everything else out of the audit view.
        if before!=req.state: note(c,actor,f"local-model:{req.state}",{})
        return dict(wanted=view(c)["enabled"] and configured() and not controls.stopped(c))

async def answer(model,about,messages,may_go):
    """Ask the model on the desktop. Gives pieces of text and, last, what was used. Fails as chatgpt.answer does."""
    may_go()
    body = dict(model=model,stream=True,stream_options=dict(include_usage=True),messages=[dict(role="system",content=about),*messages])
    size,used = 0,None
    try:
        async with chatgpt.client(httpx.AsyncClient,WAKE) as http:
            async with http.stream("POST",address()+"/v1/chat/completions",json=body,headers={"Authorization":"Bearer "+setting("MODEL_KEY")}) as r:
                if r.status_code==401: raise chatgpt.Problem("again","The desktop did not take Atlas's key")
                if r.status_code==400 and b"context" in (await r.aread())[:2000]: raise chatgpt.Problem("again","This chat is too long for the desktop's model. Start a new one")
                if r.status_code!=200: raise chatgpt.Problem("again",f"The model answered with an error, {r.status_code}")
                kept = b""
                async for chunk in r.aiter_bytes():
                    *lines,kept = (kept+chunk).split(b"\n")
                    if len(kept)>LINE: raise chatgpt.Problem("again","The model sent more than Atlas reads")
                    for line in lines:
                        if not line.startswith(b"data:"): continue
                        data = line[5:].strip()
                        if data==b"[DONE]": yield used or {}; return
                        try:
                            event = json.loads(data); choices = event.get("choices") or [{}]
                            usage = event.get("usage"); piece = (choices[0].get("delta") or {}).get("content")
                            if event.get("error"): raise chatgpt.Problem("again","The model could not finish the answer")
                            if choices[0].get("finish_reason")=="length": raise chatgpt.Problem("again","The model ran out of room for its answer")
                        except (ValueError,AttributeError,TypeError,KeyError,IndexError,RecursionError): raise chatgpt.Problem("again","The model sent something Atlas does not understand")
                        if isinstance(usage,dict): used = dict(input_tokens=usage.get("prompt_tokens"),output_tokens=usage.get("completion_tokens"))
                        if isinstance(piece,str) and piece:
                            size += len(piece)
                            if size>LONGEST: raise chatgpt.Problem("again","The answer grew too long")
                            yield piece
    except httpx.HTTPError: raise chatgpt.Problem("again","The desktop did not answer. It may have gone to sleep or started a game")
    raise chatgpt.Problem("again","The answer was cut off")
