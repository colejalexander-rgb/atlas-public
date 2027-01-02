"""Alerts on the owner's iPhone, through Apple's push service and nothing else. ALERT-01.

alerts.py decides what is worth telling and writes it down as a notice. This sends new notices to the phones the owner added.
The words are encrypted for one phone (RFC 8291), so Apple carries them without being able to read them, and signed (RFC 8292).
The keys and the phones live in push.json beside the database, as the bank access does. No backup, log or answer carries it,
so a restored copy or a second Atlas knows no phone and sends nothing.
"""
import asyncio, base64, copy, hashlib, json, logging, os, re, secrets, sys, threading
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlsplit
import httpx, jwt
from fastapi import APIRouter, Header
from fastapi.responses import JSONResponse
from pydantic import Field
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
import core, sections
from core import Strict, authenticate, fail, note, store
from settings import database, setting

router = APIRouter()
APPLE = ".push.apple.com"        # the only place a message goes
CONTACT = "mailto:atlas@example.com"      # Apple wants one. It names neither the owner nor the private address
LOOK = 20                        # seconds between two looks for a new notice
WAITS = (60,300,900,3600)        # seconds until the next try, the last one again and again
OLDEST = 6*3600                  # a notice older than this is no longer sent, which also ends the tries
KEEP = 86400                     # seconds Apple may hold a message for a phone that is off
SECONDS = 10                     # one message may take this long in all
SIGNED,RENEW = 12*3600,6*3600    # how long a signature counts, and when a new one is made. Apple wants at most one an hour
MOST = 5                         # phones
REMEMBERED = 200                 # how many sent notices are remembered, which is as many as alerts.py keeps
LINES,WIDTH = 6,120              # what a lock screen shows. Longer would not fit Apple's limit of 4 KB either
# What is kept of one phone. load() drops an entry that lacks one of these, so a field added later needs a default there.
FIELDS = {"id","endpoint","p256dh","auth","added","last","tried","tries","next","last_good","trouble"}
TRANSPORT = None                 # tests put a pretend Apple here
# At INFO these write each address, and a phone's address is a secret.
for name in ("httpx","httpcore"): logging.getLogger(name).setLevel(logging.WARNING)

_lock = threading.RLock()        # held while push.json is read or changed, never while Apple is asked
_unsaved = None                  # (file, what it should hold) when the disk refused it, so that nothing is sent twice
_signed = {}                     # (public key, Apple's address): (when, signature)

class Trouble(Exception): pass

def iso(t): return datetime.fromtimestamp(t,timezone.utc).isoformat()
def b64(data): return base64.urlsafe_b64encode(data).rstrip(b"=").decode()
def unb64(text): return base64.b64decode(text+"="*(-len(text)%4),altchars=b"-_",validate=True)

def file(): return Path(database()).with_name("push.json")
def whole(d):
    """Whether one phone's entry can be used. A damaged one is left out, so that it holds up no other phone."""
    return isinstance(d,dict) and FIELDS<=d.keys() and isinstance(d["last"],list) and len(d["last"])==2 and all(isinstance(x,(int,float)) and abs(x)<2**53 for x in (*d["last"],d["tries"],d["next"])) and isinstance(d["trouble"],(dict,type(None))) \
        and (d["tried"] is None or isinstance(d["tried"],list) and len(d["tried"])==2 and all(isinstance(x,(int,float)) for x in d["tried"]))
def load():
    """What is held. A damaged file or key means that the owner turns alerts on again."""
    with _lock:
        if _unsaved and _unsaved[0]==file(): return copy.deepcopy(_unsaved[1])
        try: data = json.loads(file().read_text("utf-8"))
        except (FileNotFoundError,ValueError): data = None
        data = data if isinstance(data,dict) else {}
        if data.get("key"):
            try: private(data)
            except (ValueError,TypeError,AttributeError): data = {}      # no phone would take a message signed with another key
        held = lambda name: data[name] if isinstance(data.get(name),list) else []
        return {**data,"devices":[d for d in held("devices") if whole(d)],"gone":[g for g in held("gone") if isinstance(g,dict) and {"id","at"}<=g.keys()],
            "sent":[s for s in held("sent") if isinstance(s,list) and len(s)==3 and all(isinstance(x,(int,float)) for x in s)]}
def save(data):
    global _unsaved
    with _lock:
        new = file().with_name(f"push.{secrets.token_hex(8)}.new")
        try:
            with os.fdopen(os.open(new,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"w",encoding="utf-8") as f:
                json.dump(data,f); f.flush(); os.fsync(f.fileno())
            os.replace(new,file())
        finally: new.unlink(missing_ok=True)
        _unsaved = None
def keep(data):
    """Save how far the sending came. On a full disk remember it, or the same message would go out again and again.
    Only a stop of Atlas between sending and saving can repeat one. A repeated alert is better than a lost one."""
    global _unsaved
    try: save(data)
    except OSError as e: _unsaved = (file(),data); print("Alert state not saved:",type(e).__name__,file=sys.stderr)

def private(data):
    """Atlas's own key, which tells Apple that each message comes from the same sender."""
    return serialization.load_pem_private_key(data["key"].encode(),None)
def point(key): return key.public_key().public_bytes(serialization.Encoding.X962,serialization.PublicFormat.UncompressedPoint)
def public():
    """The public half, which the page needs to turn alerts on. The pair is made at the first use."""
    with _lock:
        data = load()
        if not data.get("key"):
            data["key"] = ec.generate_private_key(ec.SECP256R1()).private_bytes(serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,serialization.NoEncryption()).decode()
            save(data)
        return b64(point(private(data)))

def address(text):
    """The parts of an https address at Apple's push service. Anything else is None."""
    if not isinstance(text,str) or not re.fullmatch(r"[\x21-\x5b\x5d-\x7e]{1,2000}",text): return None      # printable, and no backslash
    try: url = urlsplit(text); port = url.port
    except ValueError: return None
    good = url.scheme=="https" and "@" not in url.netloc and port in (None,443) and re.fullmatch(r"([a-z0-9-]+\.)*[a-z0-9-]+"+re.escape(APPLE),url.hostname or "")
    return url if good else None
def home():
    """The page a message opens. Only the phone can read it."""
    host = setting("TS_HOST").lower()
    return f"https://{host}/" if host else None

def derive(salt,secret,info,length): return HKDF(hashes.SHA256(),length,salt,info).derive(secret)
def encrypt(text,phone,auth,own=None,salt=None):
    """RFC 8291: one record that only this phone can open. own and salt are new each time, and given only to check the RFC's example."""
    own,salt = own or ec.generate_private_key(ec.SECP256R1()),salt or os.urandom(16)
    shared = own.exchange(ec.ECDH(),ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(),phone))
    secret = derive(auth,shared,b"WebPush: info\0"+phone+point(own),32)
    key,nonce = derive(salt,secret,b"Content-Encoding: aes128gcm\0",16),derive(salt,secret,b"Content-Encoding: nonce\0",12)
    return salt+(4096).to_bytes(4,"big")+bytes([65])+point(own)+AESGCM(key).encrypt(nonce,text+b"\2",None)
def signature(key,host):
    """RFC 8292: who sends this, to which service, and until when it counts."""
    own,at = b64(point(key)),core.now()
    with _lock:
        made,token = _signed.get((own,host),(0,None))
        if not token or not made<=at<made+RENEW:      # also after the clock was put right
            token = jwt.encode(dict(aud="https://"+host,exp=int(at+SIGNED),sub=CONTACT),key,algorithm="ES256")
            _signed[own,host] = (at,token)
    return f"vapid t={token}, k={own}"

def name(endpoint):
    """A phone's id. The phone can work it out itself, and nobody can work the address out from it."""
    return hashlib.sha256(endpoint.encode()).hexdigest()[:16]
def add(endpoint,p256dh,auth,instead=None):
    """Turn alerts on for a phone. Nothing from before is sent. Returns its id. instead is the id the same phone had before."""
    if not home(): raise Trouble("Atlas has no private https address, so a phone cannot open it")
    if not address(endpoint): raise Trouble("Alerts go through Apple only, so this works on an iPhone or iPad")
    try:
        phone,secret = unb64(p256dh),unb64(auth)
        if len(phone)!=65 or len(secret)!=16: raise ValueError
        ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(),phone)
    except ValueError: raise Trouble("The phone gave no usable key. Try again") from None
    with store(False) as c: last = c.execute("SELECT id,at FROM notices ORDER BY id DESC LIMIT 1").fetchone() or (0,core.now()-.001)
    with _lock:
        data = load(); id = name(endpoint)
        if instead!=id: data["devices"] = [d for d in data["devices"] if d["id"]!=instead]
        if not data.get("key"): raise Trouble("Atlas's own key has changed. Reload the page and try again")
        same = next((d for d in data["devices"] if d["id"]==id),None)
        if same: same.update(p256dh=p256dh,auth=auth,trouble=None)
        else:
            if len(data["devices"])>=MOST: raise Trouble(f"Atlas sends to {MOST} phones at most. Turn one off first")
            data["devices"].append(dict(id=id,endpoint=endpoint,p256dh=p256dh,auth=auth,added=iso(core.now()),
                last=list(last),tried=None,tries=0,next=0,last_good=None,trouble=None))
        save({**data,"gone":[]})      # whoever turns alerts on has seen that a phone was taken off
    return id
def remove(id):
    """Turn alerts off for a phone. False if there is none by this id."""
    with _lock:
        data = load(); left = [d for d in data["devices"] if d["id"]!=id]
        if len(left)==len(data["devices"]): return False
        save({**data,"devices":left}); return True
def status():
    """What the page may show: no address and no key. waiting says that a notice will be tried again."""
    data,at = load(),core.now()
    return dict(devices=[{**{k:d[k] for k in ("id","added","last_good","trouble")},"waiting":bool(d["tried"]) and at-d["tried"][1]<=OLDEST} for d in data["devices"]],gone=data["gone"])
# The page asks these two with every overview. That has to answer also when push.json cannot be read, and then nothing is sent either.
def on():
    """Whether alerts go to a phone at all."""
    try: return bool(home() and load()["devices"])
    except OSError: return False
def sent():
    """To how many phones each notice went, by its number and time. A number alone may mean another one after a restore."""
    try: return {(id,at):n for id,at,n in load()["sent"]}
    except OSError: return {}

def since(c,last):
    """The notices after the last one dealt with, oldest first."""
    id,at = last
    row,first = c.execute("SELECT at FROM notices WHERE id=?",(id,)).fetchone(),c.execute("SELECT min(id) FROM notices").fetchone()[0]
    # That notice is still there, or it was so long ago that newer ones replaced it. If neither is true, there was none yet, or
    # this is another database, put back from a backup, where the numbers mean something else. Then only the time counts.
    known = row[0]==at if row else id>0 and (first or 0)>id
    return c.execute(f"SELECT id,at,kind,lines FROM notices WHERE {'id>?' if known else 'at>?'} ORDER BY id",(id if known else at,)).fetchall()
def message(notices):
    """Several notices as one. Problems ring and come first. What is over arrives silently."""
    lines = lambda *kinds: [" ".join("".join(x if x.isprintable() else " " for x in str(l)).split()) for n in notices if n[2] in kinds for l in json.loads(n[3])]
    bad,good,left,mine = lines("problem"),lines("recovery"),lines("unchecked"),lines("needs")
    title = "a problem" if len(bad)==1 else f"{len(bad)} problems" if bad else "waiting for you" if mine else "news" if good and left else "over" if good else "no longer checked"
    all = bad+mine+good+left
    text = [l if len(l)<=WIDTH else l[:WIDTH-1]+"…" for l in (all if len(all)<=LINES else all[:LINES-1])]
    if len(all)>LINES: text.append(f"and {len(all)-LINES+1} more")
    return pack("Atlas: "+title,"\n".join(text),silent=not (bad or mine))
def pack(title,body,silent):
    """What Safari shows by itself, without a script on the phone."""
    return json.dumps(dict(web_push=8030,notification=dict(title=title,body=body,navigate=home(),silent=silent)),ensure_ascii=False).encode("utf-8","replace")

def after(c):
    """What to send now: for each phone whose turn it is, the message and the notices in it, the newest last."""
    at,work = core.now(),[]
    devices = load()["devices"] if home() else []
    real = sections.teller(c) if devices else None
    for d in devices:
        # What was told about a sample computer or service is shown on the page at most. A phone rings for real ones only.
        new = [(id,when,kind,json.dumps(told)) for id,when,kind,lines in since(c,d["last"]) if at-when<=OLDEST and (told:=real(json.loads(lines)))]
        if not new: continue
        last = [new[-1][0],new[-1][1]]
        # A notice not tried yet goes at once. Otherwise the wait counts, unless the clock was put back meanwhile.
        if last==d["tried"] and 0<d["next"]-at<=WAITS[-1]: continue
        work.append((d,message(new),[[n[0],n[1]] for n in new]))
    return work

async def post(url,headers,body):
    # No proxy from the environment, and no redirect that could carry the message elsewhere.
    async with httpx.AsyncClient(trust_env=False,follow_redirects=False,timeout=SECONDS,transport=TRANSPORT) as http:
        async with http.stream("POST",url,headers={**headers,"Accept-Encoding":"identity"},content=body) as r:
            got = bytearray()
            if r.is_success: return r.status_code,None,b""      # Apple has it, whatever becomes of the rest of the answer
            # Only words for the owner are in it, so one that comes packed all the same is left unread.
            if r.headers.get("content-encoding","identity")=="identity":
                async for part in r.aiter_raw():
                    got += part
                    if len(got)>4096: break
            return r.status_code,r.headers.get("date"),bytes(got[:4096])
def reason(code,date,body):
    """Why Apple refused, in words. Apple's own text is only compared, never repeated."""
    try: said = json.loads(body).get("reason")
    except (ValueError,AttributeError): said = None
    if said=="VapidPkHashMismatch": return "Atlas's key has changed since alerts were turned on. Turn them off and on again"
    if said=="BadJwtToken":
        try: off = abs(parsedate_to_datetime(date).timestamp()-core.now())
        except (TypeError,ValueError): off = 0
        wrong = f"{round(off/60)} minutes" if off<7200 else f"{round(off/3600)} hours"
        if off>600: return f"Apple refused the message because this computer's clock is wrong by about {wrong}. Set the clock"
        return "Apple refused Atlas's signature. Check this computer's clock"
    if code==429: return "Apple is receiving too many messages from Atlas"
    if code>=500: return f"Apple's push service has a problem of its own ({code})"
    return f"Apple refused the message ({code})"
async def send(key,device,text):
    """Give Apple one message. Returns None when it was taken, "gone" when Apple no longer knows the phone, else why not."""
    url = address(device["endpoint"])      # looked at again, in case the file was changed
    if not url: return "The phone's address is not one of Apple's. Turn alerts off and on again"
    try:
        body = encrypt(text,unb64(device["p256dh"]),unb64(device["auth"]))
        headers = {"Authorization":signature(key,url.hostname),"Content-Encoding":"aes128gcm","Content-Type":"application/octet-stream","TTL":str(KEEP),"Urgency":"high"}
        to = f"https://{url.hostname}{url.path}"+(f"?{url.query}" if url.query else "")
        code,date,answer = await asyncio.wait_for(post(to,headers,body),SECONDS)
    except (TimeoutError,httpx.TimeoutException): return "Apple took too long to answer"
    except (httpx.HTTPError,OSError): return "Apple could not be reached"
    except Exception as e: print("Alert not sent:",type(e).__name__,file=sys.stderr); return "Atlas could not send the message"
    return None if 200<=code<300 else "gone" if code in (404,410) else reason(code,date,answer)
def settle(id,why,notices=()):
    """Write down how it went. notices are those in the message, the newest last, and none for a test."""
    last = notices[-1] if notices else None
    with _lock:
        data,at = load(),core.now()
        d = next((d for d in data["devices"] if d["id"]==id),None)
        if not d: return      # turned off meanwhile
        if why=="gone":
            data["devices"].remove(d)
            data["gone"] = [*data["gone"],dict(id=id,at=iso(at))][-MOST:]
        elif why is None:
            d.update(last_good=iso(at),trouble=None,next=0)
            if last:
                d.update(last=last,tried=None,tries=0)
                count = {(i,t):n for i,t,n in data["sent"]}
                for i,t in notices: count[i,t] = count.get((i,t),0)+1
                data["sent"] = [[i,t,n] for (i,t),n in count.items()][-REMEMBERED:]
        else:
            d["trouble"] = dict(since=(d["trouble"] or {}).get("since") or iso(at),why=why)
            if last:
                tries = d["tries"] if d["tried"]==last else 0
                d.update(tried=last,tries=tries+1,next=at+WAITS[min(tries,len(WAITS)-1)])
        keep(data)
def deliver(work):
    """Send to all phones at the same time, so that none waits for another. Only for a thread: it waits."""
    key = private(load())
    async def one(d,text,notices):
        try: settle(d["id"],await send(key,d,text),notices)
        except Exception as e: print("Alert not settled:",type(e).__name__,file=sys.stderr)      # an error here must not end the others
    async def every(): await asyncio.gather(*(one(*w) for w in work))
    asyncio.run(every())
def trial(id):
    """Send a test message now. Returns None when Apple took it, "gone", or why not. Raises KeyError for an unknown id."""
    d = next((d for d in load()["devices"] if d["id"]==id),None)
    if not d: raise KeyError(id)
    if not home(): return "Atlas has no private https address, so nothing is sent"
    why = asyncio.run(send(private(load()),d,pack("Atlas: test","Alerts work on this phone.",silent=False)))
    settle(id,why)
    return why

def tick():
    # No file, no phone: a restored copy or a second Atlas stops here.
    if not file().is_file() or not load()["devices"]: return
    with _lock:
        if _unsaved: keep(load())
    with store(False) as c: work = after(c)      # the database is not held while Apple is asked
    if work: deliver(work)
async def forever():
    import needs_me
    while True:
        await asyncio.sleep(LOOK)
        try: await asyncio.to_thread(needs_me.tick)      # before the sending, so that what it finds goes out at once
        except Exception as error: print("Needs me failed:",type(error).__name__,file=sys.stderr)
        try: await asyncio.to_thread(tick)
        except Exception as error: print("Alert sending failed:",type(error).__name__,file=sys.stderr)

def owner(authorization):
    with store(False) as c: authenticate(c,authorization,"owner")
def noted(action):
    with store() as c: note(c,"owner",action,{})
def full(): fail(503,"Atlas cannot read or write its list of phones on its disk, so nothing was changed")
class Nothing(Strict):
    request_id:str|None=Field(default=None,max_length=96)      # a page may send one with every change. Nothing here needs it
class Phone(Nothing):
    endpoint:str=Field(min_length=1,max_length=2000)
    p256dh:str=Field(min_length=1,max_length=200)
    auth:str=Field(min_length=1,max_length=100)
    instead:str|None=Field(default=None,max_length=64)
class Which(Nothing):
    id:str=Field(min_length=1,max_length=64)

# These wait for the disk or for Apple, so they are plain functions, which the server runs in threads of their own.
@router.get("/v1/push")
def view(authorization:str|None=Header(None)):
    owner(authorization)
    if not home(): return dict(ready=False,key=None,most=MOST,**status())      # no phone can reach this Atlas
    try: key = public()
    except OSError: full()
    return dict(ready=True,key=key,most=MOST,**status())
@router.post("/v1/push/devices")
def turn_on(req:Phone,authorization:str|None=Header(None)):
    owner(authorization)
    try: id = add(req.endpoint,req.p256dh,req.auth,req.instead)
    except Trouble as e: fail(422,str(e))
    except OSError: full()
    noted("push:on")
    return dict(id=id)
@router.post("/v1/push/devices/{id}/remove")
def turn_off(id:str,req:Nothing,authorization:str|None=Header(None)):
    owner(authorization)
    try: known = remove(id)
    except OSError: full()
    if known: noted("push:off")
    return dict(id=id,removed=known)      # asked twice it is off just the same
@router.post("/v1/push/test")
def try_it(req:Which,authorization:str|None=Header(None)):
    owner(authorization)
    try: why = trial(req.id)
    except KeyError: fail(404,"Atlas does not send to this phone. Turn alerts on again")
    return dict(sent=why is None,why="Apple no longer knows this phone, so it was taken off. Turn alerts on again" if why=="gone" else why)
@router.get("/manifest.webmanifest")
def manifest():
    """What the phone needs to keep Atlas on the Home Screen as an app of its own. Only then may it ring."""
    return JSONResponse(dict(id="/",name="Atlas",short_name="Atlas",start_url="/",scope="/",display="standalone",background_color="#0b0d14",theme_color="#0b0d14"),media_type="application/manifest+json")
