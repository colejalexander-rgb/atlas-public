"""LINE-04, PULL-6. The setup for the pull requests, against a real Atlas of made-up records and a played Docker and owner. No GitHub and no account."""
import contextlib, json, os, socket, subprocess, sys, tempfile, time, unittest, urllib.request
from pathlib import Path
here = Path(__file__).resolve().parent
sys.path.insert(0,str(here))
import connect_github as c

ATLAS,OWNER = here.parent/"atlas","made-up-owner-"*4
class Docker:
    """What the setup asks of Docker. The list lands where the made-up Atlas reads it, and the program is played by one question to Atlas."""
    def __init__(self,case): self.case,self.asked,self.keys,self.up,self.brings,self.answers = case,[],{},False,True,True
    def __call__(self,*a,wait=300,shown=False,inside=False,**kw):
        self.asked.append(a); line = " ".join(a)
        if line=="compose config --format json": return '{"name":"atlas"}'
        if a[:2]==("volume","ls"): self.case.assertEqual(a[-1],"name=^atlas_deliver-keys$"); return "atlas_deliver-keys" if self.keys else ""
        if a[:2]==("compose","rm"): self.up = False; return ""
        if a[:2]==("compose","up"):
            self.case.assertIn("--no-build",a); self.case.assertIn({"atlas":c.WORDS,"deliver":c.FILE}[a[-1]],self.case.it.files())
            if a[-1]=="deliver": self.up = True; self.look() if self.answers else None
            return ""
        self.case.assertEqual("run",a[0],line); self.case.assertIn("ALL",a); self.case.assertNotIn("docker.sock",line); self.case.assertEqual(("--network","none") not in zip(a,a[1:]),"--key" in a)
        if "--key" in a: self.case.assertTrue(shown and inside); self.keys.update(github="k") if self.brings else None; return int(not self.brings)
        if "/private/words.txt" in a: self.case.assertIn("atlas_private-words:/private",a); self.case.words.write_bytes(kw["input"]); return ""
        self.case.assertIn("atlas_deliver-keys:/keys",a)
        if "/keys/atlas" in a: self.keys["atlas"] = kw["input"].decode(); return ""
        if c.LOOK in a: return " ".join(sorted(self.keys))
        self.case.assertIn("os.remove","".join(a)); self.case.assertFalse(self.up,"the program ends first"); self.keys.clear(); return ""
    def look(self,**said):
        r = urllib.request.Request(self.case.it.base+"/v1/deliveries/next",data=json.dumps(said).encode(),headers={"Authorization":"Bearer "+self.keys["atlas"],"Content-Type":"application/json"}); urllib.request.urlopen(r,timeout=10).close()

@unittest.skipIf(os.name=="nt","the made-up computer is a Unix one")
class Sitting(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.d = Path(d.name); (self.d/"root/atlas").mkdir(parents=True); self.words = self.d/"in-the-volume.txt"; self.list = self.d/"my words.txt"; self.list.write_text("# mine\nZebracorp\nBlue Heron\n")
        for f in (c.WORDS,c.FILE): (self.d/"root/atlas"/f).write_bytes((ATLAS/f).read_bytes())
        self.env = self.d/"root/atlas/.env"; self.env.write_bytes(f"COMPOSE_FILE=compose.yaml:compose.desktop.yaml\r\nATLAS_OWNER_TOKEN={OWNER}\r\n".encode())
        with socket.socket() as s: s.bind(("127.0.0.1",0)); port = s.getsockname()[1]
        env = {k:v for k,v in os.environ.items() if not k.startswith(("ATLAS_","RELAY_"))}
        server = subprocess.Popen([sys.executable,"-m","uvicorn","app:app","--host","127.0.0.1","--port",str(port),"--log-level","critical"],cwd=ATLAS,env={**env,"ATLAS_DB":str(self.d/"a.db"),"ATLAS_OWNER_TOKEN":OWNER,"ATLAS_PRIVATE_WORDS":str(self.words),"PYTHONDONTWRITEBYTECODE":"1"}); self.addCleanup(lambda:(server.kill(),server.wait()))
        self.said,self.asks,self.answers = [],[],[f'"{self.list}"',"yes"]
        def ask(q): self.asks.append(q); return self.answers.pop(0) if self.answers else ""
        self.it = c.Setup(self.d/"root",f"http://127.0.0.1:{port}",ask,self.said.append,self.d/"home"); self.it.pause = 0; self.it.docker = self.docker = Docker(self)
        for _ in range(400):
            with contextlib.suppress(OSError): urllib.request.urlopen(self.it.base+"/v1/health",timeout=5).close(); break
            time.sleep(.05)
    def names(self): return sorted((i["name"],i["scopes"]) for i in self.it.atlas("identities") if not i["revoked"])
    def test_one_sitting_and_again(self):
        self.it.run(); s = self.it.state(); self.assertEqual((True,True,True),(s["enabled"],s["words"],s["listening"])); self.assertEqual([("github-1",["deliver"])],self.names()); self.assertEqual(["compose.yaml","compose.desktop.yaml",c.WORDS,c.FILE],self.it.files())
        told = "\n".join(self.said+self.asks+[" ".join(a) for a in self.docker.asked])
        for x in (OWNER,self.docker.keys["atlas"],"Zebracorp","Blue Heron"): self.assertNotIn(x,told)
        self.assertIn("could also merge",told); self.assertIn(c.MAKE,told); env = self.env.read_bytes(); self.asks.clear(); self.docker.asked.clear(); self.it.run()
        self.assertEqual((env,[],[("github-1",["deliver"])]),(self.env.read_bytes(),self.asks,self.names())); self.assertFalse([a for a in self.docker.asked if "--key" in a]); self.assertIn("switched on already",self.said[-1])
        # A restore signs it out. It gets a new sign-in and keeps the key.
        self.it.atlas("identities/github-1/revoke",{}); self.it.run(); self.assertEqual([("github-2",["deliver"])],self.names()); self.assertFalse([a for a in self.docker.asked if "--key" in a])
        self.it.look(); self.assertIn(": on",self.said[-1]); self.it.off(); self.assertEqual((False,[],{},["compose.yaml","compose.desktop.yaml",c.WORDS]),(self.it.state()["enabled"],self.names(),self.docker.keys,self.it.files())); self.assertIn("End the key itself at GitHub",self.said[-1])
    def test_nothing_is_on_before_the_yes(self):
        for answer in ("","y","no"): self.answers = [str(self.list)]*(not self.words.exists())+[answer]; self.it.run(); self.assertFalse(self.it.state()["enabled"]); self.assertIn("stays off",self.said[-1])
    def test_an_atlas_on_linux_has_no_list_of_files_yet(self):
        self.env.write_bytes(f"ATLAS_OWNER_TOKEN={OWNER}".encode()); self.it.run(); self.assertEqual(f"ATLAS_OWNER_TOKEN={OWNER}\nCOMPOSE_FILE=compose.yaml{os.pathsep}{c.WORDS}{os.pathsep}{c.FILE}\n",self.env.read_text()); self.assertTrue(self.it.state()["enabled"])
    def test_it_offers_the_list_that_is_there(self):
        at = self.d/"home"/Path(*c.USUAL); at.parent.mkdir(parents=True); at.write_text("Zebracorp\n"); self.answers = ["","yes"]; self.it.run(); self.assertIn("Press Enter to use it",self.asks[0]); self.assertEqual("Zebracorp\n",self.words.read_text()); self.assertNotIn(str(self.d),"\n".join(self.said+self.asks))
    def test_what_stops_it(self):
        def no(why):
            with self.assertRaisesRegex(c.Stop,why): self.it.run()
            self.assertFalse(self.it.state()["enabled"])
        self.answers = [str(self.d/"none")]; no("cannot be read"); self.answers = [str(self.list)]; self.list.write_text("# only this\n"); no("no list of words"); self.assertNotIn(c.WORDS,self.it.files())
        self.list.write_text("***\n"); self.answers = [str(self.list)]; no("cannot use that list"); self.list.write_text("Zebracorp\n"); self.answers = [str(self.list)]; self.docker.brings = False; no("No key was kept"); self.assertNotIn(c.FILE,self.it.files())
        (self.d/"root/atlas"/c.FILE).unlink(); no("Update Atlas first")
    def test_a_new_key_and_off_when_atlas_is_away(self):
        with self.assertRaisesRegex(c.Stop,"not set up"): self.it.again()
        self.it.run(); self.docker.asked.clear(); self.it.again(); self.assertEqual(1,len([a for a in self.docker.asked if "--key" in a])); base,self.it.base = self.it.base,"http://127.0.0.1:1"
        with self.assertRaisesRegex(c.Stop,"Atlas does not answer"): self.it.off()
        self.assertEqual({},self.docker.keys); self.assertNotIn(c.FILE,self.it.files()); self.it.base = base; self.it.off(); self.assertFalse(self.it.state()["enabled"]); self.assertEqual([],self.names())

if __name__=="__main__": unittest.main()
