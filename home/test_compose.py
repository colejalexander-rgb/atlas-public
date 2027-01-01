"""Syntax and safety of the optional home and media services. Nothing here starts a container."""
import json, os, re, shutil, subprocess, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEXT = (HERE/"compose.yaml").read_text() if (HERE/"compose.yaml").exists() else ""
# On Windows, Docker finds its Compose plugin through these folders.
BASE = {"PATH":os.environ["PATH"],"HOME":"/nonexistent",**{k:os.environ[k] for k in ("SYSTEMROOT","USERPROFILE","PROGRAMFILES","PROGRAMDATA","LOCALAPPDATA") if os.name=="nt" and k in os.environ}}
def compose(): return shutil.which("docker") and subprocess.run(["docker","compose","version"],capture_output=True).returncode==0
def config(file,*args,whole=False,**env):
    done = subprocess.run(["docker","compose","-f",str(file),*args,"config","--format","json"],capture_output=True,text=True,env={**BASE,**env})
    if done.returncode: raise AssertionError(done.stderr)
    got = json.loads(done.stdout)
    return got if whole else got["services"]

class Text(unittest.TestCase):
    def test_images_are_pinned(self):
        images = re.findall(r"^\s+image: (\S+)",TEXT,re.M); self.assertEqual(len(images),2)
        for i in images: self.assertRegex(i,r"^[a-z/-]+:[\d.]+@sha256:[0-9a-f]{64}$")
    def test_labelled_as_never_started(self):
        self.assertEqual(TEXT.count("NEVER STARTED"),2)
        self.assertIn("never been started",(HERE/"README.md").read_text())
    def test_readme_follows_the_current_roadmap(self):
        t = (HERE/"README.md").read_text()
        self.assertIn("roadmap v9",t); self.assertNotIn("v5",t); self.assertLess(t.index("Jellyfin"),t.index("Plex"))

@unittest.skipUnless(compose(),"Docker Compose is not installed, so the syntax is unverified")
class Syntax(unittest.TestCase):
    def test_off_unless_asked_for(self):
        self.assertEqual(config(HERE/"compose.yaml"),{})
        self.assertEqual(list(config(HERE.parent/"compose.yaml")),["atlas"])
        for profile,service in (("home","home-assistant"),("media","jellyfin")):
            self.assertEqual(set(config(HERE.parent/"compose.yaml","--profile",profile)),{"atlas",service})
    def test_private_bounded_and_unprivileged(self):
        for name,s in config(HERE/"compose.yaml","--profile","*").items():
            for p in s["ports"]: self.assertEqual(p["host_ip"],"127.0.0.1",name)
            self.assertLessEqual(int(s["mem_limit"]),2*1024**3,name)
            self.assertIn("no-new-privileges:true",s["security_opt"])
            for k in ("privileged","network_mode","devices","cap_add","pid"): self.assertFalse(s.get(k),(name,k))
            self.assertNotIn("docker.sock",json.dumps(s))
    def test_media_is_read_only_and_never_created(self):
        s = config(HERE/"compose.yaml","--profile","media",ATLAS_MEDIA_DIR="/somewhere/films")["jellyfin"]
        m = next(v for v in s["volumes"] if v["target"]=="/media")
        self.assertEqual((m["source"],m["read_only"]),("/somewhere/films",True)); self.assertFalse(m.get("bind",{}).get("create_host_path"))

    def test_the_desktop_rehearsal_stays_apart(self):
        atlas = HERE.parent/"atlas"
        both = lambda **env: config(atlas/"compose.yaml","-f",str(atlas/"compose.desktop.yaml"),whole=True,**env)
        with self.assertRaisesRegex(AssertionError,"owner token"): both()
        got = both(ATLAS_OWNER_TOKEN="made-up-"*5,ATLAS_LIVE_STATUS="1"); s = got["services"]["atlas"]
        self.assertEqual((got["name"],list(got["services"]),s["restart"]),("atlas-rehearsal",["atlas"],"no"))
        self.assertEqual([(p["host_ip"],p["published"],p["target"]) for p in s["ports"]],[("127.0.0.1","8876",8000)])
        self.assertEqual([(v["type"],v["source"],v["target"]) for v in s["volumes"]],[("volume","state","/state")])
        self.assertEqual(got["volumes"]["state"]["name"],"atlas-rehearsal_state")
        self.assertFalse(got["volumes"]["state"].get("external"))
        self.assertEqual((s["environment"]["ATLAS_LIVE_STATUS"],s["read_only"],s["cap_drop"],s["security_opt"]),("",True,["ALL"],["no-new-privileges:true"]))
        self.assertEqual((s["cpus"],int(s["mem_limit"]),int(s["memswap_limit"])),(0.5,384*1024**2,384*1024**2))
        for k in ("privileged","network_mode","devices","cap_add","pid"): self.assertFalse(s.get(k),k)
        self.assertNotIn("docker.sock",json.dumps(got))

    def test_the_installed_desktop_copy_has_its_own_name_and_data(self):
        atlas = HERE.parent/"atlas"; files = (atlas/"compose.yaml","-f",str(atlas/"compose.desktop.yaml"),"-f",str(atlas/"compose.installed.yaml"))
        got = config(*files,whole=True,ATLAS_OWNER_TOKEN="made-up-"*5); s = got["services"]["atlas"]
        self.assertEqual((got["name"],s["restart"],got["volumes"]["state"]["name"]),("atlas","unless-stopped","atlas_state"))
        # Everything else is what was rehearsed, but for two things only a kept copy does: it starts again,
        # and it leaves the practice parts out of the page (PAGE-01).
        first = config(*files[:3],whole=True,ATLAS_OWNER_TOKEN="made-up-"*5)["services"]["atlas"]
        self.assertEqual({**first,"restart":"unless-stopped","environment":{**first["environment"],"ATLAS_PRACTICE":"off"}},s)
        self.assertEqual("",first["environment"]["ATLAS_PRACTICE"])
        self.assertEqual("on",config(*files,whole=True,ATLAS_OWNER_TOKEN="made-up-"*5,ATLAS_PRACTICE="on")["services"]["atlas"]["environment"]["ATLAS_PRACTICE"])
        # Real readings are off until the owner says on, and then only here, not in a rehearsal.
        self.assertEqual("",s["environment"]["ATLAS_LIVE_STATUS"])
        for some,want in ((files[:3],""),(files,"on")):
            self.assertEqual(want,config(*some,whole=True,ATLAS_OWNER_TOKEN="made-up-"*5,ATLAS_LIVE_STATUS="on")["services"]["atlas"]["environment"]["ATLAS_LIVE_STATUS"])

    def test_the_program_for_linkedin_and_indeed_is_apart_and_only_there_when_named(self):
        """JOB-10, WORDS-1 and WORDS-8."""
        atlas = HERE.parent/"atlas"; files = (atlas/"compose.yaml","-f",str(atlas/"compose.desktop.yaml"),"-f",str(atlas/"compose.installed.yaml")); env = dict(whole=True,ATLAS_OWNER_TOKEN="made-up-"*5,ATLAS_JOBSPY="on")
        off,on = config(*files,**env),config(*files,"-f",str(atlas/"compose.words.yaml"),**env); self.assertNotIn("words",json.dumps(off)); self.assertNotIn("JOBSPY",json.dumps(off))
        self.assertEqual({"atlas","words"},set(on["services"])); a,w = on["services"]["atlas"],on["services"]["words"]
        self.assertEqual({**off["services"]["atlas"]["environment"],"ATLAS_JOBSPY":"on"},a["environment"]); self.assertEqual([("state","/state",False),("words","/words",True)],[(v["source"],v["target"],v.get("read_only",False)) for v in a["volumes"]])
        same = lambda s:{k:v for k,v in s.items() if k not in ("environment","volumes")}; self.assertEqual(same(off["services"]["atlas"]),same(a))
        self.assertEqual(("none","10003:10003","atlas-atlas","never",True,["ALL"],["no-new-privileges:true"]),tuple(w[k] for k in ("network_mode","user","image","pull_policy","read_only","cap_drop","security_opt")))
        self.assertEqual([("words","/words")],[(v["source"],v["target"]) for v in w["volumes"]]); self.assertNotIn("made-up-",json.dumps(w))
        for k in ("environment","env_file","ports","privileged","devices","cap_add","pid","ipc"): self.assertFalse(w.get(k),k)
    def test_the_loop_is_apart_and_only_there_when_named(self):
        """TEAM-03, REAL-7."""
        atlas = HERE.parent/"atlas"; files = (atlas/"compose.yaml","-f",str(atlas/"compose.desktop.yaml"),"-f",str(atlas/"compose.installed.yaml")); env = dict(whole=True,ATLAS_OWNER_TOKEN="made-up-"*5)
        off,on = config(*files,**env),config(*files,"-f",str(atlas/"compose.agents.yaml"),**env); self.assertNotIn("agents",json.dumps(off)); self.assertNotIn("docker.sock",json.dumps(off))
        self.assertEqual({"atlas","agents"},set(on["services"])); self.assertEqual(off["services"]["atlas"],on["services"]["atlas"],"nothing about Atlas's own container changes"); a = on["services"]["agents"]
        self.assertEqual([("bind","/var/run/docker.sock",False),("volume","/work",False),("volume","/keys",True)],[(v["type"],v["target"],v.get("read_only",False)) for v in a["volumes"]]); self.assertEqual({"agents-keys":"atlas_agents-keys","agents-work":"atlas_agents-work","state":"atlas_state"},{k:v["name"] for k,v in on["volumes"].items()})
        self.assertEqual(("atlas-agents","never",True,["ALL"],["no-new-privileges:true"]),tuple(a[k] for k in ("image","pull_policy","read_only","cap_drop","security_opt"))); self.assertNotIn("made-up-",json.dumps(a)); self.assertLessEqual(int(a["mem_limit"]),512*2**20)
        for k in ("env_file","ports","privileged","devices","cap_add","pid","ipc","network_mode","depends_on"): self.assertFalse(a.get(k),k)
        m = config(*files,"-f",str(atlas/"compose.agents.yaml"),"-f",str(atlas/"compose.agents-memory.yaml"),**env)["services"]; same = lambda s:{k:v for k,v in s.items() if k not in ("tmpfs","mem_limit","memswap_limit")}
        self.assertEqual((on["services"]["atlas"],same(a)),(m["atlas"],same(m["agents"]))); self.assertEqual([*a["tmpfs"],"/work/tmp:size=700m,mode=0700"],m["agents"]["tmpfs"]); self.assertEqual(m["agents"]["mem_limit"],m["agents"]["memswap_limit"])      # STICK-01
    def test_the_program_for_pull_requests_is_apart_and_only_there_when_named(self):
        """LINE-04. The list of private words adds one file that Atlas reads, and the program shares nothing with Atlas."""
        atlas = HERE.parent/"atlas"; files = (atlas/"compose.yaml","-f",str(atlas/"compose.desktop.yaml"),"-f",str(atlas/"compose.installed.yaml")); env = dict(whole=True,ATLAS_OWNER_TOKEN="made-up-"*5); more = lambda *names:config(*files,*(x for n in names for x in ("-f",str(atlas/n))),**env)
        off,words,on = more(),more("compose.private.yaml"),more("compose.private.yaml","compose.deliver.yaml"); self.assertNotIn("deliver",json.dumps(words)); a = words["services"]["atlas"]
        self.assertEqual({**off["services"]["atlas"]["environment"],"ATLAS_PRIVATE_WORDS":"/private/words.txt"},a["environment"]); self.assertEqual([("state","/state",False),("private-words","/private",True)],[(v["source"],v["target"],v.get("read_only",False)) for v in a["volumes"]])
        self.assertEqual({"atlas","deliver"},set(on["services"])); self.assertEqual(a,on["services"]["atlas"]); d = on["services"]["deliver"]; self.assertEqual([("volume","deliver-keys","/keys",True)],[(v["type"],v["source"],v["target"],v.get("read_only",False)) for v in d["volumes"]])
        self.assertEqual(("10004:10004","atlas-atlas","never",True,["ALL"],["no-new-privileges:true"]),tuple(d[k] for k in ("user","image","pull_policy","read_only","cap_drop","security_opt"))); self.assertNotIn("made-up-",json.dumps(d))
        for k in ("environment","env_file","ports","privileged","devices","cap_add","pid","ipc","network_mode","depends_on"): self.assertFalse(d.get(k),k)

if __name__=="__main__": unittest.main()
