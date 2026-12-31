"""SIGN-01. A device made of software signs like a real one, so each refusal can be tried by changing one thing."""
import base64, hashlib, json, os, unittest
from unittest.mock import patch
import cbor2
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient
from api_case import ApiCase
import app, passkeys, recovery, storage

HOST = "atlas.example.ts.net"
def b64(raw): return base64.urlsafe_b64encode(raw).decode().rstrip("=")

class Device:
    """Answers as a phone or Windows Hello does."""
    def __init__(self,site=HOST):
        self.key,self.id,self.site,self.count = ec.generate_private_key(ec.SECP256R1()),os.urandom(16),site,0
    def about(self,flags): return hashlib.sha256(self.site.encode()).digest()+bytes([flags])+self.count.to_bytes(4,"big")
    def client(self,kind,challenge,origin): return json.dumps(dict(type=kind,challenge=challenge,origin=origin,crossOrigin=False)).encode()
    def create(self,o,origin="https://"+HOST,verified=True):
        n = self.key.public_key().public_numbers()
        cose = cbor2.dumps({1:2,3:-7,-1:1,-2:n.x.to_bytes(32,"big"),-3:n.y.to_bytes(32,"big")})
        data = self.about(0x45 if verified else 0x41)+bytes(16)+len(self.id).to_bytes(2,"big")+self.id+cose
        return dict(id=b64(self.id),rawId=b64(self.id),type="public-key",response=dict(clientDataJSON=b64(self.client("webauthn.create",o["challenge"],origin)),
            attestationObject=b64(cbor2.dumps(dict(fmt="none",attStmt={},authData=data)))))
    def get(self,o,origin="https://"+HOST,verified=True,kind="webauthn.get"):
        data,client = self.about(5 if verified else 1),self.client(kind,o["challenge"],origin)
        return dict(id=b64(self.id),rawId=b64(self.id),type="public-key",response=dict(clientDataJSON=b64(client),authenticatorData=b64(data),
            signature=b64(self.key.sign(data+hashlib.sha256(client).digest(),ec.ECDSA(hashes.SHA256()))),userHandle=None))

class Passkeys(ApiCase):
    def setUp(self):
        super().setUp()
        p = patch.dict(os.environ,ATLAS_TS_HOST=HOST,ATLAS_PASSKEYS="on"); p.start(); self.addCleanup(p.stop)
        passkeys._challenges.clear()
        self.http = TestClient(app.app,base_url="https://"+HOST)
    def open(self,path,expected=200,/,**body):
        if path=="add/start": body.setdefault("name","New")
        r = self.http.post("/v1/passkeys/"+path,json=body)
        self.assertEqual(r.status_code,expected,r.text)
        return r.json()
    def code(self): return self.ok("owner","passkeys/code")["code"]
    def add(self,name="Phone",device=None):
        device,code = device or Device(),self.code()
        self.open("add/finish",code=code,name=name,credential=device.create(self.open("add/start",code=code)))
        return device
    def enter(self,device,who="phone"):
        self.tokens[who] = self.open("sign-in/finish",credential=device.get(self.open("sign-in/start")))["token"]
        return who

    def test_a_device_is_added_and_signs_in_as_the_owner(self):
        start = self.open("add/start",code=self.code())
        self.assertEqual(("required","required",HOST),(start["authenticatorSelection"]["userVerification"],start["authenticatorSelection"]["residentKey"],start["rp"]["id"]))
        d = self.add()
        self.assertEqual("required",self.open("sign-in/start")["userVerification"])
        self.assertIn("owner",self.get(self.enter(d),"overview")["identity"]["scopes"])
        self.assertEqual(["Phone"],[x["name"] for x in self.get("phone","passkeys")])
        self.assertEqual([b64(d.id)],[x["id"] for x in self.open("add/start",code=self.code())["excludeCredentials"]])

    def test_a_forged_sign_in_is_refused(self):
        d = self.add()
        def refused(credential): self.assertEqual(passkeys.NO_SIGN_IN,self.open("sign-in/finish",401,credential=credential)["detail"])
        start = lambda: self.open("sign-in/start")
        refused(d.get(start(),origin="https://evil.example"))
        refused(d.get(start(),origin="http://"+HOST))
        refused(d.get(start(),verified=False))
        refused(d.get(start(),kind="webauthn.create"))
        refused(d.get(dict(challenge=b64(os.urandom(32)))))                    # never given out
        refused(d.get(self.open("add/start",code=self.code())))                # given out to add a device
        refused(Device().get(start()))                                         # not known here
        other = Device(); other.id = d.id; refused(other.get(start()))         # the right name with another key
        away = Device("evil.example"); away.key,away.id = d.key,d.id; refused(away.get(start()))
        good = d.get(start()); good["response"]["signature"] = b64(bytes(70)); refused(good)
        old = start(); self.clock += passkeys.CHALLENGE_LIFE; refused(d.get(old))
        used = d.get(start()); self.open("sign-in/finish",credential=used); refused(used)
        for odd in ({},{"response":None},{"response":{"clientDataJSON":"!"}},{"id":[],"response":{"clientDataJSON":b64(b"{}")}}): refused(odd)
        self.assertEqual(1,self.sql("SELECT count(*) FROM passkey_sessions")[0][0])

    def test_a_counter_that_goes_back_is_refused(self):
        d = Device(); d.count = 5; self.add(device=d)
        d.count = 6; self.enter(d)
        self.open("sign-in/finish",401,credential=d.get(self.open("sign-in/start")))

    def test_a_forged_device_is_not_added(self):
        for how in (dict(origin="https://evil.example"),dict(verified=False)):
            code = self.code()
            self.open("add/finish",401,code=code,name="X",credential=Device().create(self.open("add/start",code=code),**how))
        code = self.code(); self.open("add/start",code=code)
        self.open("add/finish",401,code=code,name="X",credential=Device().create(self.open("sign-in/start")))
        self.open("add/finish",401,code=code,name="X",credential=Device("evil.example").create(self.open("add/start",code=code)))
        self.assertEqual([],self.sql("SELECT * FROM passkeys"))

    def test_a_code_works_once_and_not_for_long(self):
        code = self.code(); o = self.open("add/start",code=code.lower().replace("-"," "))
        self.open("add/finish",code=code,name="Phone",credential=Device().create(o))
        self.open("add/start",401,code=code)
        first = self.code(); second = self.code()
        self.open("add/start",401,code=first)
        late = self.open("add/start",code=second); self.clock += passkeys.CODE_LIFE-1
        self.open("add/start",code=second); self.clock += 1
        self.open("add/start",401,code=second)
        self.open("add/finish",401,code=second,name="Y",credential=Device().create(late))
        self.assertEqual(1,self.sql("SELECT count(*) FROM passkeys")[0][0])
    def test_the_code_still_has_to_be_right_when_the_device_answers(self):
        o = self.open("add/start",code=self.code()); d = Device()
        self.open("add/finish",401,code="AAAAA-AAAAA",name="X",credential=d.create(o))
        self.assertEqual([],self.sql("SELECT * FROM passkeys"))
    def test_five_wrong_tries_end_a_code(self):
        code = self.code()
        for _ in range(4): self.open("add/start",401,code="AAAAA-AAAAA")
        self.open("add/start",code=code)
        self.open("add/start",401,code="AAAAA-AAAAA")
        self.open("add/start",401,code=code)
    def test_two_devices_cannot_share_a_name_and_the_code_survives_that(self):
        self.add(); code = self.code()
        self.assertEqual(passkeys.NAME_TAKEN,self.open("add/start",409,code=code,name="Phone")["detail"])
        self.open("add/start",422,code=code,name="<b>")
        self.open("add/finish",409,code=code,name="Phone",credential=Device().create(self.open("add/start",code=code)))
        self.open("add/finish",code=code,name="PC",credential=Device().create(self.open("add/start",code=code)))

    def test_a_sign_in_ends(self):
        d = self.add(); who = self.enter(d)
        self.assertTrue(self.ok_no_id(who)["ended"]); self.get(who,"overview",401)
        self.enter(d); self.clock += passkeys.SESSION_LIFE-1; self.get(who,"overview"); self.clock += 1; self.get(who,"overview",401)
    def ok_no_id(self,who): return self.http.post("/v1/passkeys/sign-out",headers={"Authorization":"Bearer "+self.tokens[who]}).json()
    def test_a_removed_device_is_locked_out_and_others_are_not(self):
        d,pc = self.add(),self.add("PC"); self.enter(d); self.enter(pc,"pc")
        id = next(x["id"] for x in self.get("pc","passkeys") if x["name"]=="Phone")
        self.ok("pc",f"passkeys/{id}/remove")
        self.get("phone","overview",401); self.get("pc","overview")
        self.open("sign-in/finish",401,credential=d.get(self.open("sign-in/start")))
        self.assertIn("No such device",self.refused(404,"pc",f"passkeys/{id}/remove"))
    def test_removing_a_device_ends_the_code_it_may_have_made(self):
        self.enter(self.add()); self.add("PC")
        code = self.ok("phone","passkeys/code")["code"]; o = self.open("add/start",code=code)
        id = next(x["id"] for x in self.get("owner","passkeys") if x["name"]=="Phone")
        self.ok("owner",f"passkeys/{id}/remove")
        self.open("add/start",401,code=code); self.open("add/finish",401,code=code,name="X",credential=Device().create(o))
    def test_a_clock_set_back_does_not_lengthen_a_sign_in(self):
        self.enter(self.add()); code = self.code(); self.clock -= 30
        self.get("phone","overview"); self.open("add/start",code=code); self.clock -= 30*86400
        self.get("phone","overview",401); self.open("add/start",401,code=code)
    def test_off_and_on_again_does_not_revive_anything(self):
        d = self.add(); self.enter(d); code = self.code()
        def restart(): storage._initialized = None; self.get("owner","overview")
        restart(); self.get("phone","overview")                                # an ordinary restart keeps a page signed in
        with patch.dict(os.environ,ATLAS_PASSKEYS=""): restart()
        restart(); self.get("phone","overview",401); self.open("add/start",401,code=code)
        self.get(self.enter(d),"overview")                                     # the device itself is still known
    def test_signing_out_with_the_owner_key_ends_nothing(self):
        self.enter(self.add())
        self.assertFalse(self.ok_no_id("owner")["ended"]); self.get("phone","overview"); self.get("owner","overview")
    def test_a_restored_copy_knows_no_device(self):
        d = self.add(); self.enter(d); self.code()
        recovery.check(self.path,self.path+".copy"); os.environ["ATLAS_DB"] = self.path+".copy"
        self.get("phone","overview",401)
        self.open("sign-in/finish",401,credential=d.get(self.open("sign-in/start")))
        self.assertEqual([],self.get("owner","passkeys"))

    def test_switched_off_everything_is_as_before(self):
        self.enter(self.add()); self.scoped("agent","read")
        for off in (dict(ATLAS_PASSKEYS=""),dict(ATLAS_PASSKEYS="1"),dict(ATLAS_TS_HOST="")):
            with patch.dict(os.environ,off):
                self.http = TestClient(app.app,base_url="http://localhost")
                self.assertEqual({"on":False},self.http.get("/v1/passkeys/ready").json())
                self.open("sign-in/start",404); self.open("add/start",404,code="x")
                self.open("sign-in/finish",404,credential={}); self.open("add/finish",404,code="x",name="x",credential={})
                self.refused(404,"owner","passkeys/code"); self.get("owner","passkeys",404); self.refused(404,"owner","passkeys/x/remove")
                self.get("phone","overview",401); self.get("agent","overview"); self.get("owner","overview")
    def test_only_the_owner_makes_codes_and_removes_devices(self):
        self.add(); self.scoped("agent","read","task","memory","home","worker","report")
        self.refused(403,"agent","passkeys/code"); self.get("agent","passkeys",403); self.refused(403,"agent","passkeys/x/remove")
        self.open("code",401,request_id="x")
    def test_waiting_challenges_do_not_pile_up(self):
        with patch.object(passkeys,"CHALLENGES",3):
            for _ in range(5): self.open("sign-in/start")
        self.assertEqual(3,len(passkeys._challenges))
        self.clock += passkeys.CHALLENGE_LIFE; self.open("sign-in/start")
        self.assertEqual(1,len(passkeys._challenges))
    def test_no_secret_is_recorded(self):
        code = self.code(); o = self.open("add/start",code=code); d = Device()
        self.open("add/finish",code=code,name="Phone",credential=d.create(o)); s = self.open("sign-in/start")
        token = self.open("sign-in/finish",credential=d.get(s))["token"]; last = self.code()
        kept = str([self.sql(f'SELECT * FROM "{t}"') for t, in self.sql("SELECT name FROM sqlite_master WHERE type='table'")])
        for secret in (code,code.replace("-",""),last,last.replace("-",""),token,o["challenge"],s["challenge"]): self.assertNotIn(secret,kept)
        self.assertIn("passkey sign-in",kept); self.assertIn("passkey added",kept)

if __name__=="__main__": unittest.main()
