"""Let Atlas open a pull request for work that you accepted. LINE-04.

  python install/connect_github.py               does what is still missing, step by step, and asks before it switches anything on
  python install/connect_github.py --look        says what is there and what is missing, and changes nothing
  python install/connect_github.py --key         takes a new key, when the old one ended
  python install/connect_github.py --words FILE  takes a newer list of your private words
  python install/connect_github.py --off         switches it off, ends the program and removes the key here

Run it as the Windows user who runs Atlas, or on Linux with `sudo python3`. It can be run again at any time: what is there already is left as it is. You make the
key at GitHub yourself. It goes straight into the program's own container, hidden, and nothing here reads it. Standard library only.
"""
import argparse, re, sys, time
from pathlib import Path
from connect_agents import Setup as Base, Stop

WORDS,FILE = "compose.private.yaml","compose.deliver.yaml"
TO,NAME = "colejalexander-rgb/atlas-public","github"
MAKE = "https://github.com/settings/personal-access-tokens/new"
USUAL = (".git-guard","private-words.txt")
SAFE = ("--rm","--pull","never","--user","0","--cap-drop","ALL","--security-opt","no-new-privileges")
PUT = "import os,sys;d=sys.stdin.buffer.read();p=sys.argv[1];o=os.open(p+'.new',os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600);os.write(o,d);os.fchmod(o,int(sys.argv[3],8));os.fchown(o,int(sys.argv[2]),int(sys.argv[2]));os.close(o);os.replace(p+'.new',p)"
LOOK = "import os;print(' '.join(sorted(os.listdir('/keys'))))"

class Setup(Base):
    pause = 2
    def files(self): return super().files() or ["compose.yaml"]      # Linux, by docs/ai/setup/SETUP.md: no line in .env, and Docker takes this one by itself
    def name(self,files):
        if "COMPOSE_FILE" not in self.settings():
            text = self.env.read_bytes()
            with open(self.env,"ab") as f: f.write((b"" if text.endswith(b"\n") else b"\n")+b"COMPOSE_FILE=compose.yaml\n")
        super().name(files)
    # Only root gives files another owner, so those two rights are handed back for the one step that needs them.
    def inside(self,volume,at,*cmd,net=False,**kw):
        """Atlas's own image with one volume and nothing else, for one step."""
        project = self.project()
        return self.docker("run",*(("-it",) if kw.get("shown") else ("-i",) if "input" in kw else ()),*SAFE,"--cap-add","CHOWN","--cap-add","DAC_OVERRIDE",*(() if net else ("--network","none")),"-v",f"{project}_{volume}:{at}","--entrypoint","python",project+"-atlas","-I","-B",*cmd,**kw)
    def there(self): return (self.inside("deliver-keys","/keys","-c",LOOK) or "").split()
    def state(self): return self.atlas("deliveries")
    def add(self,file):
        if not (self.root/"atlas"/file).exists(): raise Stop("This version of Atlas cannot do this yet. Update Atlas first")
        if file in self.files(): return False
        self.name([*self.files(),file]); return True
    def up(self,*what):
        self.docker("compose","up","-d","--no-build","--no-deps",*what); end = time.monotonic()+240
        while True:
            try: return self.atlas("overview")
            except Stop:
                if time.monotonic()>end: raise Stop("Atlas did not come back within four minutes. `docker compose logs atlas` in the atlas folder says why") from None
                time.sleep(self.pause)
    def words(self,file=None):
        """The list goes into a volume that only Atlas reads. No word of it is shown."""
        if not file:
            if self.state()["words"]: self.say("Your list of private words is there"); return
            self.say("Before anything becomes public, Atlas searches it for your private words. It needs that list as a text file, one word or phrase a line")
            usual = self.home.joinpath(*USUAL); known = usual.is_file()
            if known: self.say("The list that guards your pushes to GitHub is here already: "+"/".join(USUAL)+" in your user folder")
            file = self.ask("Press Enter to use it, or paste the full name of another file: " if known else "Paste the full name of that file here and press Enter: ").strip().strip('"') or (usual if known else "")
        try: data = Path(file).read_bytes(); lines = [x for x in data.decode("utf-8-sig").splitlines() if x.strip() and not x.startswith("#")]
        except (OSError,ValueError): raise Stop("That file cannot be read as text") from None
        if not lines or len(data)>1<<20: raise Stop("That file holds no list of words")
        self.inside("private-words","/private","-c",PUT,"/private/words.txt","0","444",input=data)
        if self.add(WORDS): self.say("Atlas restarts for a moment to read the list")
        self.up("atlas")
        if not self.state()["words"]: raise Stop("Atlas cannot use that list. Each line needs at least one letter or digit")
        self.say(f"Atlas knows {len(lines)} private words and phrases now")
    def signin(self):
        """Its own sign-in to Atlas. The old ones end."""
        name,old = self.fresh(NAME); token = self.atlas("identities",dict(name=name,scopes=["deliver"]))["token"]
        self.inside("deliver-keys","/keys","-c",PUT,"/keys/atlas","10004","400",input=token.encode())
        for x in old: self.atlas(f"identities/{x}/revoke",{})
    def key(self):
        self.say(f"Now the key for GitHub. Only you can make it. Open this page:\n\n  {MAKE}\n\n"
            "  1. Token name: Atlas\n  2. Expiration: as long as you like, for example one year\n"
            f"  3. Repository access: Only select repositories, and there {TO.split('/')[1]} alone\n"
            "  4. Permissions, Repositories: Contents, Read and write. Pull requests, Read and write. Nothing else\n  5. Generate token, and copy it\n\n"
            "GitHub has no smaller right for this, so such a key could also merge. Atlas's program never does, and main takes no change whose checks have not passed")
        if self.inside("deliver-keys","/keys","deliver.py","--key",net=True,shown=True,inside=True,wait=3600): raise Stop("No key was kept. Run this again when you have one")
    def run(self):
        self.atlas("overview")
        if not (self.root/"atlas"/FILE).exists(): raise Stop("This version of Atlas cannot do this yet. Update Atlas first")
        self.words(); had = self.there(); signed = [i for i in self.atlas("identities") if re.fullmatch(NAME+r"-[0-9]+",i["name"]) and not i["revoked"]]
        if "atlas" not in had or not signed: self.say("Making the program's own sign-in to Atlas. It can only ask what to send and say how it went"); self.signin()
        if "github" not in had: self.key()
        self.add(FILE); self.say("Starting the program"); self.up("deliver"); self.on()
    def on(self):
        end = time.monotonic()+120
        while not (s := self.state())["listening"] or s["trouble"]:
            if time.monotonic()>end: raise Stop("The program does not answer. `docker compose logs deliver` in the atlas folder says why" if not s["listening"] else "GitHub does not take the key. Run this with --key")
            time.sleep(self.pause)
        if s["enabled"]: self.say("It is switched on already"); return
        self.say(f"\nEverything is ready and still off. After your yes, a result that you accept in Atlas becomes a pull request at {TO} within about two minutes, where anyone can read it\n"
            "  What you accepted before is not sent, unless you press Send it to GitHub at that job\n  Nothing is merged by it. Stop all work and the switch on the page Development end it at once\n")
        if self.ask("Switch it on now?\nType yes to go on, or press Enter to leave it: ").strip().casefold()!="yes": self.say("It stays off. Run this again when you want to"); return
        self.atlas("deliveries/switch",dict(revision=self.state()["revision"],enabled=True)); self.say("It is on. `--off` takes everything back")
    def look(self):
        s = self.state(); had = self.there() if FILE in self.files() else []
        self.say(f"Your private words: {'there' if s['words'] else 'missing'}\nThe key for GitHub: {'there' if 'github' in had else 'missing'}\nThe program: {'runs' if s['listening'] else 'does not run'}{', but it has trouble: '+s['trouble'] if s['trouble'] else ''}\nSending to {TO}: {'on' if s['enabled'] else 'off'}")
    def again(self):
        if FILE not in self.files(): raise Stop("This is not set up yet. Run it without --key")
        self.key(); self.say("The program uses the new key within five minutes. Remove the old one on GitHub's page of your keys")
    def off(self):
        """Each part by itself, so that one that fails keeps no other in place. The list of words stays, because tickets need it too."""
        left = []
        for do in (self.off_atlas,self.off_here,self.off_names):
            try: do()
            except Stop as e: left.append(str(e))
        if left: raise Stop("Not everything could be taken back. "+". ".join(dict.fromkeys(left))+". Run this again")
        self.say("It is off, and the key is gone from this computer. End the key itself at GitHub too: https://github.com/settings/personal-access-tokens")
    def off_atlas(self):
        s = self.state()
        if s["enabled"]: self.atlas("deliveries/switch",dict(revision=s["revision"],enabled=False))
    def off_here(self):
        if FILE in self.files(): self.docker("compose","rm","-s","-f","deliver"); self.name([f for f in self.files() if f!=FILE])
        if self.docker("volume","ls","-q","--filter",f"name=^{self.project()}_deliver-keys$"): self.inside("deliver-keys","/keys","-c","import os;[os.remove('/keys/'+x) for x in os.listdir('/keys')]")
    def off_names(self):
        for name in self.fresh(NAME)[1]: self.atlas(f"identities/{name}/revoke",{})

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter); do = p.add_mutually_exclusive_group()
    for x in ("--look","--key","--off"): do.add_argument(x,action="store_true")
    do.add_argument("--words",metavar="FILE"); a = p.parse_args(argv); it = Setup()
    try: it.look() if a.look else it.again() if a.key else it.off() if a.off else it.words(a.words) if a.words else it.run()
    except Stop as e: sys.exit(f"\nStopped here: {e}.")
    except KeyboardInterrupt: sys.exit("\nStopped. Run it again to go on where it was")

if __name__=="__main__": main()
