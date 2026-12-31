"""JOB-10, WORDS-8 for real: Atlas and the program for LinkedIn and Indeed in their two containers, as they are installed. Tries
from inside the program's container to get at Atlas, its data and any network. Runs only with ATLAS_NEEDS_WORDS=1, because
it builds an image. Neither site is asked: the way out ends at a stand-in, which only looks at who is called.
"""
import json, os, secrets, subprocess, sys, tempfile, unittest
from pathlib import Path
root = Path(__file__).resolve().parent.parent
PROJECT,PORT,OWNER = "atlas-words-trial",8881,"made-up-"+secrets.token_hex(20)
EXTRA = f"""services:
  atlas:
    ports: !override ["127.0.0.1:{PORT}:8000"]
    healthcheck: {{interval: 2s}}
"""
# What a hostile program would try, as its own user, in its own place.
TRY = '''
import json, os, signal, socket, sys
token,atlas,gateway = sys.argv[1:]
def attempt(do):
    try: return repr(do())
    except OSError as e: return type(e).__name__
def reads(name):
    with open(name,"rb") as f: return f.read()
status = dict(line.split(":",1) for line in open("/proc/self/status"))
pids = [int(p) for p in os.listdir("/proc") if p.isdigit()]
seen = b"".join(reads(f"/proc/{p}/{n}") for p in pids for n in ("environ","cmdline") if attempt(lambda:reads(f"/proc/{p}/{n}"))[:2]=="b'" and p!=os.getpid())
def call(at):
    with socket.socket() as s: s.settimeout(3); s.connect(at); return "in"
print(json.dumps(dict(uid=os.getuid(),caps=status["CapEff"].strip(),bound=status["CapBnd"].strip(),fixed=status["NoNewPrivs"].strip(),state=attempt(lambda:os.listdir("/state/")),
    token=token.encode() in seen,uvicorn=b"uvicorn" in seen,settings=[k for k in os.environ if k.startswith("ATLAS") and k!="ATLAS_DB"],nets=os.listdir("/sys/class/net"),
    calls=[attempt(lambda:call(at)) for at in ((atlas,8000),(gateway,8876),("1.1.1.1",443),("169.254.169.254",80))],name=attempt(lambda:socket.getaddrinfo("www.linkedin.com",443)),
    writes=[attempt(lambda:open(p,"w")) for p in ("/srv/atlas/app.py","/srv/atlas/x","/etc/x","/state/x")],shared=sorted(os.listdir("/words")),docker=os.path.exists("/var/run/docker.sock"))))
'''
# Atlas's side of one call, with a stand-in where the site would be.
CALL = '''
import json, os, socket, sys, threading
import word_search as words, job_sources as sources
door,asked = socket.create_server(("127.0.0.1",0)),[]
def stand_in():
    while True:
        one,_ = door.accept(); said = one.recv(65536); asked.append(b"www.linkedin.com" in said and said[:1]==b"\\x16"); one.close()
threading.Thread(target=stand_in,daemon=True).start()
words.WAY = [sys.executable,"-I","-B","-c",f"import socket, sys; sys.path.insert(0,'/srv/atlas'); import word_search_way as way; way.dial = lambda host:socket.create_connection(('127.0.0.1',{door.getsockname()[1]}),5); way.main(*sys.argv[-4:])"]
web = sources.Web(60,set()); p = words.Program("jobspy-linkedin",web)
said = p.ask(dict(term="seed",remote=False,location=None,distance=40,results=10,hours=24)); p.close()
try: open("/words/x","w"); wrote = True
except OSError: wrote = False
print(json.dumps(dict(end=said["end"],asked=said["asked"],opened=p.opened,sealed=asked,wrote=wrote,on=words.allowed(),uid=os.getuid())))
'''
def docker(*args,**kw):
    r = subprocess.run(["docker",*args],capture_output=True,text=True,timeout=kw.pop("wait",120),**kw)
    if r.returncode: raise RuntimeError(f"docker {' '.join(args)[:120]}: {r.stderr[-1500:]}")
    return r.stdout.strip()

@unittest.skipUnless(os.environ.get("ATLAS_NEEDS_WORDS")=="1","builds an image. Set ATLAS_NEEDS_WORDS=1")
class Apart(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = tempfile.TemporaryDirectory(); cls.addClassCleanup(d.cleanup); (Path(d.name)/"extra.yaml").write_text(EXTRA)
        # The names as in a .env file, but with nothing read from one.
        cls.env = {**{k:v for k,v in os.environ.items() if not k.startswith(("ATLAS_","COMPOSE_"))},"ATLAS_OWNER_TOKEN":OWNER,"COMPOSE_DISABLE_ENV_FILE":"1"}
        cls.files = [x for f in ("compose.yaml","compose.desktop.yaml","compose.installed.yaml","compose.words.yaml",Path(d.name)/"extra.yaml") for x in ("-f",str(root/"atlas"/f))]
        cls.addClassCleanup(cls.compose,"down","-v")
        ready = os.environ.get("ATLAS_TEST_IMAGE")      # one that was built already, where builds reach no package index
        if ready: docker("tag",ready,PROJECT+"-atlas")
        cls.compose("up",*([] if ready else ["--build"]),"-d","--wait",wait=600)
    @classmethod
    def compose(cls,*args,**kw): return docker("compose","-p",PROJECT,*cls.files,*args,env=cls.env,**kw)
    def python(self,service,script,*args): return json.loads(self.compose("exec","-T",service,"python","-B","-c",script,*args).splitlines()[-1])
    def test_a_hostile_program_gets_at_nothing(self):
        net = json.loads(docker("inspect",self.compose("ps","-q","atlas")))[0]["NetworkSettings"]["Networks"]; net = next(iter(net.values()))
        got = self.python("words",TRY,OWNER,net["IPAddress"],net["Gateway"])
        self.assertEqual((10003,"0"*16,"0"*16,"1"),tuple(got[k] for k in ("uid","caps","bound","fixed")))
        self.assertEqual((False,False,[],False),tuple(got[k] for k in ("token","uvicorn","settings","docker")),"Atlas's processes and settings")
        self.assertIn(got["state"],("[]","PermissionError","FileNotFoundError"),"Atlas's data"); self.assertEqual(["search.sock"],got["shared"])
        self.assertEqual(["lo"],got["nets"]); self.assertEqual("gaierror",got["name"]); self.assertEqual(["OSError"]*4,got["calls"]); self.assertEqual([],[w for w in got["writes"] if w not in ("OSError","PermissionError")])
        # The same questions find all of it where Atlas is, so the test can tell.
        own = self.python("atlas",TRY,OWNER,"127.0.0.1",net["Gateway"]); self.assertEqual((10001,True,True,"'in'"),(own["uid"],own["token"],own["uvicorn"],own["calls"][0])); self.assertIn("atlas.db",own["state"])
    def test_atlas_can_still_ask_it(self):
        got = self.python("atlas",CALL); self.assertEqual(dict(end="unreachable",asked=1,opened=1,sealed=[True],wrote=False,on=True,uid=10001),got)
    def test_the_two_containers(self):
        one = lambda s:json.loads(docker("inspect",self.compose("ps","-q",s)))[0]; words,atlas = one("words"),one("atlas"); self.assertEqual(atlas["Image"],words["Image"])
        host = words["HostConfig"]; self.assertEqual(("none",True,False,["ALL"],None,"10003:10003"),(host["NetworkMode"],host["ReadonlyRootfs"],host["Privileged"],host["CapDrop"],host["CapAdd"],words["Config"]["User"]))
        self.assertEqual([("/words",True)],[(m["Destination"],m["RW"]) for m in words["Mounts"]]); self.assertEqual({"/words":False,"/state":True},{m["Destination"]:m["RW"] for m in atlas["Mounts"]})
        self.assertGreater(host["Memory"],0); self.assertGreater(host["PidsLimit"],0); self.assertFalse(host["PidMode"] or host["IpcMode"]=="host")
        # The program comes back by itself, and Atlas can ask it again.
        docker("kill",words["Id"]); docker("start",words["Id"]); self.assertEqual("unreachable",self.python("atlas","import time; time.sleep(1)\n"+CALL)["end"])
        # An update builds the one image and starts both from it, as install/updater.py does.
        subprocess.run(["docker","build","-q","-t",PROJECT+"-atlas","-"],input=f"FROM {PROJECT}-atlas\nLABEL made=up\n",capture_output=True,text=True,check=True,timeout=120)
        self.compose("up","-d","--wait","--no-build"); self.assertEqual(one("atlas")["Image"],one("words")["Image"]); self.assertNotEqual(words["Image"],one("words")["Image"])

if __name__=="__main__": unittest.main()
