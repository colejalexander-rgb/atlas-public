"""Connect Atlas's loop to the real Claude on this computer, in one sitting. TEAM-03.

  python install/connect_agents.py             does what is still missing, step by step, and asks before it switches anything on
  python install/connect_agents.py --look      says what is there and what is missing, and changes nothing
  python install/connect_agents.py --sign-in   makes Claude's sign-in for the loop again, when the old one no longer works
  python install/connect_agents.py --off       ends the loop, removes Claude's sign-in here and switches Claude and the two agents off

Run it as the Windows user who runs Atlas. It can be run again at any time: what is there already is left as it is. It says each
step before it does it, never shows a token or a sign-in, and never keeps the one-time code. Standard library only.
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile, time, urllib.error, urllib.request, uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT/"linux"))      # as in desktop_reporter.py
import desktop_backup, dns_reporter, reporter

FILE,MEMORY,NET = "compose.agents.yaml","compose.agents-memory.yaml","atlas-gate-out"
LEAST = 3.5*2**30                     # bytes that Docker needs. 4 GB is what its settings page says for a little more than this
SCOPES = dict(loop=["read"],worker=["worker"],reviewer=["read","review"])
KEEP = dict(keep_early=40,keep_middle=20,keep_last=5)      # percent of the week that stays the owner's: early, in the last three days and on the last day
WAIT = 60*60                          # seconds for the first build of the images
# The other texts in agents/, software-architect.txt and test-engineer.txt, are for agents that the owner adds on the page. Nothing here makes or switches on those (LINE-02, LINE-03).
CREW = {"software-developer":dict(name="Software Developer",duty="Does one small job on Atlas's own code",model="sonnet",effort="medium"),
        "code-reviewer":dict(name="Code Reviewer",duty="Reads each finished job and looks for a reason to send it back",model="opus",effort="high")}
FIRST = dict(id="add-a-job-slows-down",title="Let Add a job leave a site alone that asked Atlas to slow down",agent="software-developer",project="atlas",test="jobs",needs_review=True,max_attempts=2,max_seconds=2400,
    details="When a job site asks Atlas to slow down, the daily fetch leaves that site alone for a while: see left_alone and web.slow in atlas/job_fetch.py.\n"
            "Adding one job by its link (atlas/job_add.py) does not look at that yet and asks the site anyway.\n"
            "Make it look. While a site is left alone, adding by link asks the site nothing and says in plain words that the site asked Atlas to wait, and that the job can be typed in by hand.\n"
            "Use what the daily fetch has. Put the new test in atlas/test_job_add_slow.py.")

class Stop(Exception):
    """Something only the owner can put right. The words say what."""

class Setup:
    def __init__(self,root=ROOT,base="http://127.0.0.1:8876",ask=input,say=print,home=None):
        self.root,self.base,self.ask,self.say,self.home = Path(root),base.rstrip("/"),ask,say,Path(home or Path.home())
        self.env = self.root/"atlas/.env"
    # ─── Docker, Atlas and the settings ──────────────────────────────────────
    def docker(self,*args,wait=300,shown=False,inside=False,**kw):
        """Docker's own program. shown: the owner sees it and may type."""
        exe = desktop_backup.docker()
        env = {**{k:v for k,v in os.environ.items() if not k.startswith(("ATLAS_","RELAY_","COMPOSE_"))},"PATH":str(Path(exe).parent)+os.pathsep+os.environ.get("PATH","")}
        try: done = subprocess.run([exe,*args],cwd=self.root/"atlas",env=env,timeout=wait,**({} if shown else dict(stdout=subprocess.PIPE,stderr=subprocess.PIPE,**({} if "input" in kw else dict(stdin=subprocess.DEVNULL)))),**kw)
        except FileNotFoundError: raise Stop("Docker was not found. Start Docker Desktop first") from None
        except subprocess.TimeoutExpired: raise Stop(f"Docker did not finish within {wait/60:.0f} minutes. Run this again") from None
        if done.returncode and not inside: raise Stop("Docker did not do it"+("" if shown else ": "+done.stderr.decode(errors="replace").strip()[-300:]))
        return done.returncode if shown else done.stdout.decode(errors="replace").strip() if not done.returncode else None
    def settings(self):
        try: text = self.env.read_bytes().decode("utf-8-sig")
        except OSError: raise Stop(f"{self.env} cannot be read. This is for the Atlas that HOST.md section 6 installs") from None
        return dict(re.findall(r"^([A-Z_]+)=(.*?)\r?$",text,re.M))
    def files(self): return [f for f in re.split(r"[;:]" if os.name!="nt" else ";",self.settings().get("COMPOSE_FILE","")) if f]
    def name(self,files):
        """Write the list of Compose files, and nothing else, into the same file, so that who may read it stays as it is."""
        text = self.env.read_bytes().decode("utf-8-sig"); mark = os.pathsep if ";" not in text else ";"
        new,n = re.subn(r"^COMPOSE_FILE=[^\r\n]*",lambda m:"COMPOSE_FILE="+mark.join(files),text,count=1,flags=re.M)
        if n!=1: raise Stop(f"{self.env} has no line COMPOSE_FILE=. See HOST.md section 6")
        with open(self.env,"r+b") as f: f.write(new.encode()); f.truncate()
    def atlas(self,path,body=None):
        token = self.settings().get("ATLAS_OWNER_TOKEN","").strip()
        r = urllib.request.Request(f"{self.base}/v1/{path}",headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"},data=None if body is None else json.dumps(dict(body,request_id=uuid.uuid4().hex)).encode())
        try:
            with urllib.request.build_opener(reporter.Stay,urllib.request.ProxyHandler({})).open(r,timeout=30) as f: return json.loads(f.read())
        except urllib.error.HTTPError as e:
            try: said = json.loads(e.read()).get("detail")
            except ValueError: said = None
            raise Stop(f"Atlas said no: {said if isinstance(said,str) else e.code}") from None
        except (OSError,ValueError): raise Stop("Atlas does not answer. Start it first") from None
    def project(self):
        found = json.loads(self.docker("compose","config","--format","json"))["name"]
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*",found): raise Stop("Atlas's Compose project has no plain name")
        return found
    def agents(self,*cmd,**kw): return self.docker("compose","exec","-T","agents",*cmd,**kw)
    def state(self):
        """What the loop's home said last, or None while it is not there."""
        said = self.agents("python3","-B","/work/code/atlas/agents_home.py","--look",inside=True) if FILE in self.files() else None
        try: return json.loads(said.splitlines()[-1]) if said else None
        except (ValueError,IndexError): return None
    # ─── The steps ───────────────────────────────────────────────────────────
    def memory(self):
        had = int(self.docker("info","--format","{{.MemTotal}}") or 0)
        if had<LEAST: raise Stop(f"Docker has {had/2**30:.1f} GB of memory and needs 4. In Docker Desktop open Settings, Resources, set Memory limit to 4 GB, press Apply & restart, wait until Atlas opens again and run this once more")
        self.say(f"Docker has {had/2**30:.1f} GB of memory. That is enough")
    def container(self):
        """The loop's own container beside Atlas. It starts nothing real by itself."""
        project = self.project()
        if self.docker("network","inspect",NET,inside=True) is None: self.say(f"Making the network {NET}, by which only the gateway leaves"); self.docker("network","create",NET)
        self.say("Making the loop's container. Atlas itself stays as it is"); self.docker("build","-q","-f",str(self.root/"atlas/agents.Dockerfile"),"-t",project+"-agents",str(self.root),wait=1800)
        if lacks := [f for f in (FILE,*([MEMORY] if self.spare else [])) if f not in self.files()]: self.name([*self.files(),*lacks])
        self.docker("compose","up","-d","--no-deps","--no-build","agents"); end,told = time.monotonic()+WAIT,None
        while time.monotonic()<end:
            s = self.state()
            if s and s["built"]: self.say("The sandbox and the gateway are ready"); return
            if s and s["why"]!=told: told = s["why"]; self.say(told+". This can take a quarter of an hour the first time")
            time.sleep(self.pause)
        raise Stop("The images were not ready within an hour. `docker compose logs agents` in the atlas folder says why. Run this again later")
    pause = 5
    spare = os.name!="nt"      # a Linux server may run from a slow disk, so the folders of running jobs stay in memory there (STICK-01)
    def settled(self):
        """Wait until the loop's home has looked again after a change."""
        was = (self.state() or {}).get("at"); end = time.monotonic()+900      # its own clock, as Docker's can differ from Windows's
        while time.monotonic()<end:
            s = self.state()
            if s and s["at"]!=was: return s
            time.sleep(min(2,self.pause))
        raise Stop("The loop's container does not answer. Run this again")
    def fresh(self,stem):
        """A name for a sign-in that nobody had, and the ones in use that it replaces."""
        had = [i for i in self.atlas("identities") if re.fullmatch(re.escape(stem)+r"-[0-9]+",i["name"])]
        return f"{stem}-{max([0,*(int(i['name'].rsplit('-',1)[1]) for i in had)])+1}",[i["name"] for i in had if not i["revoked"]]
    def signins(self):
        self.say("Making the loop's three limited sign-ins to Atlas: one looks, one works, one reviews"); made,old = {},[]
        for part,scopes in SCOPES.items(): name,before = self.fresh("agents-"+part); made[part] = self.atlas("identities",dict(name=name,scopes=scopes))["token"]; old += before
        self.agents("sh","-c","umask 077 && cat > /work/signins.new && mv /work/signins.new /work/signins.json",input=json.dumps(made).encode())
        for name in old: self.atlas(f"identities/{name}/revoke",{})
    def quiet(self):
        """Claude goes off in Atlas before the loop gets anything it could work with, so that nothing real runs before the last yes."""
        p = next(x for x in self.atlas("overview")["providers"] if x["name"]=="claude")
        if p["enabled"]: self.say("Claude is switched off in Atlas until your last yes"); self.atlas("providers/claude/switch",dict(revision=p["revision"],enabled=False))
    def signin(self):
        self.say("Now Claude's sign-in for the loop. It can only ask Claude, and it stays in the loop's container.\nYour browser asks you to allow it, and shows a code to bring back here")
        self.docker("run","-it","--rm","--pull","never","--user","0","--cap-drop","ALL","--security-opt","no-new-privileges","--tmpfs","/tmp","-e","HOME=/tmp","-v",self.project()+"_agents-keys:/keys","--entrypoint","python3","atlas-box-claude","-B","-c",
            (self.root/"atlas/agents_signin.py").read_text(encoding="utf-8"),shown=True,wait=3600)
    def crew(self):
        there = {a["id"]:a for a in self.atlas("overview")["crew"]}
        for id,a in CREW.items():
            if id not in there: self.say(f"Adding the {a['name']}, switched off"); there[id] = self.atlas("crew",dict(id=id,name=a["name"],duty=a["duty"],part="staff",provider="claude",topic="development"))
            if not self.atlas(f"crew/{id}/versions")["versions"]: self.atlas(f"crew/{id}/versions",dict(revision=there[id]["revision"],instructions=(self.root/f"install/agents/{id}.txt").read_text(encoding="utf-8"),effort=a["effort"],model=a["model"]))
    def allowance(self):
        """What reads how much of the week is left (FUEL-03). It needs Claude Code's own program and sign-in on Windows, as the loop's sign-in may not see the figures."""
        import allowance_reader as r
        def reads():
            try: return r.read("claude")
            except r.Unread as e: return str(e)
        try: r.found("claude")
        except r.Unread:
            if os.name!="nt": raise Stop("Claude Code is not installed for this user. Install it, sign in once with `claude auth login` and run this again") from None
            if not self.yes("Atlas needs Claude Code's own program on Windows to see how much of your week is left. Install it now from claude.ai?"): raise Stop("Without that program nothing real starts. Run this again when you want it") from None
            subprocess.run([self.shell(),"-NoProfile","-ExecutionPolicy","Bypass","-Command","irm https://claude.ai/install.ps1 | iex"],timeout=1800)
            try: r.found("claude")
            except r.Unread: raise Stop("Claude Code was not installed. Open a new window and run this again") from None
        got = reads()
        if isinstance(got,str) and "signed in" in got:
            self.say("The second sign-in, for Windows itself. It shows Atlas how much of your week is left, which the first one may not see. Your browser opens")
            subprocess.run([r.found("claude"),"auth","login"],env={k:v for k,v in os.environ.items() if not r.PAID.match(k)},timeout=1800); got = reads()
        if isinstance(got,str): raise Stop(f"The allowance could not be read: {got}")
        self.say(f"Claude says that {got['left_pct']:g}% of your week is left. Compare it with your usage page")
        token = self.home/"AtlasAllowance/token"; row = next(x for x in self.atlas("allowance")["readers"] if x["provider"]=="claude")
        if not (row["signed_in"] and token.exists()):
            name,old = self.fresh("allowance-reader"); token.parent.mkdir(exist_ok=True); given = self.atlas("identities",dict(name=name,scopes=["report"]))["token"]
            others = [x for x in self.atlas("allowance")["readers"] if x["provider"]!="claude" and x["reader"] in old]
            with os.fdopen(os.open(token,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600),"w",encoding="ascii") as f: f.write(given)
            if os.name=="nt": subprocess.run([os.path.join(os.environ.get("SystemRoot",r"C:\Windows"),"System32","icacls.exe"),str(token),"/inheritance:d","/q"],stdout=subprocess.DEVNULL)
            for x in [row,*others]: self.atlas(f"allowance/{x['provider']}",dict(revision=x["revision"],reader=name))
            for x in old: self.atlas(f"identities/{x}/revoke",{})
        try: said,fine = r.work(r.options(["--provider","claude","--base",self.base,"--token-file",str(token)]))
        except SystemExit as e: raise Stop(str(e.code)) from None
        if not fine and not said.endswith("409"): raise Stop(said)      # 409: Atlas had one a moment ago
        if os.name=="nt": self.task(); self.say("Windows sends that figure to Atlas every 20 minutes from now on")
        else: self.say("Run install/allowance_reader.py every 20 minutes: this is not Windows, so no task was made")
    def shell(self): return os.path.join(os.environ.get("SystemRoot",r"C:\Windows"),"System32","WindowsPowerShell","v1.0","powershell.exe")
    TASK = ('if (Get-ScheduledTask "Atlas allowance" -ErrorAction SilentlyContinue) { exit 0 }; $do = New-ScheduledTaskAction -Execute pythonw.exe -Argument (\'"\'+$env:ATLAS_READER+\'" --provider claude\'); '
            '$when = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 20); '
            'Register-ScheduledTask "Atlas allowance" -Action $do -Trigger $when -Settings (New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 5)) -ErrorAction Stop | Out-Null')
    def task(self):
        if subprocess.run([self.shell(),"-NoProfile","-NonInteractive","-Command",self.TASK],env={**os.environ,"ATLAS_READER":str(self.root/"install/allowance_reader.py")},stdin=subprocess.DEVNULL,timeout=120).returncode: raise Stop("Windows did not take the task that reads the allowance. HOST.md section 14 step 4 does it by hand")
    def yes(self,question): return self.ask(question+"\nType yes to go on, or press Enter to leave it: ").strip().casefold()=="yes"
    def switches(self):
        """(path, body) for each switch that is off now."""
        d = self.atlas("overview"); out = []; f = next(x for x in d["fuel"] if x["provider"]=="claude"); p = next(x for x in d["providers"] if x["name"]=="claude")
        if not f["enabled"]: out.append(("fuel/claude",dict(revision=f["revision"],enabled=True,**KEEP)))
        for a in d["crew"]:
            if a["id"] in CREW and not a["enabled"]: out.append((f"crew/{a['id']}/switch",dict(revision=a["revision"],enabled=True)))
        if not p["enabled"]: out.append(("providers/claude/switch",dict(revision=p["revision"],enabled=True)))
        return out,d
    def on(self):
        out,d = self.switches()
        if not out: self.say("Everything is switched on already"); return
        p = next(x for x in d["providers"] if x["name"]=="claude"); names = ["the "+a["name"] for a in CREW.values()]
        # Whatever else is on for Claude works for real from the same moment.
        names += [a["name"] for a in d["crew"] if a["id"] not in CREW and a["enabled"] and "claude" in (a["provider"],a["fallback"])]+["the advisor "+a["label"] for a in self.atlas("advisors")["advisors"] if a["name"]=="fable" and a["enabled"]]
        whole = ", ".join(names[:-1])+" and "+names[-1]
        waiting = [t["title"] for t in d["tasks"] if t["agent"] and t["status"] in ("ready","failed","review")]; first = not any(t["id"]==FIRST["id"] for t in d["tasks"])
        self.say("\nEverything is ready."+("" if p["enabled"] else " Claude is still off, and nothing real runs.")+f" After your yes these work by themselves with the real Claude, within your plan: {whole}\n"
            f"  At least {KEEP['keep_early']}% of your week stays yours at first, {KEEP['keep_middle']}% in its last three days and {KEEP['keep_last']}% on the last day\n"
            "  Nothing they make goes anywhere until you take it over, and Stop all work in Atlas ends them at once\n"
            +(f"  The first job: {FIRST['title']}\n" if first else "")+(f"  These jobs wait already: {'; '.join(waiting[:5])}\n" if waiting else ""))
        if not self.yes(f"Switch on {whole} now?"): self.say("Nothing was switched on. Run this again when you want to"); return
        if first: self.atlas("tasks",dict(FIRST,trial=1))
        for path,body in out: self.atlas(path,body)
        self.say("They are on. Watch them in Atlas under Agents. `--off` takes everything back")
    def run(self):
        self.atlas("overview"); self.memory()
        if not (self.root/"atlas"/FILE).exists(): raise Stop("This version of Atlas does not have the loop's container yet. Update Atlas first")
        self.container(); s = self.settled()
        for what,do in (("signins",self.signins),("key",self.signin)):
            if s["what"]==what: self.quiet(); do(); s = self.settled()
        if s["what"]=="signins" or s["what"]=="key": raise Stop(s["why"])
        self.crew(); self.allowance(); end = time.monotonic()+900
        while s["state"]!="running" and time.monotonic()<end: self.say(s["why"]); time.sleep(self.pause); s = self.settled()
        if s["state"]!="running": raise Stop(f"The loop does not run yet: {s['why']}. Run this again later")
        self.on()
    def look(self):
        s = self.state(); out,_ = self.switches(); had = int(self.docker("info","--format","{{.MemTotal}}") or 0)
        self.say(f"Docker's memory: {had/2**30:.1f} GB{'' if had>=LEAST else ', too little: set 4 GB'}\nThe loop: {s['state']+', '+s['why'] if s else 'its container is not here'}\nStill switched off in Atlas: {', '.join(p.split('/switch')[0] for p,_ in out) or 'nothing'}"+("\nThe loop's container is from an earlier version. It works on. Double-click Connect-Agents.cmd once to make it new" if s and s.get("old") else ""))
    def off(self):
        """Each part by itself, so that an Atlas that is away or a Docker that does not answer keeps nothing else in place."""
        left = []
        for do in (self.off_atlas,self.off_here,self.off_names):
            try: do()
            except Stop as e: left.append(str(e))
        if left: raise Stop("Not everything could be taken back. "+". ".join(dict.fromkeys(left))+". Run this again")
        self.say("The loop is gone, and so is Claude's sign-in here. To end that sign-in at Claude too, remove it in your account's settings on claude.ai.\nThe reader of your allowance stays: HOST.md section 14 says how to remove it. Results stay in Atlas")
    def off_atlas(self):
        d = self.atlas("overview"); p = next(x for x in d["providers"] if x["name"]=="claude")
        if p["enabled"]: self.atlas("providers/claude/switch",dict(revision=p["revision"],enabled=False))
        for a in d["crew"]:
            if a["id"] in CREW and a["enabled"]: self.atlas(f"crew/{a['id']}/switch",dict(revision=a["revision"],enabled=False))
        self.say("Claude and the two agents are switched off in Atlas")
    def off_here(self):
        project = self.project()
        if FILE in self.files(): self.docker("compose","rm","-s","-f","agents"); self.name([f for f in self.files() if f not in (FILE,MEMORY)])
        # Only the sign-in itself goes. Nothing in install/ removes a volume (test_rehearse.py), so its empty one stays.
        if self.docker("volume","ls","-q","--filter",f"name=^{project}_agents-keys$"): self.docker("run","--rm","--pull","never","--network","none","--user","0","--cap-drop","ALL","--security-opt","no-new-privileges","-v",project+"_agents-keys:/keys","--entrypoint","rm",project+"-agents","-f","/keys/claude","/keys/claude.new")
        self.docker("network","rm",NET,inside=True)
    def off_names(self):
        for part in SCOPES:
            for name in self.fresh("agents-"+part)[1]: self.atlas(f"identities/{name}/revoke",{})
    def again(self):
        if not self.state(): raise Stop("The loop is not set up on this computer yet. Run this without --sign-in")
        self.signin(); p = next(x for x in self.atlas("overview")["providers"] if x["name"]=="claude")
        if p["paused"] and self.yes(f"Atlas paused Claude: {p['detail']}. Let it go on now?"): self.atlas("providers/claude/resume",dict(revision=p["revision"]))

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter); do = p.add_mutually_exclusive_group()
    do.add_argument("--look",action="store_true"); do.add_argument("--off",action="store_true"); do.add_argument("--sign-in",action="store_true"); a = p.parse_args(argv); it = Setup()
    try: (it.look if a.look else it.off if a.off else it.again if a.sign_in else it.run)()
    except Stop as e: sys.exit(f"\nStopped here: {e}.")
    except KeyboardInterrupt: sys.exit("\nStopped. Run it again to go on where it was")

if __name__=="__main__": main()
