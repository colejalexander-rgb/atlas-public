"""The inside of the gateway: the one way from an agent's sandbox to one AI provider. It runs in its own container (gate.Dockerfile).

  The first line on its input says where requests may go and holds the sign-in. It is never written to a file, a setting or a log.
  The proxy is Anthropic's sandbox-runtime (srt-proxy). It reads every request and asks this program before it sends one on.
  This program allows the provider's own requests and nothing else, counts them, reads what they ask for, and puts the
  sign-in it holds in place of whatever the sandbox sent. The sandbox reaches the proxy through one socket in a folder it can read and not change.
  When the input closes, everything here ends.
"""
import base64, json, os, re, socket, struct, subprocess, sys, threading

FOLDER = "/run/gate"                      # shared with the sandbox, which may read it and not write it
PROXY = "/opt/gate/node_modules/@anthropic-ai/sandbox-runtime/dist/proxy-main.js"
FRAME = 1<<20                             # the largest message the proxy sends about a request
BODY = 16<<20                             # the largest request that is read. A longer one is refused, because nobody looked at it
KEY = re.compile(r"[\x21-\x7e]{8,8192}")  # a sign-in as the proxy takes it: printable, without spaces
HOST = re.compile(r"[a-z0-9]([a-z0-9.-]{0,251}[a-z0-9])?:[0-9]{1,5}")
PATH = re.compile(r"(/[A-Za-z0-9_-]+)+")  # no dots, escapes or doubled slashes, so a path means one thing to everybody
METHODS = ("GET","POST")
MADE_UP = "made-up-"                      # how a sign-in for a stand-in begins. A stand-in never gets another kind
MODEL = re.compile(r"[A-Za-z0-9._:@/\[\]-]{1,80}")      # a model's name goes into the job's log, so it is plain or the request is refused

class Bad(Exception):
    """What this gateway was told at its start cannot be used. Nothing is let through."""

def plan(first):
    """Check the first line: hosts, the requests allowed there, how many, and the sign-in."""
    try: said = json.loads(first)
    except (ValueError,RecursionError): raise Bad("The first line is not JSON") from None
    if not isinstance(said,dict) or set(said)-{"hosts","allow","most","key","reads","drops","models","parent","authority","signs"}: raise Bad("The first line has a field that does not belong there")
    hosts,allow,most,key = said.get("hosts"),said.get("allow"),said.get("most"),said.get("key")
    if not (isinstance(hosts,list) and hosts and all(isinstance(h,str) and HOST.fullmatch(h) for h in hosts)): raise Bad("Name each host in full with its port, such as api.example.com:443")
    if not (isinstance(allow,list) and allow and all(isinstance(a,list) and len(a)==2 and a[0] in METHODS and isinstance(a[1],str) and PATH.fullmatch(a[1]) for a in allow)): raise Bad("Each allowed request is a method and a plain path")
    if type(most) is not int or not 0<most<=100_000: raise Bad("Say how many requests one run may send")
    if not (isinstance(key,str) and KEY.fullmatch(key)): raise Bad("The sign-in is missing, or has a space or a character that does not belong in it")
    if said.get("reads") is not None and said["reads"] not in READS: raise Bad("Nothing here can read that kind of request")
    try: drops = re.compile(said.get("drops") or "(?!)")
    except (re.error,TypeError): raise Bad("The headers to leave out are not given as a pattern") from None
    models = said.get("models")
    if models is not None:
        try: models = re.compile(models) if isinstance(models,str) and 0<len(models)<=300 and said.get("reads") else None
        except re.error: models = None
        if models is None: raise Bad("The model for this run is not given as a pattern, or nothing here reads which one is asked for")
    parent,authority = said.get("parent"),said.get("authority")
    if (parent is None)!=(authority is None) or parent is not None and not (isinstance(parent,str) and re.fullmatch(r"http://[a-z0-9.-]+:[0-9]{1,5}",parent) and isinstance(authority,str) and "BEGIN CERTIFICATE" in authority):
        raise Bad("A stand-in needs both its address and its certificate")
    if parent is not None and (not key.startswith(MADE_UP) or "signs" in said): raise Bad("A stand-in gets only a made-up sign-in")
    if parent is None:      # the provider itself: only the kind of sign-in that the worker named, whole, and never a made-up one
        try: real = isinstance(said.get("signs"),str) and len(said["signs"])<=200 and re.fullmatch(said["signs"],key) and not key.startswith(MADE_UP)
        except re.error: real = False
        if not real: raise Bad("A provider itself gets only the kind of sign-in its row names")
    return dict(hosts=hosts,allow=[tuple(a) for a in allow],most=most,key=key,reads=said.get("reads"),drops=drops,models=models,parent=parent,authority=authority)

# What a request to Anthropic's messages may hold beside its tools and messages: the fields that only shape the answer, as its
# published library named them on 30 December 2026. Not here on purpose: who is billed, a conversation kept at the provider, and
# other models to fall back on. speed is here for its ordinary value alone: the fast one is paid for apart from a subscription.
KNOWN = frozenset("""model messages max_tokens system tools tool_choice stream metadata temperature top_p top_k stop_sequences thinking output_config
    output_format context_management cache_control service_tier speed compaction diagnostics inference_geo resumption server_timeout_minutes""".split())
def anthropic_messages(body):
    """Why a request to Anthropic's messages may not go out, or None. The provider can be asked to fetch an address, call another
    server or run a tool on its own side. Each of those is a way to another site, so a request may only bring tools that run in the sandbox."""
    if "mcp_servers" in body: return "It asks the provider to call another server"
    if "container" in body: return "It asks the provider to run something on its side"
    for name in body:      # what is not known here is refused until someone has looked at what it asks for
        if name not in KNOWN: return f"It brings {str(name)[:40]!r}, which this gateway does not know"
    if body.get("speed","standard")!="standard": return "It asks for a speed that is paid for apart"
    tools,messages = body.get("tools",[]),body.get("messages")
    if not isinstance(tools,list) or any(not isinstance(t,dict) or t.get("type","custom")!="custom" for t in tools): return "It brings a tool that does not run in the sandbox"
    if not isinstance(body.get("model"),str) or not MODEL.fullmatch(body["model"]) or not isinstance(messages,list): return "The request is not what this provider takes"
    for m in messages:
        if not isinstance(m,dict) or m.get("role") not in ("user","assistant","system"): return "The request is not what this provider takes"
        if m["role"]=="system":      # instructions in between: only words, and with them the effort and how long they stay (Claude Code sends the effort so)
            effort,word = m.get("output_config",None),lambda v:v is None or isinstance(v,str) and re.fullmatch(r"[a-z_]{1,24}",v)
            if set(m)-{"role","content","output_config","clear_at"} or not (effort is None or isinstance(effort,dict) and not set(effort)-{"effort"} and word(effort.get("effort"))) or not word(m.get("clear_at")): return "The request is not what this provider takes"
            if why := blocks(m.get("content"),{"text"}): return why
        elif set(m)-{"role","content"}: return "The request is not what this provider takes"
        elif why := blocks(m.get("content"),BLOCKS): return why
    return blocks(body.get("system",""),{"text"})
# What a message may hold: words, pictures and documents as their own bytes, and what the program's own tools were asked and answered.
# Not here on purpose: anything the provider's own tools did, a tool brought in or taken out inside a message, and a file kept at the provider.
# Each kind with the fields it may have. A field that is not here could bring in what the kind itself may not: a summary can list tools, for one.
FIELDS = {kind:frozenset(("type "+fields).split()) for kind,fields in dict(text="text cache_control citations",image="source cache_control",document="source cache_control citations context title",
    search_result="content source title cache_control citations",thinking="thinking signature",redacted_thinking="data",tool_use="id name input cache_control caller",
    tool_result="tool_use_id content is_error cache_control",tool_reference="tool_name cache_control",compaction="content encrypted_content signature cache_control").items()}
BLOCKS = frozenset(FIELDS)
INSIDE = {"tool_result":{"text","image","document","search_result","tool_reference"},"search_result":{"text"}}
def blocks(content,kinds):
    """Why the parts of a message may not go out, or None. What a tool was asked is the program's own business and is not looked into."""
    if isinstance(content,str): return None
    if not isinstance(content,list): return "The request is not what this provider takes"
    for b in content:
        kind = b.get("type") if isinstance(b,dict) else None
        if not isinstance(kind,str) or kind not in kinds: return f"A message holds {str(kind)[:40]!r}, which this gateway does not know"
        if more := set(b)-FIELDS[kind]: return f"A message holds {kind} with {str(sorted(more,key=str)[0])[:40]!r}, which this gateway does not know"
        if kind in ("image","document"):
            source = b.get("source")
            if not (isinstance(source,dict) and source.get("type") in (("base64",) if kind=="image" else ("base64","text","content")) and not set(source)-{"type","data","media_type","content"}): return "It points the provider to an address or a stored file"
            if source["type"]=="content" and (why := blocks(source.get("content"),{"text","image"})): return why
        elif kind in INSIDE and "content" in b and (why := blocks(b["content"],INSIDE[kind])): return why
    return None
def once(pairs):
    """A request that names one thing twice, or holds a number that is none, could mean one thing here and another at the provider."""
    if isinstance(pairs,str) or len({k for k,_ in pairs})<len(pairs): raise ValueError("ambiguous")
    return dict(pairs)
READS = {"anthropic-messages":anthropic_messages}      # how a provider's requests are read. A row of gate.ROUTES names one

class Keeper:
    """Decides each request. It allows only what the plan names, and every allowed request carries the real sign-in."""
    def __init__(self,plan): self.plan,self.n,self.open = plan,0,{}
    def fits(self,method,path): return bool(PATH.fullmatch(path)) and (method,path) in self.plan["allow"]
    def decide(self,m):
        """One request as the proxy describes it. Returns the answer for the proxy and one line for the log, or no line while the request itself is still to be read."""
        self.n += 1
        method,host,path = str(m.get("method")),f"{m.get('host')}:{m.get('port')}",str(m.get("path") or "")
        why = (f"This gateway has passed its {self.plan['most']} requests" if self.n>self.plan["most"] else
               "That host is not this provider's" if host not in self.plan["hosts"] else
               None if self.fits(method,path) else "Atlas lets only the provider's own requests through")
        line = dict(n=self.n,method=method[:10],host=host[:260],path=path[:200])
        if why: return self.no(m["id"],line,why,429 if self.n>self.plan["most"] else 403)
        drop = [h for h in (m.get("headers") or {}) if isinstance(h,str) and self.plan["drops"].fullmatch(re.sub("[_.]","-",h.lower()))]      # the proxy takes - _ and . in a name as one, and so may a provider
        if len(drop)>100: return self.no(m["id"],line,"The request is not what this provider takes")
        if self.plan["reads"] and method=="POST": self.open[m["id"]] = (line,drop); return dict(t="verdict",id=m["id"],action="need_body",max=BODY),None
        return self.yes(m["id"],line,drop)
    def read(self,m):
        """The request itself has arrived. It goes out only if all of it was read and it asks for nothing beyond the provider."""
        line,drop = self.open.pop(m["id"])
        try: data = base64.b64decode(m.get("data") or "",validate=True)
        except ValueError: return self.no(m["id"],line,"The request could not be read")
        line["bytes"] = len(data)
        if m.get("cut"): return self.no(m["id"],line,f"The request is longer than {BODY>>20} MB, so it was not read",413)
        try: body = json.loads(data.decode("utf-8"),object_pairs_hook=once,parse_constant=once)      # read strictly, so the provider cannot read it another way
        except (ValueError,RecursionError): body = None
        if not isinstance(body,dict): return self.no(m["id"],line,"The request is not what this provider takes")
        why = READS[self.plan["reads"]](body)
        if not why and self.plan["models"] and not self.plan["models"].fullmatch(body["model"]): why = f"It asks for the model {body['model']}, which is not the one chosen for this run"
        return self.no(m["id"],line,why) if why else self.yes(m["id"],{**line,"model":body["model"]},drop)
    def yes(self,id,line,drop=()): return dict(t="verdict",id=id,action="allow",cred="api",credential=self.plan["key"],**({"removeHeaders":list(drop)} if drop else {})),{**line,"allowed":True}
    def no(self,id,line,why,status=403): return dict(t="verdict",id=id,action="deny",status=status,reason=why),{**line,"allowed":False,"why":why}
    def hello(self): return dict(t="hello",proto=1,allowedDomains=list(self.plan["hosts"]),deniedDomains=[])

def send(sock,message):
    data = json.dumps(message).encode(); sock.sendall(struct.pack(">I",len(data))+data)
def read(sock):
    """One message from the proxy, or None when it has gone."""
    def take(n):
        got = b""
        while len(got)<n:
            more = sock.recv(n-len(got))
            if not more: return None
            got += more
        return got
    head = take(4)
    if head is None: return None
    size = struct.unpack(">I",head)[0]
    if size>FRAME+BODY*4//3+1024: raise Bad("The proxy sent more than it may")      # a request with its body, as base64
    body = take(size)
    return None if body is None else json.loads(body)
def serve(sock,keeper,say):
    """Answer the proxy until it goes. Anything unexpected ends it, and the proxy then lets nothing through."""
    first = read(sock)
    if first!=dict(t="hello",proto=1): raise Bad("This is not the proxy that was expected")
    send(sock,keeper.hello()); say(dict(ready=True))
    while (m := read(sock)) is not None:
        if m.get("t")=="req": verdict,line = keeper.decide(m)
        elif m.get("t")=="body" and m.get("id") in keeper.open: verdict,line = keeper.read(m)
        else: raise Bad("The proxy sent something unexpected")
        send(sock,verdict)
        if line: say(line)

def authority():
    """A certificate authority for this one run, made here and kept in memory. The sandbox gets the certificate, never the key."""
    r = subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","3","-subj","/CN=Atlas gateway","-addext","basicConstraints=critical,CA:TRUE,pathlen:0",
        "-addext","keyUsage=critical,keyCertSign","-keyout","/dev/stdout","-out","/dev/stdout"],capture_output=True,text=True,timeout=60)
    cert = re.search(r"-----BEGIN CERTIFICATE-----.+?-----END CERTIFICATE-----\n",r.stdout,re.S)
    if r.returncode or not cert or "BEGIN PRIVATE KEY" not in r.stdout: raise Bad("No certificate could be made")
    return r.stdout,cert[0]
def pipe(text):
    """The read end of a pipe that holds this text and then ends."""
    r,w = os.pipe(); threading.Thread(target=lambda:(os.write(w,text.encode()),os.close(w)),daemon=True).start(); return r

def main():
    say = lambda line:print(json.dumps(line),flush=True)
    try:
        chosen = plan(sys.stdin.buffer.readline(64<<10))
        pem,cert = authority()
        with open(os.open(FOLDER+"/ca.pem",os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o644),"w") as f: f.write(cert)
        listener = socket.socket(socket.AF_UNIX); listener.bind(FOLDER+"/proxy.sock"); os.chmod(FOLDER+"/proxy.sock",0o666); listener.listen(64)
        mine,theirs = socket.socketpair(); life,hold = os.pipe(); ca = pipe(pem)
        node,more,env = ["node"],[],{"PATH":os.environ.get("PATH","/usr/local/bin:/usr/bin:/bin")}
        if chosen["parent"]:
            # A stand-in plays the provider. Every allowed request leaves through it and none directly, and its certificate is the
            # only one the proxy trusts. So even a stand-in that led on to the real provider would not be believed.
            with open("/tmp/authority.pem","w") as f: f.write(chosen["authority"])
            there = re.fullmatch(r"http://(.+):([0-9]+)",chosen["parent"])
            try: socket.create_connection((there[1],int(there[2])),10).close()
            except OSError: raise Bad("The stand-in does not answer") from None
            node,more = ["node","--use-openssl-ca"],["--parent-proxy",chosen["parent"]]
            env.update(SSL_CERT_FILE="/tmp/authority.pem",SSL_CERT_DIR="/nonexistent")
        fds = (listener.fileno(),theirs.fileno(),life,ca)
        proxy = subprocess.Popen([*node,PROXY,"--lifeline-fd",str(life),"--listen-fd",str(listener.fileno()),"--decider-fd",str(theirs.fileno()),"--ca-fd",str(ca),
            "--strip-response-header","set-cookie","set-cookie2",*more],pass_fds=fds,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        theirs.close(); os.close(life); os.close(ca)
        # The worker holds this program's input open. When it closes or the worker dies, the proxy goes too.
        threading.Thread(target=lambda:(sys.stdin.buffer.read(),os.close(hold),proxy.kill(),os._exit(0)),daemon=True).start()
        try: serve(mine,Keeper(chosen),say)
        finally: proxy.kill()
    except Bad as e: say(dict(ready=False,why=str(e))); os._exit(2)
    say(dict(ended=True)); os._exit(1)      # the proxy went by itself, so nothing gets through any more

if __name__=="__main__": main()
