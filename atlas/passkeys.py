"""Sign in with Face ID or Windows Hello. SIGN-01.

Off unless ATLAS_PASSKEYS is on and the private address is set. A device is added with a short code from the owner.
Signing in gives the page a key of its own, with the owner's rights, that ends by itself.
Only public keys and hashes are stored.
"""
import secrets
from threading import Lock
from typing import Any
from fastapi import APIRouter, Header
from pydantic import Field
import core
from core import Request, Strict, digest, fail, mutate, note, store
from settings import setting

router = APIRouter(prefix="/v1/passkeys")
CODE_LIFE,CODE_TRIES = 600,5
CHALLENGE_LIFE,CHALLENGES = 300,200
SESSION_LIFE = 12*3600
SLACK = 60      # a clock may be corrected a little. An end further away than its life means that it was set back
LETTERS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"      # none that looks like another
NO_CODE = "This code is wrong, used or too old. Make a new one"
NAME_TAKEN = "Another device has this name"
NO_SIGN_IN = "This passkey was not accepted"

_lock = Lock()
_challenges = {}      # challenge: (what it is for, when it ends). In memory, so a restart ends them all.

def tables(c):
    c.execute("CREATE TABLE IF NOT EXISTS passkeys(id TEXT PRIMARY KEY, name TEXT NOT NULL, key TEXT NOT NULL, count INTEGER NOT NULL, added REAL NOT NULL, used REAL, removed INTEGER NOT NULL DEFAULT 0)")
    c.execute("CREATE TABLE IF NOT EXISTS passkey_code(id INTEGER PRIMARY KEY CHECK(id=1), code TEXT NOT NULL, expires REAL NOT NULL, wrong INTEGER NOT NULL DEFAULT 0)")
    c.execute("CREATE TABLE IF NOT EXISTS passkey_sessions(token TEXT PRIMARY KEY, passkey TEXT NOT NULL, expires REAL NOT NULL)")
    # This runs at each start, and the switch only changes with a start. Off ends what was open, also once it is on again.
    # Only where there is something to end: a needless DELETE needs room on the disk, and Atlas must start on a full one.
    if not site():
        for t in ("passkey_sessions","passkey_code"):
            if c.execute(f"SELECT 1 FROM {t} LIMIT 1").fetchone(): c.execute(f"DELETE FROM {t}")

def site():
    """The one address a passkey belongs to, or nothing when the feature is off."""
    return setting("TS_HOST").lower() if setting("PASSKEYS").lower()=="on" else ""
def enabled():
    return site() or fail(404,"Passkeys are off")
def device(c,raw):
    """The device behind a signed-in page, or None. core.authenticate asks this for every key that is not the owner's."""
    if not site(): return None
    at = core.now()
    row = c.execute("SELECT p.name FROM passkey_sessions s JOIN passkeys p ON p.id=s.passkey WHERE s.token=? AND s.expires>? AND s.expires<=? AND p.removed=0",(digest(raw),at,at+SESSION_LIFE+SLACK)).fetchone()
    return row and row[0]

def challenge(kind):
    value,at = secrets.token_bytes(32),core.now()
    with _lock:
        for old in [k for k,(_,ends) in _challenges.items() if ends<=at]: del _challenges[old]
        while len(_challenges)>=CHALLENGES: del _challenges[next(iter(_challenges))]
        _challenges[value] = kind,at+CHALLENGE_LIFE
    return value
def answered(credential,kind):
    """The challenge this answer names, taken so that it works once. The library then checks the signature over it."""
    from webauthn.helpers import parse_client_data_json, base64url_to_bytes
    try: value = parse_client_data_json(base64url_to_bytes(credential["response"]["clientDataJSON"])).challenge
    except Exception: return None
    with _lock: found = _challenges.pop(value,None)
    return value if found and found[0]==kind and found[1]>core.now() else None
def options(made):
    import json
    from webauthn import options_to_json
    return json.loads(options_to_json(made))

class Code(Strict):
    code:str=Field(min_length=1,max_length=40)
class Answer(Strict):
    credential:dict[str,Any]
class Named(Code):
    name:str=Field(min_length=1,max_length=40,pattern=r'^[A-Za-z0-9 _.-]+$')
class NewDevice(Named):
    credential:dict[str,Any]

def good_code(c,given):
    """Whether this is the open code. A wrong try is counted, so the caller must let the transaction finish."""
    row = c.execute("SELECT code,expires,wrong FROM passkey_code WHERE id=1").fetchone()
    if not row or not core.now()<row[1]<=core.now()+CODE_LIFE+SLACK or row[2]>=CODE_TRIES: return False
    if secrets.compare_digest(row[0],digest("".join(x for x in given.upper() if x in LETTERS))): return True
    c.execute("UPDATE passkey_code SET wrong=wrong+1 WHERE id=1")
    return False

@router.get("/ready")
def ready():
    return {"on":bool(site())}

@router.get("")
def listed(authorization:str|None=Header(None)):
    enabled()
    with store(False) as c:
        core.authenticate(c,authorization,"owner")
        return [dict(id=digest(i)[:16],name=n,added=a,used=u) for i,n,a,u in c.execute("SELECT id,name,added,used FROM passkeys WHERE removed=0 ORDER BY added")]

@router.post("/code")
def new_code(req:Request,authorization:str|None=Header(None)):
    # Not written in the request record, like a new key in core.issue. A repeat makes a new code and ends this one.
    enabled()
    with store() as c, core.acting(core.authenticate(c,authorization,"owner")):
        code = "".join(secrets.choice(LETTERS) for _ in range(10))
        c.execute("INSERT OR REPLACE INTO passkey_code(id,code,expires,wrong) VALUES(1,?,?,0)",(digest(code),core.now()+CODE_LIFE))
        note(c,"owner","passkey code",{"minutes":CODE_LIFE//60})
        return {"code":code[:5]+"-"+code[5:],"minutes":CODE_LIFE//60}

@router.post("/add/start")
def add_start(req:Named):
    from webauthn import generate_registration_options
    from webauthn.helpers import base64url_to_bytes
    from webauthn.helpers.structs import AuthenticatorSelectionCriteria, PublicKeyCredentialDescriptor, ResidentKeyRequirement, UserVerificationRequirement
    host = enabled()
    with store() as c:
        good = good_code(c,req.code)
        known = c.execute("SELECT id,name FROM passkeys WHERE removed=0").fetchall()
    if not good: fail(401,NO_CODE)
    if req.name in [n for _,n in known]: fail(409,NAME_TAKEN)      # said before the device makes a passkey for nothing
    return options(generate_registration_options(rp_id=host,rp_name="Atlas",user_id=b"atlas-owner",user_name="Owner",challenge=challenge("add"),
        authenticator_selection=AuthenticatorSelectionCriteria(resident_key=ResidentKeyRequirement.REQUIRED,user_verification=UserVerificationRequirement.REQUIRED),
        exclude_credentials=[PublicKeyCredentialDescriptor(id=base64url_to_bytes(i)) for i,_ in known]))

@router.post("/add/finish")
def add_finish(req:NewDevice):
    from webauthn import verify_registration_response
    from webauthn.helpers import bytes_to_base64url
    host = enabled()
    asked = answered(req.credential,"add")
    made = None
    if asked:
        try: made = verify_registration_response(credential=req.credential,expected_challenge=asked,expected_rp_id=host,expected_origin="https://"+host,require_user_verification=True)
        except Exception: pass      # whatever is wrong with it, it is refused without saying what
    if not made: fail(401,"This device could not be added. Try again")
    with store() as c:
        good = good_code(c,req.code)
        if good:
            c.execute("DELETE FROM passkey_code")
            id = bytes_to_base64url(made.credential_id)
            if c.execute("SELECT 1 FROM passkeys WHERE id=?",(id,)).fetchone(): fail(409,"This device was added before")
            if c.execute("SELECT 1 FROM passkeys WHERE name=? AND removed=0",(req.name,)).fetchone(): fail(409,NAME_TAKEN)
            c.execute("INSERT INTO passkeys(id,name,key,count,added) VALUES(?,?,?,?,?)",(id,req.name,bytes_to_base64url(made.credential_public_key),made.sign_count,core.now()))
            note(c,"owner","passkey added",{"device":req.name})
    if not good: fail(401,NO_CODE)
    return {"name":req.name}

@router.post("/sign-in/start")
def sign_in_start():
    from webauthn import generate_authentication_options
    from webauthn.helpers.structs import UserVerificationRequirement
    return options(generate_authentication_options(rp_id=enabled(),challenge=challenge("sign in"),user_verification=UserVerificationRequirement.REQUIRED))

@router.post("/sign-in/finish")
def sign_in_finish(req:Answer):
    from webauthn import verify_authentication_response
    from webauthn.helpers import base64url_to_bytes
    host = enabled()
    asked = answered(req.credential,"sign in")
    if not asked: fail(401,NO_SIGN_IN)
    with store() as c:
        row = c.execute("SELECT id,name,key,count FROM passkeys WHERE id=? AND removed=0",(str(req.credential.get("id")),)).fetchone()
        if not row: fail(401,NO_SIGN_IN)
        try: seen = verify_authentication_response(credential=req.credential,expected_challenge=asked,expected_rp_id=host,expected_origin="https://"+host,
                credential_public_key=base64url_to_bytes(row[2]),credential_current_sign_count=row[3],require_user_verification=True)
        except Exception: seen = None
        if not seen: fail(401,NO_SIGN_IN)
        token,at = secrets.token_urlsafe(32),core.now()
        c.execute("DELETE FROM passkey_sessions WHERE expires<=?",(at,))
        c.execute("INSERT INTO passkey_sessions VALUES(?,?,?)",(digest(token),row[0],at+SESSION_LIFE))
        c.execute("UPDATE passkeys SET count=?,used=? WHERE id=?",(seen.new_sign_count,at,row[0]))
        note(c,"owner","passkey sign-in",{"device":row[1]})
        return {"token":token,"name":row[1],"hours":SESSION_LIFE//3600}

@router.post("/sign-out")
def sign_out(authorization:str|None=Header(None)):
    """End this page's own sign-in. The owner key and limited sign-ins are left alone."""
    enabled()
    with store() as c:
        core.authenticate(c,authorization,"owner")
        return {"ended":bool(c.execute("DELETE FROM passkey_sessions WHERE token=?",(digest(authorization[7:]),)).rowcount)}

@router.post("/{id}/remove")
def remove(id:str,req:Request,authorization:str|None=Header(None)):
    enabled()
    def op(c,actor):
        row = next((r for r in c.execute("SELECT id,name FROM passkeys WHERE removed=0") if digest(r[0])[:16]==id),None) or fail(404,"No such device")
        c.execute("UPDATE passkeys SET removed=1 WHERE id=?",(row[0],))
        c.execute("DELETE FROM passkey_sessions WHERE passkey=?",(row[0],))
        c.execute("DELETE FROM passkey_code")      # the removed device may have made it
        return {"name":row[1],"removed":True}
    return mutate(authorization,"owner",f"passkey-remove:{id}",req,op)
