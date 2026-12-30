"""Spoken requests as text (roadmap V7, V8 and E7). Speech recognition is not part of this.

A small fixed set of phrases, each run through the same checks as the portal under the microphone's
own identity. The record keeps the source, what was asked and the result, never the words.
Forced power actions, the smart plug and shut down by anyone but the owner are not available by voice.
"""
import hashlib, re
from typing import Literal
from fastapi import APIRouter, Header
from pydantic import Field
import controls, core, monitor, power, screen
from core import Request, Strict, apply_home, authenticate, fail, mutate, store
from insights import module

router = APIRouter(prefix="/v1/voice")
SCENES = ("morning","evening","goodnight","movie","leaving","coming home","vacation","development","gaming")
DARK = ("goodnight","leaving")

class Heard(Request):
    source:str=Field(min_length=1,max_length=32,pattern=r'^[A-Za-z0-9_.-]+$')
    heard:str=Field(min_length=1,max_length=200)
class Command(Request):
    source:str
    intent:Literal["status","backup","progress","light-on","light-off","scene","play","start","restart","shutdown","sleep","backlog","refused","unknown"]
    detail:str=""

PHRASES = [
    (r"(what('s| is) )?(the )?(health|status|diagnostics)( report| check)?|how is (everything|the house)","status"),
    (r"((how old is|what('s| is)) )?(the )?(last )?backup( age| status)?","backup"),
    (r"(what('s| is) )?(the )?(project|task) (status|progress)|how are (the )?(projects|tasks)","progress"),
    (r"(turn )?(on the lights|the lights on|lights on)","light-on"),
    (r"(turn )?(off the lights|the lights off|lights off)","light-off"),
    (r"(run |start )?(the )?(?P<detail>"+"|".join(SCENES)+r")( scene| mode)","scene"),
    (r"play (?P<detail>.{1,80})","play"),
    (r"(start|turn on|wake) (the )?(computer|desktop|pc)","start"),
    (r"restart (the )?(computer|desktop|pc)","restart"),
    (r"shut ?down (the )?(computer|desktop|pc)","shutdown"),
    (r"(sleep|suspend) (the )?(computer|desktop|pc)","sleep"),
    (r"(add|capture) (?P<detail>.{1,160}?) (to|in) (the )?backlog","backlog"),
    (r".*\b(plug|force|forced|kill|power cycle|cut the power|shell|command line)\b.*","refused"),
]
def understand(heard):
    text = " ".join(heard.split()).strip(" .!?")
    text = re.sub(r"^(please |hey atlas,? |atlas,? )+","",text,flags=re.I)
    for pattern,intent in PHRASES:
        m = re.fullmatch(pattern,text,flags=re.I)
        if m:
            detail = m.groupdict().get("detail") or ""
            return intent,detail.lower() if intent=="scene" else detail
    return "unknown",""

SCOPE = {"light-on":"home","light-off":"home","scene":"home","play":"home","start":"home","restart":"home","shutdown":"owner","sleep":"owner","backlog":"task"}

def status(c):
    v = monitor.view(c)
    if v["overall"]=="ok": return "Everything that reports is healthy."
    if not v["alerts"]: return "Status is unknown. "+("A host's reporting is paused." if v["sources"] else "No host has reported.")
    return "Status needs a look. "+" ".join(a["text"]+"." for a in v["alerts"][:3])
def backup(c):
    sources = monitor.view(c)["sources"]
    if not sources: return "Backup age is unknown. No host has reported."
    say = lambda b: "off" if b["status"]=="off" else "unknown" if b["age_hours"] is None else f"{b['age_hours']:.0f} hours old"+("" if b["status"]=="healthy" else f", marked {b['status']}")
    return " ".join(f"{s['id']}: backup {say(s['backup'])}." for s in sources)
def progress(c):
    counts = dict(c.execute("SELECT status,count(*) FROM tasks GROUP BY status"))
    return "No tasks yet." if not counts else "Tasks: "+", ".join(f"{n} {s}" for s,n in sorted(counts.items()))+"."

def act(c,actor,cmd):
    """Returns (done, reply). Anything refused raises, and nothing is recorded as done."""
    i = cmd.intent
    if i=="status": return True,status(c)
    if i=="backup": return True,backup(c)
    if i=="progress": return True,progress(c)
    if i=="backlog":
        n = 1
        while c.execute("SELECT 1 FROM tasks WHERE id=?",(f"voice-{n}",)).fetchone(): n += 1
        c.execute("INSERT INTO tasks(id,title) VALUES(?,?)",(f"voice-{n}",cmd.detail))
        return True,f"Added to the backlog as voice-{n}."
    if i=="play":
        media = module("media")
        # Sample titles only. A real library and player are not connected.
        got = media.play(media.SamplePlayer(["Sample Film","Sample Episode"]),cmd.detail)
        return bool(got["playing"]),f"Simulated: playing {got['playing']}. No TV was contacted." if got["playing"] else f"I did not play that: {got['reason']}."
    device = core.device(c)
    home = lambda action,**more: apply_home(c,actor,core.Device(request_id="voice",revision=device["revision"],action=action,**more))
    if i in ("light-on","light-off"):
        home(i); return True,f"Lights {i.split('-')[1]}, simulated. No lamp changed."
    if i=="scene":
        home("light-off" if cmd.detail in DARK else "light-on"); return True,f"{cmd.detail.capitalize()} scene, simulated. No lamp changed."
    if i=="restart" and actor!="owner":
        mine = [a for a in controls.listing(c,actor) if (a["action"],a["target"],a["revision"])==("restart","desktop",device["revision"])]
        approved = next((a for a in mine if a["status"]=="approved"),None)
        if not approved:
            if device["state"]!="running": fail(409,"Restart needs a current reading that Windows is running")
            if any(a["status"]=="waiting" for a in mine): return False,"Still waiting for your approval in the portal."
            controls.request(c,actor,"restart","desktop",device["revision"])
            return False,"Approve the restart in the portal, then ask me again."
        home("restart",approval=approved["id"])
    else: home(i)
    return True,f"Asked the desktop to {i.replace('shutdown','shut down')}, simulated. I will not call it done until a reading confirms it."

@router.post("")
def voice(req:Heard,authorization:str|None=Header(None)):
    intent,detail = understand(req.heard)
    if intent in ("unknown","refused"):
        with store(False) as c: actor = authenticate(c,authorization,"read")
        return dict(intent=intent,done=False,source=req.source,
                    reply="I don't do that by voice." if intent=="refused" else "I didn't understand that.")
    if intent in ("status","backup","progress"):   # Nothing changes, so nothing is written.
        with store(False) as c:
            authenticate(c,authorization,"read")
            done,reply = act(c,None,Command(request_id="voice",source=req.source,intent=intent))
        return dict(intent=intent,done=done,source=req.source,reply=reply)
    if intent=="backlog" and screen.secret(detail): fail(422,screen.MESSAGE)
    digest = lambda text: hashlib.sha256(text.encode()).hexdigest()
    # The record holds a fingerprint of the words, so a reused ID with other words is still refused.
    cmd = Command(request_id="voice."+digest(req.request_id),source=req.source,intent=intent,detail=digest(detail) if detail else "")
    spoken = cmd.model_copy(update=dict(detail=detail))
    def op(c,actor):
        if intent in ("shutdown","sleep") and actor!="owner": fail(403,"Use the portal to shut down or sleep the desktop")
        done,reply = act(c,actor,spoken)
        return dict(intent=intent,done=done,source=cmd.source,reply=reply)
    scope = SCOPE.get(intent,"read")
    # Owner-only intents are refused inside, so a scoped microphone gets a spoken reason.
    return mutate(authorization,"home" if scope=="owner" else scope,"voice",cmd,op)
