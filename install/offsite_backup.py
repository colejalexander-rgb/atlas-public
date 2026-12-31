"""An encrypted second home for the copies that desktop_backup.py makes, such as Google Drive. SAFE-02. It uses restic and rclone.

  python install/offsite_backup.py init                 ask for the password, then set up the encrypted place or connect to it
  python install/offsite_backup.py run D:\\AtlasBackup    send the newest finished copy if it is not there yet. Keeps seven days and four weeks
  python install/offsite_backup.py drill                bring the newest copy back to a temporary place and compare it
      --every DAYS                                      do nothing while the last test that passed is younger, so a daily task tries again
  python install/offsite_backup.py fetch NEW-FOLDER     bring a copy back, ready for "desktop_backup.py restore NEW-FOLDER"
      --copy atlas-DATE.db                              an older one instead of the newest
  python install/offsite_backup.py status               say which copies are there. Exit code 1 when the newest is over 48 hours old

  --ask            type or paste the password instead of reading the saved one. It proves that the password you kept works
  --repository     another place: an rclone address, or a folder, such as one downloaded from the Google Drive website

It reads the folder of copies and never writes there. The password file and rclone.conf stay in AtlasOffsite in your own user
folder, with log.jsonl. Without the password nobody can open the encrypted copies, and there is no way to reset it. HOST.md section 7.
"""
import argparse, contextlib, getpass, json, os, shutil, sqlite3, subprocess, sys, tempfile
from datetime import datetime, timedelta
from pathlib import Path, PureWindowsPath

sys.path.append(str(Path(__file__).resolve().parent.parent/"linux"))
import desktop_backup, dns_reporter
from desktop_backup import NAME, when

PLACE = "rclone:atlas-drive:AtlasEncrypted"
OURS = ("--host","atlas","--tag","atlas-offsite")
KEEP = ("--keep-daily",str(desktop_backup.DAYS),"--keep-weekly",str(desktop_backup.WEEKS))
SHORTEST = 20           # characters in a password
TEST_DAYS = 14          # Status wants a passed restore test at least this often
PAIR = 2                # files in a whole copy: the database and its record
WAIT = 3*3600           # seconds for one step. The first upload can be slow
NO_PLACE,WRONG = 10,12  # restic's exit codes for "nothing there" and "wrong password", since 0.17.1

class Refused(RuntimeError):
    def __init__(self,code,said): super().__init__(said); self.code = code

def program(name):
    links = Path(os.environ.get("LOCALAPPDATA",""))/"Microsoft/WinGet/Links"      # where winget puts them. A task may not have it in its path
    found = shutil.which(name) or shutil.which(name,path=str(links))
    if not found: raise RuntimeError(f"{name} is not installed. HOST.md section 7 says how")
    return found
def private(path,label):
    """The text of a file that nobody else on this computer may read."""
    try: return dns_reporter.secret(path,label)
    except SystemExit as e: raise RuntimeError(str(e.code).replace("AtlasReader","AtlasOffsite"))

class Place:
    """One encrypted place. The password is typed, or read from its file."""
    def __init__(self,address,home,password=None): self.address,self.home,self.typed = address,Path(home),password
    def environment(self):
        # Settings of another restic or rclone on this computer must not lead a copy elsewhere.
        env = {k:v for k,v in os.environ.items() if not k.upper().startswith(("RESTIC_","RCLONE_"))}
        env["RESTIC_PASSWORD"] = self.typed if self.typed is not None else private(self.home/"password","backup password")
        if self.address.startswith("rclone:"):
            conf = self.home/"rclone.conf"
            if not conf.is_file(): raise RuntimeError("Google Drive is not connected yet. HOST.md section 7 says how")
            private(conf,"Google Drive connection"); env["RCLONE_CONFIG"] = str(conf)
            # restic starts rclone by its name, and splits a full Windows path at every backslash.
            env["PATH"] = str(Path(program("rclone")).parent)+os.pathsep+env.get("PATH","")
        return env
    def restic(self,*args,cwd=None):
        done = subprocess.run([program("restic"),"-r",self.address,"--retry-lock","10m",*map(str,args)],env=self.environment(),cwd=cwd,stdin=subprocess.DEVNULL,
            capture_output=True,timeout=WAIT,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))      # a run in the background must not flash a window
        if done.returncode:
            said,conf = done.stderr.decode(errors="replace").strip(),self.home/"rclone.conf"
            if "invalid_grant" in said or "token expired" in said: said = f'Google no longer accepts the connection. Run: rclone config reconnect atlas-drive: --config "{conf}"'
            elif done.returncode==WRONG: said = "The password does not open the encrypted copies"
            elif done.returncode==NO_PLACE: said = "There are no encrypted copies at this place"+("" if self.address.startswith("rclone:") else ". Name the folder that itself holds config, data, keys and snapshots")
            raise Refused(done.returncode,f"{said[-400:] or "It was stopped"} (restic {args[0]})")
        return done.stdout.decode(errors="replace")
    def there(self):
        """(name, time, restic's id, whether it is whole). When restic cannot read one of the two files it still keeps the other."""
        found = []
        for s in json.loads(self.restic("snapshots","--json",*OURS)) or []:
            for name in {PureWindowsPath(path).stem+".db" for path in s["paths"]}:      # reads both kinds of slash. Either file may be the one that is missing
                if NAME.fullmatch(name): found.append((name,when(Path(name)),s["id"],s.get("summary",{}).get("total_files_processed")==PAIR))
        return sorted(found,reverse=True)
    def copies(self): return [c[:3] for c in self.there() if c[3]]

    def init(self):
        with contextlib.suppress(FileNotFoundError):
            if (self.home/"password").stat().st_size: raise ValueError(f"A password is already saved in {self.home}. Nothing was changed")
        try: self.restic("cat","config"); new = False
        except Refused as e:
            if e.code!=NO_PLACE: raise
            new = True
        if new and sys.stdout: print("No encrypted copies were found there, so a new place will be made. If you already have some, stop now with Ctrl and C")
        if new and self.typed!=ask("The same password once more, copied again from where you keep it: "): raise ValueError("The two were not the same. Nothing was set up")
        # The file first: a place without a saved password would only fail later, when nobody looks.
        self.home.mkdir(parents=True,exist_ok=True,mode=0o700); file = self.home/"password"
        with os.fdopen(os.open(file,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600),"w",encoding="utf-8"): pass
        try:
            private(file,"backup password"); file.write_text(self.typed,encoding="utf-8")
            if new: self.restic("init")
        except BaseException: file.unlink(missing_ok=True); raise
        return dict(set_up="new" if new else "connected to the copies already there")
    def run(self,folder):
        src = current([(p,when(p)) for p in desktop_backup.copies(folder)] if Path(folder).is_dir() else [])[0]
        there = src.name in {c[0] for c in self.copies()}; before = last(self.home,"run",default=dict(ok=False))
        # A run that was killed wrote nothing, so the last line must be about this very copy.
        if there and before["ok"] and before.get("copy")==src.name: return None
        self.restic("unlock")      # only a lock left by a run that was cut off
        if not there:
            # A damaged copy never leaves the computer.
            if desktop_backup.facts(src)!=json.loads(src.with_suffix(".json").read_text(encoding="utf-8")): raise ValueError(src.name+" changed since it was made")
            # Dated as the copy itself, so that ages and the days to keep are those of the records in it.
            self.restic("backup","-q",*OURS,"--time",f"{when(src).astimezone():%Y-%m-%d %H:%M:%S}",src.name,src.with_suffix(".json").name,cwd=folder)
            for name,_,ident,whole in self.there():
                if not whole: self.restic("forget","-q",ident)
            if src.name not in {c[0] for c in self.copies()}: raise RuntimeError(src.name+" did not arrive whole")
        self.restic("check","-q")      # before anything older is removed
        # By host alone: each copy has names of its own, and would otherwise be a group of its own and stay for ever.
        self.restic("forget","-q",*OURS,"--group-by","host",*KEEP,"--prune")
        kept = [c[0] for c in self.copies()]
        # Enough copies dated in the future would push every new one out. They are not deleted here: this clock may be the wrong one.
        if src.name not in kept: raise RuntimeError(src.name+" was pushed out by copies with a later date. Check the clock, and see status for their names")
        return dict(copy=src.name,made=when(src).isoformat(),kept=len(kept))
    def fetch(self,into,name=None):
        into = Path(into); found = self.copies()
        if into.exists() and (not into.is_dir() or any(into.iterdir())): raise ValueError(f"{into} already holds something. Name a new folder")
        chosen = next((c for c in found if c[0]==name),None) if name else current(found)
        if not chosen: raise ValueError("That copy is not there. status lists them")
        into.mkdir(parents=True,exist_ok=True,mode=0o700)
        self.restic("restore",chosen[2],"--target",into.resolve(),"--no-cache"); desktop_backup.unchanged(into)
        return dict(copy=chosen[0],folder=str(into),matches=True)
    def drill(self):
        self.restic("unlock"); self.restic("check","-q","--read-data")
        with tempfile.TemporaryDirectory() as d: self.fetch(Path(d)/"copy"); return desktop_backup.drill(Path(d)/"copy")
    def status(self):
        found = self.copies(); newest = current(found)
        hours = (desktop_backup.now()-newest[1])/timedelta(hours=1)
        return dict(copy=newest[0],age_hours=round(hours,1),copies=[n for n,_,_ in found],ok=0<=hours<=desktop_backup.MAX_HOURS)

def current(found):
    """The newest of these, by the time in second place. One dated in the future was made while the clock was wrong."""
    if not found: raise ValueError("There is no finished copy there")
    for c in found:
        if c[1]<=desktop_backup.now()+timedelta(minutes=5): return c
    raise ValueError("Every copy there is dated in the future. Check the clock of this computer")
def ask(prompt):
    said = getpass.getpass(prompt).strip()
    if not said.isascii(): raise ValueError("Use only plain letters, digits, spaces and signs, so that it can be typed on any keyboard")
    if any(ord(x)<32 for x in said): raise ValueError("That was not pasted as text. In this window, paste with the right mouse button")
    return said
def lines(home):
    """The log from its end. A line cut off by a power cut is skipped."""
    try: found = (Path(home)/"log.jsonl").read_text(encoding="utf-8",errors="replace").splitlines()
    except FileNotFoundError: return
    for line in reversed(found):
        with contextlib.suppress(ValueError,KeyError,TypeError,RecursionError):
            said = json.loads(line); said["action"],said["ok"]; yield said
def last(home,action,ok=None,default=None):
    return next((s for s in lines(home) if s["action"]==action and ok in (None,s["ok"])),default)
def tested(home,days):
    passed = last(home,"drill",ok=True)
    return bool(passed) and timedelta(0)<=desktop_backup.now().replace(tzinfo=None)-datetime.strptime(passed["at"],"%Y-%m-%d %H:%M UTC")<timedelta(days=days)
def healthy(home):
    """For Status: a copy no older than 48 hours has arrived, the last restore test passed, and one passed in the last two weeks."""
    arrived = last(home,"run",ok=True)
    if not arrived or not last(home,"drill",default=arrived)["ok"]: return False
    first = [s for s in lines(home) if s["action"]=="run" and s["ok"]][-1]      # a new set-up has as long for its first test
    if not tested(home,TEST_DAYS) and desktop_backup.now()-datetime.fromisoformat(first["made"])>timedelta(days=TEST_DAYS): return False
    return timedelta(0)<=desktop_backup.now()-datetime.fromisoformat(arrived["made"])<=timedelta(hours=desktop_backup.MAX_HOURS)

def main(args=None):
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("action",choices=["init","run","drill","fetch","status"]); p.add_argument("folder",type=Path,nargs="?")
    p.add_argument("--repository",default=PLACE); p.add_argument("--home",type=Path,default=Path.home()/"AtlasOffsite")
    p.add_argument("--ask",action="store_true"); p.add_argument("--copy")
    p.add_argument("--every",type=float,metavar="DAYS")
    a = p.parse_args(args)
    if (a.folder is None)==(a.action in ("run","fetch")): p.error("run and fetch take one folder, the others take none")
    if a.copy and a.action!="fetch": p.error("--copy belongs to fetch")
    if a.every is not None and a.action!="drill": p.error("--every belongs to drill")
    with contextlib.suppress(OSError,ValueError,KeyError,OverflowError):      # in doubt, test
        if a.every is not None and tested(a.home,a.every):
            if sys.stdout: print("The last restore test is recent enough")
            return 0
    try:
        typed = ask("The backup password, from where you keep it: ") if a.ask or a.action=="init" else None
        if a.action=="init" and len(typed)<SHORTEST: raise ValueError(f"Use a password of at least {SHORTEST} characters, made by your password manager")
        place = Place(a.repository,a.home,typed)
        said = place.run(a.folder) if a.action=="run" else place.fetch(a.folder,a.copy) if a.action=="fetch" else getattr(place,a.action)()
    except (OSError,RuntimeError,ValueError,KeyError,sqlite3.Error,subprocess.SubprocessError) as e: said = dict(ok=False,error=str(e))
    if said is None:
        if sys.stdout: print("The newest copy is already there")
        return 0
    said = dict(at=f"{desktop_backup.now():%Y-%m-%d %H:%M} UTC",action=a.action,**{"ok":True,**said})
    # A trial at another place must not make Status believe that the usual one is fine.
    if a.action in ("run","drill") and a.repository==PLACE and a.home.is_dir():
        with open(a.home/"log.jsonl","a",encoding="utf-8") as f: f.write(json.dumps(said)+"\n")
    if sys.stdout: print(json.dumps(said))      # there is none under pythonw
    return 0 if said["ok"] else 1
if __name__=="__main__": sys.exit(main())
