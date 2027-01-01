"""Who said what to whom: the messages between Cole, Atlas and the agents, worked out from attempts and reviews.

Agents never talk directly, so what Atlas stored is the whole conversation. Nothing is copied and nothing is guessed.
"""
from fastapi import APIRouter, Header, Query
import core, crew
from core import acting, authenticate, fail, store

router = APIRouter(prefix="/v1/crew")
OWNER,ATLAS,OTHER = "@cole","@atlas","@reviewer"      # no agent can have these names
NAMES = {OWNER:"Cole",ATLAS:"Atlas",OTHER:"Reviewer without an agent"}
PAGE = 100
RESULT = dict(passed="result",failed="failed",paused="paused",interrupted="interrupted")

def messages(c,since):
    """Every message after a time, oldest first."""
    found = []
    def say(at,order,sender,to,kind,task,title,number,text,provider=None):
        if at is not None and at>=since: found.append((at,task,number,order,dict(id=f"{task}/{number}/{kind}",at_epoch=at,sender=sender,receiver=to,kind=kind,task=task,title=title,attempt=number,provider=provider,text=text)))
    rows = c.execute("""SELECT a.task,t.title,a.number,a.agent,a.provider,a.outcome,a.evidence,a.recorded_at,a.duration_ms,r.verdict,r.evidence,r.epoch,r.agent,
        t.status,t.accepted_at,b.text,b.at,(SELECT max(number) FROM attempts WHERE task=a.task) FROM attempts a JOIN tasks t ON t.id=a.task
        LEFT JOIN task_reviews r ON r.task=a.task AND r.number=a.number LEFT JOIN task_returns b ON b.task=a.task AND b.number=a.number
        WHERE a.agent IS NOT NULL AND (a.recorded_at>=? OR r.epoch>=? OR b.at>=? OR t.accepted_at>=? OR a.recorded_at+coalesce(a.duration_ms,0)/1000.0>=?)""",(since,)*5)
    for task,title,n,agent,provider,outcome,said,began,took,verdict,why,reviewed,checker,status,accepted,words,returned,last in rows:
        checker = checker or OTHER
        say(began,0,ATLAS,agent,"job",task,title,n,title if n==1 else f"{title} (try {n})",provider)
        if outcome in RESULT: say(None if None in (began,took) else began+took/1000,1,agent,checker if verdict else ATLAS,RESULT[outcome],task,title,n,said,provider)
        if verdict: say(reviewed,2,checker,agent if verdict=="changes" else OWNER,verdict,task,title,n,why)
        if words: say(returned,3,OWNER,agent,"changes",task,title,n,words)      # sent back (LINE-02). A review that asked for changes leaves nothing to send back, so the two never meet
        if status=="accepted" and n==last: say(accepted,3,OWNER,agent,"accepted",task,title,n,"Accepted")
    found.sort(key=lambda m:m[:4])
    return [m[4] for m in found]
def since(days): return core.now()-days*86400

@router.get("/map")
def show(days:int=Query(7,ge=1,le=366),authorization:str|None=Header(None)):
    with store(False) as c, acting(authenticate(c,authorization,"read")) as actor:
        said,links = messages(c,since(days)),{}
        for m in said:
            pair = tuple(sorted((m["sender"],m["receiver"])))
            count,_ = links.get(pair,(0,0)); links[pair] = count+1,m["at_epoch"]
        nodes = [dict(id=id,name=NAMES[id],kind="owner" if id==OWNER else "atlas" if id==ATLAS else "other",agent=None) for id in (OWNER,ATLAS,OTHER) if id!=OTHER or any(OTHER in p for p in links)]
        nodes += [dict(id=a["id"],name=a["name"],kind="agent",agent=a) for a in crew.view(c)]
        return dict(simulated=True,days=days,topics=crew.topics(c,actor),nodes=nodes,links=[dict(between=list(p),messages=n,last_at_epoch=at) for p,(n,at) in sorted(links.items(),key=lambda x:-x[1][1])])
@router.get("/messages")
def between(one:str=Query(max_length=64),other:str=Query(max_length=64),days:int=Query(7,ge=1,le=366),skip:int=Query(0,ge=0,le=1_000_000),authorization:str|None=Header(None)):
    with store(False) as c, acting(authenticate(c,authorization,"read")):
        known = {*NAMES,*(a["id"] for a in crew.members(c))}
        if one not in known or other not in known: fail(404,"No such agent")
        said = [m for m in reversed(messages(c,since(days))) if {m["sender"],m["receiver"]}=={one,other}]
        return dict(simulated=True,days=days,total=len(said),messages=said[skip:skip+PAGE],more=len(said)>skip+PAGE)
