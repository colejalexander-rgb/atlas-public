"""The inside of the gateway: the one way from an agent's sandbox to one AI provider. It runs in its own container (gate.Dockerfile).

  The first line on its input says where requests may go and holds the sign-in. It is never written to a file, a setting or a log.
  The proxy is Anthropic's sandbox-runtime (srt-proxy). It reads every request and asks this program before it sends one on.
  This program allows the provider's own requests and nothing else, counts them, and puts the real sign-in in place of
  whatever the sandbox sent. The sandbox reaches the proxy through one socket in a folder it can read and not change.
  When the input closes, everything here ends.
"""
import json, os, re, socket, struct, subprocess, sys, threading

FOLDER = "/run/gate"                      # shared with the sandbox, which may read it and not write it
PROXY = "/opt/gate/node_modules/@anthropic-ai/sandbox-runtime/dist/proxy-main.js"
FRAME = 1<<20                             # the largest message the proxy sends about a request
KEY = re.compile(r"[\x21-\x7e]{8,8192}")  # a sign-in as the proxy takes it: printable, without spaces
HOST = re.compile(r"[a-z0-9]([a-z0-9.-]{0,251}[a-z0-9])?:[0-9]{1,5}")
PATH = re.compile(r"(/[A-Za-z0-9_-]+)+")  # no dots, escapes or doubled slashes, so a path means one thing to everybody
METHODS = ("GET","POST")

class Bad(Exception):
    """What this gateway was told at its start cannot be used. Nothing is let through."""

def plan(first):
    """Check the first line: hosts, the requests allowed there, how many, and the sign-in."""
    try: said = json.loads(first)
    except (ValueError,RecursionError): raise Bad("The first line is not JSON") from None
    if not isinstance(said,dict) or set(said)-{"hosts","allow","most","key","parent","authority"}: raise Bad("The first line has a field that does not belong there")
    hosts,allow,most,key = said.get("hosts"),said.get("allow"),said.get("most"),said.get("key")
    if not (isinstance(hosts,list) and hosts and all(isinstance(h,str) and HOST.fullmatch(h) for h in hosts)): raise Bad("Name each host in full with its port, such as api.example.com:443")
    if not (isinstance(allow,list) and allow and all(isinstance(a,list) and len(a)==2 and a[0] in METHODS and isinstance(a[1],str) and PATH.fullmatch(a[1]) for a in allow)): raise Bad("Each allowed request is a method and a plain path")
    if type(most) is not int or not 0<most<=100_000: raise Bad("Say how many requests one run may send")
    if not (isinstance(key,str) and KEY.fullmatch(key)): raise Bad("The sign-in is missing, or has a space or a character that does not belong in it")
    parent,authority = said.get("parent"),said.get("authority")
    if (parent is None)!=(authority is None) or parent is not None and not (isinstance(parent,str) and re.fullmatch(r"http://[a-z0-9.-]+:[0-9]{1,5}",parent) and isinstance(authority,str) and "BEGIN CERTIFICATE" in authority):
        raise Bad("A stand-in needs both its address and its certificate")
    return dict(hosts=hosts,allow=[tuple(a) for a in allow],most=most,key=key,parent=parent,authority=authority)

class Keeper:
    """Decides each request. It allows only what the plan names, and every allowed request carries the real sign-in."""
    def __init__(self,plan): self.plan,self.n = plan,0
    def fits(self,method,path):
        return bool(PATH.fullmatch(path)) and any(method==m and (path==p or path.startswith(p+"/")) for m,p in self.plan["allow"])
    def decide(self,m):
        """One request as the proxy describes it. Returns the verdict for the proxy and one line for the log."""
        self.n += 1
        method,host,path = str(m.get("method")),f"{m.get('host')}:{m.get('port')}",str(m.get("path") or "")
        why = (f"This run has used its {self.plan['most']} requests" if self.n>self.plan["most"] else
               "That host is not this provider's" if host not in self.plan["hosts"] else
               None if self.fits(method,path) else "Atlas lets only the provider's own requests through")
        size = (m.get("headers") or {}).get("content-length") or ["0"]
        line = dict(n=self.n,method=method[:10],host=host[:260],path=path[:200],bytes=int(size[0]) if str(size[0]).isdigit() else 0,allowed=why is None,**({"why":why} if why else {}))
        if why: return dict(t="verdict",id=m["id"],action="deny",status=429 if self.n>self.plan["most"] else 403,reason=why),line
        return dict(t="verdict",id=m["id"],action="allow",cred="api",credential=self.plan["key"]),line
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
    if size>FRAME: raise Bad("The proxy sent more than it may")
    body = take(size)
    return None if body is None else json.loads(body)
def serve(sock,keeper,say):
    """Answer the proxy until it goes. Anything unexpected ends it, and the proxy then lets nothing through."""
    first = read(sock)
    if first!=dict(t="hello",proto=1): raise Bad("This is not the proxy that was expected")
    send(sock,keeper.hello()); say(dict(ready=True))
    while (m := read(sock)) is not None:
        if m.get("t")!="req": raise Bad("The proxy sent something unexpected")
        verdict,line = keeper.decide(m); send(sock,verdict); say(line)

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
        more,env = [],{"PATH":os.environ.get("PATH","/usr/local/bin:/usr/bin:/bin")}
        if chosen["parent"]:      # a stand-in plays the provider. Every allowed request then leaves through it and none directly
            with open("/tmp/authority.pem","w") as f: f.write(chosen["authority"])
            more,env["NODE_EXTRA_CA_CERTS"] = ["--parent-proxy",chosen["parent"]],"/tmp/authority.pem"
        fds = (listener.fileno(),theirs.fileno(),life,ca)
        proxy = subprocess.Popen(["node",PROXY,"--lifeline-fd",str(life),"--listen-fd",str(listener.fileno()),"--decider-fd",str(theirs.fileno()),"--ca-fd",str(ca),
            "--strip-response-header","set-cookie","set-cookie2",*more],pass_fds=fds,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        theirs.close(); os.close(life); os.close(ca)
        # The worker holds this program's input open. When it closes or the worker dies, the proxy goes too.
        threading.Thread(target=lambda:(sys.stdin.buffer.read(),os.close(hold),proxy.kill(),os._exit(0)),daemon=True).start()
        try: serve(mine,Keeper(chosen),say)
        finally: proxy.kill()
    except Bad as e: say(dict(ready=False,why=str(e))); sys.exit(2)
    say(dict(ended=True)); sys.exit(1)      # the proxy went by itself, so nothing gets through any more

if __name__=="__main__": main()
