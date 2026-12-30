"""A pretend OpenAI on loopback for the chat's tests: sign-in, keys, models and streamed answers. Nothing real is called."""
import base64, hashlib, json, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

KEY,FOREIGN = (rsa.generate_private_key(65537,2048) for _ in range(2))
def said(*pieces,usage=True):
    """The events of a complete answer."""
    return [dict(type="response.output_text.delta",delta=p) for p in pieces]+[dict(type="response.completed",response=dict(usage=dict(input_tokens=7,output_tokens=3)) if usage else {})]

class OpenAI(ThreadingHTTPServer):
    daemon_threads = True
    def __init__(self,now=time.time):
        super().__init__(("127.0.0.1",0),Handler)
        self.url,self.now = f"http://127.0.0.1:{self.server_port}",now
        self.asked,self.forms,self.revoked,self.codes = [],[],[],{}
        self.answers,self.n,self.valid,self.refresh = [],0,None,None
        self.claims,self.signer,self.scope,self.token_status,self.revoke_status,self.issued = {},KEY,None,200,200,"app_test"
        self.token_error,self.during = {"error":"invalid_grant"},lambda:None      # during runs while a token or sign-out request waits
        self.go = threading.Event(); self.go.set()      # cleared, an answer waits after its first event
        threading.Thread(target=self.serve_forever,args=(.02,),daemon=True).start()
    def approve(self,address):
        """What the owner's yes in the browser does. Gives the parameters that come back."""
        q = {k:v[0] for k,v in parse_qs(urlsplit(address).query).items()}; code = f"code-{len(self.codes)}"
        self.codes[code] = q
        new = q["client_id"]=="dynamic_agent_client"
        return dict(code=code,state=q["state"],scope=q["scope"],**({"client_id":self.issued} if new else {}))
    def keys(self,client,nonce=None,scope=""):
        self.n += 1; self.valid,self.refresh = f"access-{self.n}",f"refresh-{self.n}"
        at = int(self.now())
        claims = {**dict(iss=self.url,aud=client,sub="person-1",email="someone@example.com",iat=at,exp=at+3600),**({"nonce":nonce} if nonce else {}),**self.claims}
        return dict(access_token=self.valid,refresh_token=self.refresh,expires_in=3600,scope=scope if self.scope is None else self.scope,
            id_token=jwt.encode(claims,self.signer,"RS256",headers={"kid":"k1"}))

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def reply(self,status,data):
        body = json.dumps(data).encode()
        self.send_response(status); self.send_header("Content-Type","application/json"); self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body)
    def signed(self): return self.headers.get("Authorization")=="Bearer "+str(self.server.valid)
    def do_GET(self):
        s = self.server
        if self.path=="/.well-known/jwks.json": self.reply(200,{"keys":[{**json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(KEY.public_key())),"kid":"k1","use":"sig"}]})
        elif self.path=="/.well-known/openid-configuration": self.reply(200,{"revocation_endpoint":s.url+"/revoke"})
        elif self.path=="/v1/models":
            if not self.signed(): return self.reply(401,{"error":{"code":"invalid_user"}})
            self.reply(200,{"models":[dict(slug="gpt-test",display_name="Test model",visibility="list"),dict(slug="hidden",visibility="hide"),dict(slug="gpt-small",display_name="Small test model",visibility="list")]})
        else: self.reply(404,{})
    def do_POST(self):
        s,body = self.server,self.rfile.read(int(self.headers["Content-Length"]))
        if self.path=="/v1/responses": return self.answer(json.loads(body))
        form = {k:v[0] for k,v in parse_qs(body.decode()).items()}
        if self.path=="/revoke": s.during(); s.revoked.append(form); return self.reply(s.revoke_status,{})
        s.forms.append(form)
        s.during()
        if s.token_status!=200: return self.reply(s.token_status,s.token_error)
        if form["grant_type"]=="refresh_token":
            if form["refresh_token"]!=s.refresh: return self.reply(400,{"error":"invalid_grant"})
            time.sleep(.05)
            return self.reply(200,s.keys(form["client_id"]))
        q = s.codes.pop(form["code"],None)
        proof = base64.urlsafe_b64encode(hashlib.sha256(form["code_verifier"].encode()).digest()).decode().rstrip("=")
        if not q or proof!=q["code_challenge"] or form["redirect_uri"]!=q["redirect_uri"]: return self.reply(400,{"error":"invalid_grant"})
        self.reply(200,s.keys(form["client_id"],q["nonce"],q["scope"]))
    def answer(self,body):
        s = self.server; s.asked.append(body)
        if not self.signed(): return self.reply(401,{"error":{"code":"invalid_user"}})
        what = s.answers.pop(0) if s.answers else said("Pretend answer ",f"{len(s.asked)}")
        if isinstance(what,tuple): return self.reply(*what)
        self.send_response(200); self.send_header("Content-Type","text/event-stream"); self.end_headers()
        try:
            for n,event in enumerate(what):
                self.wfile.write(f"event: {event['type']}\ndata: {json.dumps(event,ensure_ascii=False)}\n\n".encode()); self.wfile.flush()
                if n==0: s.go.wait(20)
        except OSError: pass
