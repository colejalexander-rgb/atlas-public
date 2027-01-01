"""Encrypted Atlas backups with restic, plus a restore test. Run as root on the Linux host.

  backup.py init            create the repository once
  backup.py run             back up, then keep seven daily and four weekly copies
  backup.py drill           restore the newest copy to a temporary folder and compare it
  backup.py restore FILE    write the newest copy to a new file, with every identity signed out
  backup.py status          print the backup age. Exit code 1 if it is old or unknown
  backup.py units FOLDER    write the systemd schedule files, without installing them

Settings live in one JSON file, /etc/atlas-backup.json by default. See SETUP.md section 12.
An optional "include" maps a short name to a folder, such as {"homeassistant": "/srv/ha-config"}.
Its files are copied and checked with the database, and restored with their owner and group. Stop that app first, or point at its own export.
"""
import argparse, contextlib, fcntl, hashlib, json, os, re, shutil, sqlite3, subprocess, sys, tempfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
TAG = "atlas-data"
TAGS = ("--tag",TAG,"--tag","atlas-relay")   # copies made before 30 December 2026 carry the second one
DB,OLD_DB = "atlas.db","relay.db"            # an older installation keeps its file name
KEEP = ("--keep-daily","7","--keep-weekly","4")
MAX_HOURS = 48
# Runs inside the container: a consistent copy of the live database, streamed out and not left behind.
STREAM = """
import contextlib,glob,os,shutil,sqlite3,sys,tempfile,time
name=next((n for n in ('atlas.db','relay.db') if os.path.exists('/state/'+n)),'atlas.db')
for old in glob.glob('/state/copying-*'):      # a copy that was cut off by a power cut. It is as large as the database
    with contextlib.suppress(OSError):
        if time.time()-os.path.getmtime(old)>3600: os.remove(old)
with tempfile.NamedTemporaryFile(dir='/state',prefix='copying-') as f:
    a=sqlite3.connect('file:/state/'+name+'?mode=ro',uri=True); b=sqlite3.connect(f.name)
    a.backup(b); b.close(); shutil.copyfileobj(open(f.name,'rb'),sys.stdout.buffer)
"""
UNITS = {
"atlas-backup.service":"""[Unit]
Description=Atlas encrypted backup
After=docker.service

[Service]
Type=oneshot
UMask=0077
ExecStart=/usr/bin/python3 "{tool}" --config "{config}" run
""",
"atlas-backup.timer":"""[Unit]
Description=Nightly Atlas backup

[Timer]
OnCalendar=*-*-* 03:30:00
Persistent=true

[Install]
WantedBy=timers.target
""",
"atlas-backup-drill.service":"""[Unit]
Description=Atlas restore test
After=atlas-backup.service

[Service]
Type=oneshot
UMask=0077
ExecStart=/usr/bin/python3 "{tool}" --config "{config}" drill
""",
"atlas-backup-drill.timer":"""[Unit]
Description=Weekly Atlas restore test

[Timer]
OnCalendar=Sun *-*-* 04:30:00
Persistent=true

[Install]
WantedBy=timers.target
"""}

class Problem(Exception): pass

def stamp(): return datetime.now(timezone.utc).isoformat(timespec="seconds")

class Tool:
    def __init__(self,path):
        try: c = json.loads(Path(path).read_text())
        except (OSError,ValueError) as e: raise Problem(f"Cannot read settings {path}: {e}")
        need = {"repository","password_file","state"}
        if not need <= c.keys() or ("database" in c) == ("compose" in c):
            raise Problem("Settings need repository, password_file, state, and either compose (the atlas folder) or database (a file)")
        if not isinstance(c.get("include",{}),dict): raise Problem('include must map names to folders, such as {"homeassistant": "/srv/ha-config"}')
        self.c,self.state,self.repo = c,Path(c["state"]),c["repository"]
        self.file = self.state/"status.json"

    def load(self):
        try: return json.loads(self.file.read_text())
        except (OSError,ValueError): return dict(last_attempt=None,last_attempt_at=None,last_success_at=None,restore=None)
    def save(self,**fields):
        text = json.dumps({**self.load(),**fields},indent=1)
        tmp = self.file.with_suffix(".tmp")
        tmp.write_text(text)
        tmp.chmod(0o644)
        os.replace(tmp,self.file)

    def lock(self):
        self.state.mkdir(parents=True,exist_ok=True)
        # The host reporter reads the dates in status.json. Copies sit in private folders beside it.
        self.state.chmod(0o711)
        self.held = open(self.state/"lock","w")
        try: fcntl.flock(self.held,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError: raise Problem("Another backup or restore test is already running")
        # With the lock held, no run is under way. A working folder still here was left by one that was killed, with a whole copy in it.
        for left in self.state.glob("work-*"): shutil.rmtree(left,ignore_errors=True)

    def password(self):
        p = Path(self.c["password_file"])
        if not p.is_file(): raise Problem(f"Password file {p} is missing")
        if p.stat().st_mode & 0o077: raise Problem(f"Other users can read the password file. Run: chmod 600 {p}")
    def ready(self):
        self.password()
        if self.repo.startswith("/"):
            if not (Path(self.repo)/"config").is_file():
                raise Problem("The backup destination is not connected, or init has not been run there")
            self.separate(self.repo)
    def separate(self,path):
        if os.stat(path).st_dev==os.stat(self.state).st_dev and not self.c.get("allow_same_disk"):
            raise Problem("The destination is on the same disk as this server. Check that the backup drive is mounted")

    def restic(self,*args):
        r = subprocess.run(["restic","-r",self.repo,"--password-file",self.c["password_file"],*map(str,args)],capture_output=True,text=True)
        if r.returncode:
            # This text ends up in status.json, which other users can read. A repository address can hold a password.
            said = re.sub(r"://[^/\s]*@","://",(r.stderr.strip().splitlines() or ["no message"])[-1])
            raise Problem(f"restic {args[0]} failed: "+said[:300])
        return r.stdout

    def copy(self,dest):
        if "database" in self.c:
            src = Path(self.c["database"])
            if not src.is_file(): raise Problem("The Atlas database is missing")
            with closing(sqlite3.connect(src.resolve().as_uri()+"?mode=ro",uri=True)) as a, closing(sqlite3.connect(dest)) as b: a.backup(b)
        else:
            with open(dest,"wb") as f:
                r = subprocess.run(["docker","compose","exec","-T","atlas","python","-c",STREAM],cwd=self.c["compose"],stdout=f,stderr=subprocess.PIPE,text=True)
            if r.returncode: raise Problem("Could not copy the database out of the Atlas container. Is it running?")
        return facts(dest)
    def extras(self,into):
        """Copy the included folders beside the database. Links are kept as links, never followed.

        A copy made by root belongs to root, so who owned each file is returned with the hashes."""
        owners = {}
        for name,path in self.c.get("include",{}).items():
            if not re.fullmatch(r"[a-z0-9-]{1,32}",name): raise Problem(f"Include name {name!r} needs lower-case letters, digits or hyphens")
            if Path(path).is_symlink(): raise Problem(f"The included folder {name} is a link. Name the folder itself")
            if not Path(path).is_dir(): raise Problem(f"The included folder {name} is missing")
            owners[name] = owner(path)
            def note(folder,names):
                left = special(folder,names)
                for n in set(names)-set(left): owners[(Path(name)/Path(folder,n).relative_to(path)).as_posix()] = owner(Path(folder,n))
                return left
            shutil.copytree(path,into/name,symlinks=True,ignore=note)
        return hashes(into),owners

    def init(self):
        self.password()
        if self.repo.startswith("/"):
            path = Path(self.repo)
            if (path/"config").exists(): raise Problem("Already set up")
            if not path.parent.is_dir(): raise Problem("The backup destination is not connected")
            self.separate(path.parent)
        self.restic("init")
        return "Repository created. Save its password in your password manager now."

    def run(self):
        now = stamp()
        try:
            self.ready()
            self.restic("unlock")      # only a lock left by a run that was cut off. It would stop every later one
            with tempfile.TemporaryDirectory(dir=self.state,prefix="work-") as d:
                found = self.copy(Path(d)/DB)
                if self.c.get("include"): found["files"],found["owners"] = self.extras(Path(d)/"extra")
                (Path(d)/"facts.json").write_text(json.dumps(found))
                self.restic("backup","-q","--host","atlas","--tag",TAG,d)
            # Group by host only, so retention covers every nightly copy under either tag and nobody else's.
            self.restic("forget","-q","--host","atlas",*TAGS,"--group-by","host",*KEEP,"--prune")
            self.restic("check","-q")
        except (Problem,OSError,sqlite3.Error) as e:
            self.save(last_attempt="error",last_attempt_at=now,error=str(e)[:300])
            raise
        self.save(last_attempt="success",last_attempt_at=now,last_success_at=now,error=None,counts=found["counts"])
        return f"Backed up {sum(found['counts'].values())} rows"

    def newest(self,folder):
        """Restore the newest copy into folder and prove it matches what was backed up."""
        self.restic("restore","latest","--host","atlas",*TAGS,"--target",folder)
        # An included folder may hold its own atlas.db, always deeper than Atlas's.
        dbs = sorted((p for n in (DB,OLD_DB) for p in Path(folder).rglob(n)),key=lambda p:len(p.parts))
        if not dbs or (len(dbs)>1 and len(dbs[0].parts)==len(dbs[1].parts)): raise Problem("The newest copy does not hold one Atlas database")
        found,said = facts(dbs[0]),json.loads((dbs[0].parent/"facts.json").read_text())
        files,owners = said.pop("files",None),said.pop("owners",None)
        if found!=said: raise Problem("The restored database differs from the one backed up")
        if files is not None and hashes(dbs[0].parent/"extra")!=files: raise Problem("The restored files differ from the ones backed up")
        return dbs[0],found,owners
    def reopen(self,src,dest):
        sys.path.insert(0,str(HERE.parent/"atlas"))
        from recovery import check
        return check(src,dest)

    def drill(self):
        now = stamp()
        try:
            self.ready()
            self.restic("unlock")
            with tempfile.TemporaryDirectory(dir=self.state,prefix="work-") as d:
                self.restic("check","-q","--read-data")
                db,found,_ = self.newest(d)
                self.reopen(db,Path(d)/"trial.db")
        except (Problem,OSError,ValueError,sqlite3.Error) as e:
            self.save(restore=dict(result="error",at=now,error=str(e)[:300]))
            raise
        self.save(restore=dict(result="success",at=now,counts=found["counts"]))
        return f"Restore test passed: {sum(found['counts'].values())} rows match"

    def restore(self,dest):
        self.ready()
        # A check that was cut off must not stand in the way of the restore. If this fails, reading the copy says why.
        with contextlib.suppress(Problem,OSError): self.restic("unlock")
        folder = Path(str(dest)+"-folders")
        for p in (Path(dest),folder):
            if p.exists(): raise Problem(f"{p} already exists. Choose a new file")
        with tempfile.TemporaryDirectory(dir=self.state,prefix="work-") as d:
            db,_,owners = self.newest(d)
            self.reopen(db,dest)
            said,made,extra = f"Restored to {dest}. Every identity in it is signed out",False,db.parent/"extra"
            try:
                if extra.is_dir():
                    folder.mkdir(mode=0o700); made = True
                    shutil.copytree(extra,folder,symlinks=True,dirs_exist_ok=True)
                    said += f". The included folders are in {folder}"+give_back(extra,folder,owners)
            except BaseException:
                # Leave nothing half done, or a second try would be refused. Only what this run made is removed.
                if made: shutil.rmtree(folder,ignore_errors=True)
                Path(dest).unlink(missing_ok=True)
                raise
        return said

    def status(self):
        s = self.load()
        def age(at): return (datetime.now(timezone.utc)-datetime.fromisoformat(at)).total_seconds()/3600
        last,r = s["last_success_at"],s["restore"]
        old = last is None or not 0<=age(last)<=MAX_HOURS
        lines = ["Last backup: "+("unknown" if last is None else f"{last}, {age(last):.0f} hours ago"+(" (too old)" if old else "")),
                 "Last restore test: "+("never" if not r else f"{r['result']}, {r['at']}")]
        if s["last_attempt"]=="error": lines.append("Last attempt failed: "+str(s.get("error")))
        print("\n".join(lines))
        if old or s["last_attempt"]=="error" or (r and r["result"]!="success"): sys.exit(1)

def special(folder,names):
    """Pipes and sockets hold no data, and reading one would hang or fail the whole backup."""
    return [n for n in names if not (os.path.islink(p:=os.path.join(folder,n)) or os.path.isfile(p) or os.path.isdir(p))]

def owner(path):
    s = os.lstat(path)
    return [s.st_uid,s.st_gid]

def give_back(extra,folder,owners):
    """Set the recorded owner and group on every restored file. Returns what to tell the person if that was not possible."""
    if owners is None: return ". This copy does not record who owned them: set the owner by hand"
    if os.geteuid()!=0: return ". Their owners were not set: run it as root for that"
    for p in folder.rglob("*"):
        name = p.relative_to(folder).as_posix()
        if name not in owners: raise Problem(f"The copy does not record who owned {name}")
        try: os.lchown(p,*owners[name])   # a link itself, never the file it points to
        except OSError as e: raise Problem(f"Could not set the owner of {name}. Restore to a Linux disk: {e.strerror}")
        shutil.copystat(extra/name,p,follow_symlinks=False)   # changing the owner clears some permission bits
    return ""

def file_sha256(path):
    """Read in pieces: a database of some years is larger than the memory of a small computer."""
    with open(path,"rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()

def hashes(folder):
    """Every ordinary file below folder, by its relative path."""
    return {p.relative_to(folder).as_posix():file_sha256(p)
            for p in sorted(folder.rglob("*")) if p.is_file() and not p.is_symlink()}

def facts(path):
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True)) as c:
        if c.execute("PRAGMA integrity_check").fetchone()!=("ok",): raise Problem("The database copy is damaged")
        names = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
        if "tasks" not in names: raise Problem("This is not an Atlas database")
        counts = {n:c.execute('SELECT count(*) FROM "'+n.replace('"','""')+'"').fetchone()[0] for n in sorted(names)}
    return dict(sha256=file_sha256(path),counts=counts)

def units(folder,config):
    folder = Path(folder)
    folder.mkdir(parents=True,exist_ok=True)
    for name,text in UNITS.items():
        (folder/name).write_text(text.format(tool=HERE/"backup.py",config=Path(config).resolve()))
    return f"Wrote {len(UNITS)} files to {folder}. Nothing is scheduled yet"

def main():
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--config",default="/etc/atlas-backup.json")
    p.add_argument("action",choices=["init","run","drill","restore","status","units"])
    p.add_argument("target",nargs="?")
    a = p.parse_args()
    if (a.target is None) == (a.action in ("restore","units")): p.error("restore and units take one path, the others take none")
    os.umask(0o077)
    try:
        if a.action=="units": print(units(a.target,a.config)); return
        tool = Tool(a.config)
        if a.action=="status": tool.status(); return
        tool.lock()
        print(getattr(tool,a.action)(*([a.target] if a.target else [])))
    except (Problem,OSError,ValueError,sqlite3.Error) as e: sys.exit(f"{a.action} failed: {e}")

if __name__=="__main__": main()
