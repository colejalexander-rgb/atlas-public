"""The owner's ChatGPT plan, by OpenAI's Sign in with ChatGPT for local apps. CHAT-01.

https://developers.openai.com/siwc/token-sharing-open-source, as read on 30 December 2026.
The sign-in lives in a file of its own beside the database, so no backup, log or answer carries it.
"""
import base64, hashlib, json, logging, os, re, secrets, uuid
from pathlib import Path
from threading import Lock, RLock
from urllib.parse import urlencode
import httpx, jwt
import core
from settings import database

AUTH,API = "https://auth.openai.com","https://api.openai.com/v1"
NEW_APP = "dynamic_agent_client"      # until OpenAI gives this installation a client id of its own
BACK = "/v1/chat/chatgpt/callback"
NEEDED = "chatgpt.tokens.use.direct"
SCOPES = "openid profile email offline_access resource.invoke "+NEEDED
WAITING,WAIT = 5,600                  # sign-ins begun and not finished, and the seconds each may take
EARLY = 300                           # renew this many seconds before the key ends
SLACK = 5                             # seconds OpenAI's clock and this one may differ
LONGEST = 200_000                     # characters in one answer
LINE = 8<<20                          # bytes in one event
SHORT = 15                            # seconds a call may take that is not an answer
SIGN_IN = "Sign in with ChatGPT again"
AWAY = "OpenAI did not answer. Try again later"
# These say who pays or who may use the plan. Atlas stops instead of guessing.
USED_UP = "subscription_sharing_usage_limit_exceeded"
PAUSES = {USED_UP:("quota","The ChatGPT allowance for Atlas is used up. ChatGPT's settings show it under Usage"),
          "user_not_eligible":("billing","OpenAI says this account cannot be used here")}
BUSY = {"subscription_sharing_usage_unavailable","subscription_sharing_user_unavailable"}

# _lock is held for a moment, for the file and _waiting. _renewing is held while OpenAI renews a key, so nothing that
# holds the database may wait for it.
_lock,_renewing = RLock(),Lock()
_outs = 0          # how often the owner signed out. A sign-in begun before the last time keeps nothing
_waiting = {}      # state: what this sign-in was begun with. In memory, so a restart ends them all.

class Problem(Exception):
    """Why ChatGPT gave no answer. kind: again (the owner may try again), sign-in, quota or billing (both pause it)."""
    def __init__(self,kind,text): super().__init__(text); self.kind,self.text = kind,text

# The address OpenAI sends the browser back to holds a code that works once. Keep it out of the server's log.
logging.getLogger("uvicorn.access").addFilter(lambda record:BACK not in record.getMessage())

def client(kind=httpx.Client,seconds=SHORT):
    # No proxy or key from the environment, and no redirect that could carry a key elsewhere.
    return kind(trust_env=False,follow_redirects=False,timeout=httpx.Timeout(seconds,connect=10))
def file(): return Path(database()).with_name("chatgpt.json")
def load():
    # A file is replaced whole, so reading needs no lock. A damaged one means that the owner signs in again.
    try: data = json.loads(file().read_text("utf-8"))
    except (FileNotFoundError,ValueError): return {}
    if not isinstance(data,dict): return {}
    if not all(isinstance(data.get(k),str) for k in ("host","client","sub","access","refresh")) or not isinstance(data.get("ends"),(int,float)): return ended(data)
    return data
def save(data):
    new = file().with_name(f"chatgpt.{secrets.token_hex(8)}.new")
    try:
        with os.fdopen(os.open(new,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"w",encoding="utf-8") as f:
            json.dump(data,f); f.flush(); os.fsync(f.fileno())
        os.replace(new,file())
    finally: new.unlink(missing_ok=True)
def account():
    """Who is signed in, or None. No key."""
    data = load()
    return dict(name=data.get("email") or "ChatGPT account",since=data.get("since")) if data.get("refresh") else None

def begin(port,other=False):
    """The address where the owner signs in. other forgets which account was used before."""
    with _lock:
        data = load()
        if not data.get("host"): data = {**data,"host":"urn:uuid:"+str(uuid.uuid4())}; save(data)
        known = None if other else data.get("client")
        state,nonce,verifier = (secrets.token_urlsafe(32) for _ in range(3))
        back = f"http://127.0.0.1:{port}{BACK}"
        at = core.now()
        for old in [s for s,w in _waiting.items() if w["ends"]<=at]: del _waiting[old]
        while len(_waiting)>=WAITING: del _waiting[next(iter(_waiting))]
        _waiting[state] = dict(host=data["host"],nonce=nonce,verifier=verifier,client=known,sub=data.get("sub") if known else None,back=back,ends=at+WAIT)
    asked = dict(client_id=known or NEW_APP,ext_agent_host_id=data["host"],response_type="code",redirect_uri=back,scope=SCOPES,resource=API,state=state,nonce=nonce,
        code_challenge_method="S256",code_challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("="))
    if not known: asked["agent_name_hint"] = "Atlas"
    elif data.get("id_token"): asked["id_token_hint"] = data["id_token"]
    return AUTH+"/api/accounts/authorize?"+urlencode(asked)

def given(http,**form):
    """What the key service answers to a form: the status and the data."""
    try: r = http.post(AUTH+"/api/accounts/oauth/token",data=form); got = r.json()
    except (httpx.HTTPError,ValueError): raise Problem("again",AWAY)
    if not isinstance(got,dict): raise Problem("again",AWAY)
    return r.status_code,got
def revoke(http,data):
    """End a sign-in at OpenAI. Whether it was confirmed."""
    try:
        where = http.get(AUTH+"/.well-known/openid-configuration").json()["revocation_endpoint"]
        return where.startswith(AUTH+"/") and http.post(where,data=dict(token=data["refresh"],token_type_hint="refresh_token",client_id=data["client"])).status_code==200
    except (httpx.HTTPError,ValueError,KeyError,TypeError,AttributeError): return False
def open_ends(more):
    """Count the ends that OpenAI has not confirmed. In the file, so that a later answer or a restart does not forget one."""
    with _lock: data = load(); n = max(0,unsure(data)+more); save({**{k:v for k,v in data.items() if k!="open"},**({"open":n} if n else {})})
def unsure(data): return data["open"] if type(data.get("open")) is int else 0
def drop(http,data):
    """End what OpenAI gave after the owner had signed out."""
    open_ends(1); sure = revoke(http,data)
    if sure: open_ends(-1)
    raise Problem("sign-in","You signed out meanwhile. Nothing was kept"+("" if sure else ". OpenAI did not confirm the end, so also remove Atlas in ChatGPT's settings"))
def person(http,token,client_id,nonce):
    """The account in an identity from OpenAI, once its signature, sender, reader, age and nonce are right."""
    try:
        keys = http.get(AUTH+"/.well-known/jwks.json"); keys.raise_for_status(); keys = jwt.PyJWKSet.from_dict(keys.json())
    except (httpx.HTTPError,ValueError,jwt.PyJWTError): raise Problem("again",AWAY)
    try:
        key = next(k for k in keys.keys if k.key_id==jwt.get_unverified_header(token).get("kid") and k.key_type=="RSA" and k.public_key_use in (None,"sig") and k.key.key_size>=2048)
        # Times are compared below with Atlas's own clock.
        said = jwt.decode(token,key.key,algorithms=["RS256"],audience=client_id,issuer=AUTH,
            options={"require":["exp","iat","sub","aud","iss"],"verify_exp":False,"verify_iat":False,"verify_nbf":False})
        at = core.now()
        fine = said["exp"]+SLACK>at and said["iat"]-SLACK<=at and secrets.compare_digest(str(said.get("nonce")),nonce) and said.get("azp",client_id)==client_id
    except (jwt.PyJWTError,StopIteration,TypeError,ValueError): fine = False
    if not fine or not isinstance(said["sub"],str) or not said["sub"]: raise Problem("sign-in","OpenAI's answer could not be verified. Nothing was kept")
    return said
def finish(state=None,code=None,scope=None,client_id=None,error=None):
    """Turn what the browser brought back into a sign-in. Each state works once."""
    with _lock: asked,outs = _waiting.pop(state or "",None),_outs
    if not asked or asked["ends"]<=core.now(): raise Problem("sign-in","This sign-in is used or too old. Begin again in Atlas")
    if error or not code: raise Problem("sign-in","The sign-in was not completed")
    mine = client_id or asked["client"]
    if not mine or mine==NEW_APP or not re.fullmatch(r"[\x21-\x7e]{1,300}",mine) or asked["client"] not in (None,mine): raise Problem("sign-in","OpenAI's answer does not belong to this Atlas")
    with client() as http:
        status,got = given(http,grant_type="authorization_code",client_id=mine,code=code,code_verifier=asked["verifier"],redirect_uri=asked["back"],resource=API)
        if status!=200 or not all(isinstance(got.get(k),str) and got[k] for k in ("access_token","refresh_token","id_token")): raise Problem("sign-in","OpenAI refused this sign-in. Begin again in Atlas")
        said = person(http,got["id_token"],mine,asked["nonce"])
        if asked["sub"] not in (None,said["sub"]): raise Problem("sign-in","This is another ChatGPT account. Choose Use another account in Atlas first")
        if NEEDED not in str(got.get("scope") or scope).split(): raise Problem("sign-in","ChatGPT did not allow Atlas to use the plan")
        new = dict(host=asked["host"],client=mine,sub=said["sub"],email=str(said.get("email") or "")[:200],since=core.now(),**kept(got))
        # A sign-in it takes the place of is left to run out: ending that one could end this one too, as both are one client.
        with _lock:
            if outs==_outs: return save(new)
        drop(http,new)
def kept(got,before={}):
    lasts = got.get("expires_in")
    return dict(access=got["access_token"],refresh=got.get("refresh_token") or before["refresh"],id_token=got.get("id_token") or before.get("id_token"),
        ends=core.now()+(lasts if isinstance(lasts,(int,float)) and 0<lasts<=86400 else 3600))

def key(refused=None):
    """A key that works now. refused is one OpenAI turned down, so it is renewed whatever its age."""
    def good(data): return data["access"]!=refused and data["ends"]-EARLY>core.now()
    def held():
        data = load()
        if not data.get("refresh"): raise Problem("sign-in",SIGN_IN)
        return data
    if good(data := held()): return data["access"]
    # One at a time: each renewal ends the one before it, and two at once would end the sign-in.
    with _renewing:
        data = held()
        if good(data): return data["access"]
        with client() as http:
            status,got = given(http,grant_type="refresh_token",client_id=data["client"],refresh_token=data["refresh"],resource=API)
            if status!=200:
                why = problem(status,code_of(got))
                if status not in (400,401) or why.kind in ("quota","billing"): raise why
                if replace(data,ended(data)): raise Problem("sign-in",SIGN_IN)
                return held()["access"]
            if not isinstance(got.get("access_token"),str): raise Problem("again",AWAY)
            new = {**data,**kept(got,data)}
            if replace(data,new): return new["access"]
            if not load().get("refresh"): drop(http,new)
        return held()["access"]
def replace(old,new):
    """Save new if old is still what is held. Not if the owner signed out or in again while OpenAI was answering."""
    with _lock:
        same = load().get("refresh")==old["refresh"]
        if same: save(new)
    return same
def ended(data): return {k:data[k] for k in ("host","client","sub") if isinstance(data.get(k),str)}|({"open":n} if (n := unsure(data)) else {})
def forget():
    """Sign out here, at once. Gives what is needed to end it at OpenAI too."""
    global _outs
    with _lock:
        data = load(); _outs += 1; _waiting.clear(); save(ended(data))
        if data.get("refresh"): open_ends(1)
    return data
def end(data):
    """End at OpenAI what forget gave. Whether it confirmed that nothing of it is left."""
    if data.get("refresh"):
        with client() as http:
            if revoke(http,data): open_ends(-1)
    with _renewing: return not unsure(load())      # a renewal under way ends its own new key first

def problem(status,code):
    """What an error from OpenAI means here. Its own words are not repeated, as they may hold account details."""
    code = code.lower() if isinstance(code,str) and re.fullmatch("[A-Za-z0-9_]{1,80}",code) else ""
    if code in PAUSES: return Problem(*PAUSES[code])
    if code in BUSY: return Problem("again","ChatGPT is not available right now. Try again later")
    if status in (402,403,429) or re.search("billing|credit|quota|payment|limit_exceeded|eligible",code):
        return Problem("billing","OpenAI refused, and it may be about the plan or payment"+(f" ({code})" if code else ""))
    if status>=500 or status==408: return Problem("again","ChatGPT is not available right now. Try again later")
    if status==401 or code=="invalid_user": return Problem("sign-in",SIGN_IN)
    return Problem("again","ChatGPT could not answer this"+(f" ({code})" if code else ""))
def code_of(data):
    error = data.get("error") if isinstance(data,dict) else None
    return error.get("code") or error.get("type") if isinstance(error,dict) else error

def models():
    """What this account may use, in OpenAI's order."""
    used = key()
    try:
        with client() as http:
            for again in (True,False):
                r = http.get(API+"/models",headers={"Authorization":"Bearer "+used})
                if r.status_code!=401 or not again: break
                used = key(used)
        data = r.json()
    except (httpx.HTTPError,ValueError): raise Problem("again",AWAY)
    if r.status_code!=200: raise problem(r.status_code,code_of(data))
    listed = data.get("models") if isinstance(data,dict) else None
    return [dict(id=m["slug"],name=str(m.get("display_name") or m["slug"])[:80]) for m in listed or []
            if isinstance(m,dict) and m.get("visibility")=="list" and isinstance(m.get("slug"),str)]

async def events(r):
    """What a stream says, one event at a time. Only a line feed ends a line: JSON may hold other separators as they are."""
    rest = b""
    async for more in r.aiter_bytes():
        *lines,rest = (rest+more).split(b"\n")
        if len(rest)>LINE: raise Problem("again","The answer could not be read")
        for line in lines:
            said = line[5:].strip() if line.startswith(b"data:") else b""
            if said in (b"",b"[DONE]"): continue
            try: event = json.loads(said)
            except ValueError: event = None
            # Skipping it could lose a piece of the answer without a word.
            if not isinstance(event,dict): raise Problem("again","The answer could not be read")
            yield event
async def answer(model,about,messages,still):
    """still is asked right before anything is sent, and raises if it may not be.
    Yields each piece of text, then the tokens used as a dict once OpenAI says the answer is complete. Else raises Problem."""
    import asyncio
    body = dict(model=model,instructions=about,input=messages,store=False,stream=True)
    used,length = await asyncio.to_thread(key),0
    try:
        async with client(httpx.AsyncClient,120) as http:
            for again in (True,False):
                still()
                async with http.stream("POST",API+"/responses",json=body,headers={"Authorization":"Bearer "+used}) as r:
                    # Refused before it began, so asking once more with a new key repeats nothing.
                    if r.status_code==401 and again: used = await asyncio.to_thread(key,used); continue
                    if r.status_code!=200:
                        try: data = json.loads(await r.aread())
                        except ValueError: data = None
                        raise problem(r.status_code,code_of(data))
                    async for event in events(r):
                        kind,whole = event.get("type"),event.get("response") if isinstance(event.get("response"),dict) else {}
                        if kind=="response.output_text.delta" and isinstance(event.get("delta"),str):
                            length += len(event["delta"])
                            if length>LONGEST: raise Problem("again","The answer was too long for Atlas")
                            yield event["delta"]
                        elif kind=="response.completed":
                            yield whole.get("usage") if isinstance(whole.get("usage"),dict) else {}
                            return
                        elif kind=="response.failed": raise problem(200,code_of(whole))
                        elif kind=="response.incomplete": raise Problem("again","ChatGPT stopped before the answer was complete")
                        elif kind=="error": raise problem(200,event.get("code") or code_of(event))
                raise Problem("again","The connection ended before the answer was complete")
    except httpx.HTTPError: raise Problem("again","The connection ended before the answer was complete" if length else AWAY)
