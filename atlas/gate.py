"""The gateway: the one way out of an agent's sandbox, to one AI provider and nowhere else (GATE-01).

A sandbox has no network (box.py). A real AI program needs its provider, so for the time such a program runs, a second
container stands beside its sandbox: the gateway (gate.Dockerfile, gatekeeper.py). The two share one small folder with a socket
in it and nothing else. The program inside holds a placeholder in place of the sign-in. The gateway reads each request, lets
only the provider's own through, and puts the real sign-in on it on the way out. The sign-in goes to the gateway on its
input and is never in the sandbox, in a setting of either container, or in a log.

A gateway leads to a stand-in (fake_upstream.py), or, for a provider whose row names a network, to that provider itself (GATE-03).
The second needs what only the owner can put on a computer: a subscription's sign-in in its file, and that network.
"""
import json, os, re, subprocess, threading, time, uuid
from datetime import datetime
from dataclasses import dataclass, field
from pathlib import Path
from providers import Off
from settings import setting

MADE_UP = "made-up-"                           # how a sign-in for a stand-in begins, here and in gatekeeper.py
PLACEHOLDER = "atlas-gateway-placeholder"      # what a program in the sandbox holds in place of the sign-in
FOLDER,PORT = "/run/gate",3128                 # where the sandbox finds the socket and the certificate, and where gate_relay.py listens
STARTING = 120      # as in box.py
LEFT = 300                                     # seconds before a folder without a gateway counts as left behind
KEPT = 2000                                    # lines about requests that are kept for the log
LIMITS = ["--read-only","--cap-drop","ALL","--security-opt","no-new-privileges","--user","10002:10002","--memory","512m","--memory-swap","512m","--cpus","1",
    "--pids-limit","128","--ulimit","core=0","--tmpfs","/tmp:rw,noexec,nosuid,nodev,size=16m,mode=1777"]

@dataclass(frozen=True)
class Route:
    """Where one provider's program may send requests, and what it holds inside in place of the sign-in."""
    hosts:tuple          # each with its port, such as api.example.com:443
    allow:tuple          # (method, path), each exactly as it is sent
    inside:dict = field(default_factory=dict)      # settings for the program in the sandbox. Never the real sign-in
    most:int = 400       # requests one gateway lets through, so that a job gone wrong cannot use up the week
    reads:str|None = None      # how each request is read before it goes out (gatekeeper.READS). None: only its host, method and path count
    drops:str|None = None      # a pattern for the names of headers that are taken off each request
    out:str|None = None        # the Docker network by which a gateway to the real provider leaves. None: this provider is off, only a stand-in
    signs:str|None = None      # what a real sign-in for it looks like, whole. Anything else in the file is refused

# One row per provider. Adding a provider is a row here and its own supervised trial (ACTIVATION.md), not new machinery.
# Claude Code: a sign-in made with `claude setup-token` goes out as a bearer token, and model requests go to /v1/messages
# (code.claude.com/docs/en/network-config and /authentication, read 30 December 2026). Never tried with a real account.
# Its sign-in begins sk-ant-oat01-, and an ordinary paid key begins otherwise, so such a key in the file is refused. Other kinds of
# sign-in begin the same way, so this does not show who pays: how the owner made the sign-in does, and the account's usage page.
# Not /v1/messages/batches: one such request holds thousands and runs on after the sandbox is gone.
ROUTES = {"claude":Route(("api.anthropic.com:443",),(("POST","/v1/messages"),("POST","/v1/messages/count_tokens")),
    {"CLAUDE_CODE_OAUTH_TOKEN":PLACEHOLDER,"CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC":"1","DISABLE_AUTOUPDATER":"1"},reads="anthropic-messages",
    drops=r"anthropic-(?!version$|beta$|dangerous-direct-browser-access$).*",out="atlas-gate-out",signs=r"sk-ant-oat01-[A-Za-z0-9_-]{40,1000}")}      # so a request cannot name another workspace or another payer in a header. The third says what kind of client asks and names nobody

def quiet():
    """The environment for Docker's own program: what the person has, without Atlas's settings."""
    return {k:v for k,v in os.environ.items() if not k.startswith(("ATLAS_","RELAY_"))}
def docker(*args,seconds=STARTING):
    try: return subprocess.run(["docker",*args],capture_output=True,env=quiet(),timeout=seconds,stdin=subprocess.DEVNULL)
    except FileNotFoundError: raise Off("Docker is not installed here, so there is no gateway and nothing starts") from None
    except subprocess.TimeoutExpired: raise Off(f"Docker did not answer within {seconds:.0f} seconds") from None
def label(): return "atlas.gate="+setting("BOX_LABEL","agent")

def key(provider):
    """The sign-in for a provider: the only line of the file with the provider's name, in the folder that ATLAS_GATE_KEYS names.
    That folder is outside every repository, and folder and file belong to the person who runs the worker alone."""
    folder = setting("GATE_KEYS")
    if not folder: raise Off("Set ATLAS_GATE_KEYS to the folder that holds the sign-ins, so the gateway has one to use")
    if os.name!="posix": raise Off("The gateway keeps its sign-ins on Linux, where it can check who may read them")
    path = Path(folder).resolve()/provider
    try:
        if any((up/".git").exists() for up in path.parents): raise Off("The folder of sign-ins is inside a repository. Keep it outside every one")
        if path.is_symlink() or path.stat().st_mode&0o077 or path.parent.stat().st_mode&0o022 or {path.stat().st_uid,path.parent.stat().st_uid}!={os.getuid()}:
            raise Off(f"The sign-in for {provider} can be read or replaced by others on this computer. Make the file and its folder yours alone first")
        text = path.read_text(encoding="ascii").strip()
    except (OSError,ValueError): raise Off(f"There is no usable sign-in for {provider} in the folder that ATLAS_GATE_KEYS names") from None
    if not re.fullmatch(r"[\x21-\x7e]{8,8192}",text): raise Off(f"The sign-in for {provider} is empty, or has a space or more than one line")
    return text
SAID = dict(ready=bool,why=str,n=int,method=str,host=str,path=str,bytes=int,model=str,allowed=bool)      # what a gateway may say about a request
def plain(text):
    """Words for the job's log, which a program in the sandbox partly chooses: one line of ordinary characters."""
    return re.sub(r"[^ -~]","?",text)[:300]
def age(made):
    """Seconds since Docker made something, from the time as Docker writes it."""
    return time.time()-datetime.fromisoformat(re.sub(r"(\.\d{6})\d+",r"\1",made.strip()).replace("Z","+00:00")).timestamp()
def stand_in(said):
    """Check what a test says about its pretend provider: the Docker network it is on, its address there and its certificate."""
    if not (isinstance(said,dict) and set(said)=={"network","proxy","authority"} and all(isinstance(v,str) for v in said.values())
            and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}",said["network"]) and re.fullmatch(r"http://[a-z0-9.-]+:[0-9]{1,5}",said["proxy"]) and "BEGIN CERTIFICATE" in said["authority"]):
        raise Off("A stand-in is given as its network, its proxy address and its certificate")
    return said

class Gate:
    """with Gate(image, route, sign_in, stand_in) as g: Box(image, g). It lasts as long as its worker holds its input open.
    Without a stand-in it leads to the provider itself, where the provider's row allows that. models is a pattern for the only model that may be asked for (providers.asked)."""
    def __init__(self,image,route,sign_in,pretend=None,models=None):
        if not re.fullmatch(r"[a-z0-9][A-Za-z0-9._/:@-]{0,199}",image or ""): raise Off("That is not the name of a gateway image")
        if not isinstance(route,Route): raise Off("There is no route to that provider")
        # The switch, beside the one in providers.py: a row that names no network and no kind of sign-in leads only to a stand-in.
        # Naming them for a provider is a reviewed change and needs the owner's written yes.
        if pretend is not None:      # one that is named but empty or broken is refused below. It is never taken for none
            # A stand-in could be made to pass requests on, whatever its network. So it never gets a sign-in that a real provider would take.
            if not str(sign_in).startswith(MADE_UP): raise Off(f"A stand-in gets only a made-up sign-in, one that begins with {MADE_UP}. See ACTIVATION.md")
        elif not (route.out and route.signs): raise Off("This provider is switched off in this version, so its gateway only leads to a stand-in. See ACTIVATION.md")
        elif not re.fullmatch(route.signs,str(sign_in)):      # an ordinary paid key would be billed for every request, and the program inside could not tell
            raise Off("The sign-in in the gateway's file is not the kind a subscription gives, so nothing starts. An ordinary paid key is never used. See ACTIVATION.md")
        if held := [k for k,v in route.inside.items() if v==PLACEHOLDER and os.getenv(k)]: raise Off(f"{held[0]} is set where the worker runs. Remove it: a sign-in belongs in its file and nowhere else")
        if models is not None and not (route.reads and models): raise Off("Nothing reads which model this provider is asked for, so one cannot be enforced")
        self.models = models
        self.image,self.route,self.sign_in,self.pretend = image,route,sign_in,stand_in(pretend) if pretend is not None else None
        self.name,self.gone,self.said,self.p,self.ended,self.closing,self.ear = "atlas-gate-"+uuid.uuid4().hex,None,[],None,None,False,None
        self.ready = threading.Event()
    env = property(lambda self:{**self.route.inside,**{k:f"http://127.0.0.1:{PORT}" for k in ("HTTPS_PROXY","HTTP_PROXY","https_proxy","http_proxy")},"NO_PROXY":"","no_proxy":"",
        **{k:FOLDER+"/ca.pem" for k in ("NODE_EXTRA_CA_CERTS","SSL_CERT_FILE","REQUESTS_CA_BUNDLE","CURL_CA_BUNDLE")}})
    mount = property(lambda self:["-v",f"{self.name}:{FOLDER}:ro"])
    def __enter__(self):
        if docker("image","inspect",self.image).returncode: raise Off(f"The gateway {self.image} is missing or Docker is not running, so nothing starts. See atlas/gate.Dockerfile")
        # A stand-in belongs on a Docker network that leads nowhere else. That keeps a test from reaching outside by mistake. It is not what
        # keeps a sign-in from a real provider: a proxy on the computer itself could pass requests on. The made-up sign-in is.
        if self.pretend is not None and docker("network","inspect","--format","{{.Internal}}",self.pretend["network"]).stdout.decode().strip()!="true": raise Off("A stand-in must be on a Docker network that leads nowhere else (docker network create --internal), so nothing starts")
        # The way to the provider itself is a network that the owner made on this computer by hand. Atlas never makes it.
        if self.pretend is None and docker("network","inspect",self.route.out).returncode: raise Off(f"The network by which this gateway leaves is not on this computer, so nothing starts. Its owner makes it once: docker network create {self.route.out}. See ACTIVATION.md")
        self.sweep()
        if docker("volume","create","--label",label(),self.name).returncode: raise Off("The gateway's folder could not be made, so nothing starts")
        try:
            self.p = subprocess.Popen(["docker","run","-i","--rm","--pull","never","--log-driver","none","--name",self.name,"--label",label(),*LIMITS,
                "--network",self.pretend["network"] if self.pretend is not None else self.route.out,"-v",f"{self.name}:{FOLDER}",self.image],env=quiet(),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,start_new_session=True)
            first = dict(hosts=list(self.route.hosts),allow=[list(a) for a in self.route.allow],most=self.route.most,key=self.sign_in,**(dict(parent=self.pretend["proxy"],authority=self.pretend["authority"]) if self.pretend is not None else dict(signs=self.route.signs)),
                         **({"reads":self.route.reads} if self.route.reads else {}),**({"drops":self.route.drops} if self.route.drops else {}),**({"models":self.models} if self.models is not None else {}))
            self.ear = threading.Thread(target=self.listen,daemon=True); self.ear.start()
            self.p.stdin.write(json.dumps(first).encode()+b"\n"); self.p.stdin.flush()
            if not self.ready.wait(STARTING) or self.ended: raise Off("The gateway did not start, so nothing runs"+(f": {self.ended}" if self.ended else ""))
        except BaseException as e:
            self.close()
            if isinstance(e,OSError): raise Off("The gateway did not start, so nothing runs") from None
            raise
        return self
    def __exit__(self,*_): self.close()
    def listen(self):
        """Keep what the gateway says about each request. It never says the sign-in, and a line that held it would be dropped here."""
        for raw in self.p.stdout:
            try: line = json.loads(raw)
            except ValueError: continue
            if not isinstance(line,dict) or self.sign_in in raw.decode(errors="replace"): continue
            line = {k:plain(v) if isinstance(v,str) else v for k,v in line.items() if k in SAID and isinstance(v,SAID[k])}      # a program chooses some of these words
            if "ready" in line:
                if not line["ready"]: self.ended = str(line.get("why"))[:200]
                self.ready.set()
            elif "n" in line and len(self.said)<KEPT: self.said.append(line)
        if not self.closing: self.ended = self.ended or "it stopped"
        self.ready.set()
    def sweep(self):
        """Remove what an earlier gateway of this computer left behind: one that never ran or has ended, and folders without a gateway.
        What another worker has just made is left alone."""
        old = lambda made:age(made)>LEFT
        for name in docker("ps","-a","--filter","label="+label(),"--filter","status=created","--filter","status=exited","--format","{{.Names}}").stdout.decode().split():
            try:
                if old(docker("inspect","--format","{{.Created}}",name).stdout.decode()): docker("rm","-f",name)
            except ValueError: continue
        live = docker("ps","-a","--filter","label="+label(),"--format","{{.Names}}").stdout.decode().split()
        for name in docker("volume","ls","-q","--filter","label="+label()).stdout.decode().split():
            try:
                if name not in live and old(docker("volume","inspect","--format","{{.CreatedAt}}",name).stdout.decode()): docker("volume","rm",name)
            except ValueError: continue
    def close(self):
        """End it with its folder. gone is True only once Docker says that neither exists any more."""
        try:      # a gateway that went before its command ended is said, also when its last line has not arrived yet
            if self.p and not self.ended and docker("inspect","--format","{{.State.Running}}",self.name).stdout.decode().strip()!="true": self.ended = "it stopped"
        except Off: pass
        self.closing = True
        try:
            if self.p:
                try: self.p.stdin.close()
                except OSError: pass      # it had gone before it took its first line. Its container and folder still have to go
            docker("rm","-f",self.name)
            for _ in range(40):
                docker("volume","rm","-f",self.name)
                left = [docker("ps","-aq","--filter",f"name=^/{self.name}$"),docker("volume","ls","-q","--filter",f"name=^{self.name}$")]
                self.gone = all(r.returncode==0 and not r.stdout.strip() for r in left)
                if self.gone: break
                time.sleep(.05)
        except (Off,OSError): self.gone = False
        finally:
            if self.p:
                if self.p.poll() is None: self.p.kill()
                self.p.wait()
                if self.ear: self.ear.join(5)      # so that its last lines are in the log
                self.p.stdout.close()
    def summary(self):
        """A few lines for the job's log: how many requests were allowed out, and what was refused."""
        yes,no = [l for l in self.said if l.get("allowed")],[l for l in self.said if not l.get("allowed")]
        models = sorted({l["model"] for l in yes if l.get("model")})
        lines = [f"Gateway: {len(yes)} request{'s'[:len(yes)!=1]} to {', '.join(self.route.hosts)} allowed, {sum(l.get('bytes',0) for l in yes)} bytes read"+(f", for {', '.join(models)}" if models else "")+f", {len(no)} refused"]
        lines += [f"Gateway refused {l.get('method')} {l.get('path')}: {l.get('why')}" for l in no[:20]]
        if len(self.said)>=KEPT: lines.append("Gateway: more requests than the log keeps")
        if self.ended: lines.append("Gateway: it stopped before the command ended, so nothing got through after that")
        return "\n".join(lines)
