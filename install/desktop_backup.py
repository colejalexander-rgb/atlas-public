"""Copies of the installed Atlas database on another disk of the Windows desktop. Standard library only.

  python install/desktop_backup.py run FOLDER      copy it while Atlas runs, check the copy, keep seven days and four weeks
      --unless-newer HOURS                         do nothing while the newest copy is younger, so an hourly task catches up
  python install/desktop_backup.py drill FOLDER    restore the newest copy to a temporary place and compare it
  python install/desktop_backup.py restore FOLDER  put the newest copy back into a stopped Atlas, with every limited sign-in and device
                                                   signed out. The replaced file stays beside it under a dated name
      --copy atlas-DATE.db                         for drill and restore: an older one instead of the newest
                                                   (atlas-DATE.before-update marks one from just before an update)
  python install/desktop_backup.py status FOLDER   say how old the newest good copy is. Exit code 1 after 48 hours

A failed run changes no earlier copy. A run that was killed leaves a folder named unfinished-, which a run a day later removes. linux/backup.py does the same with encryption on a Linux host.
The copies hold hashes and public keys, not sign-ins. A second disk does not protect against losing the whole computer.
"""
import argparse, contextlib, hashlib, json, os, re, shutil, sqlite3, subprocess, sys, tempfile, time
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"atlas"))
import recovery

PROJECT = "atlas"      # the Compose project, which names the container, the image and the volume
DAYS,WEEKS,MAX_HOURS = 7,4,48
UPDATES = 5      # the copies from just before this many updates stay, however many are made in a day
MARK = ".before-update"
DATA_WAIT = 3600      # seconds for a step that reads or writes the whole database, which takes longer every year
FEW = 10      # records of an app. So few are not worth a copy of their own
NAME = re.compile(r"atlas-(\d{8}-\d{6})\.db")
# Runs inside the container: one consistent copy, streamed out and not left behind.
STREAM = """
import contextlib,glob,os,shutil,sqlite3,sys,tempfile,time
from settings import database
for old in glob.glob('/state/copying-*'):      # a copy that was cut off by a power cut. It is as large as the database
    with contextlib.suppress(OSError):
        if time.time()-os.path.getmtime(old)>3600: os.remove(old)
with tempfile.NamedTemporaryFile(dir='/state',prefix='copying-') as f:
    a=sqlite3.connect('file:'+database()+'?mode=ro',uri=True); b=sqlite3.connect(f.name)
    a.backup(b); b.close(); a.close(); shutil.copyfileobj(open(f.name,'rb'),sys.stdout.buffer)
"""

# Runs in a container of its own on the volume. The old file gets a second, dated name and is then replaced in one step, so
# there is a database at every moment. A run that was stopped can be run again.
PUT = """
import atexit,os,shutil,sqlite3,sys
from settings import database
size,at=int(sys.argv[1]),sys.argv[2]; new='/state/restoring.db'; live=database(); old='/state/before-restore-'+at+'.db'
atexit.register(lambda:os.path.exists(new) and os.remove(new))      # half a file would keep a full disk full
with open(new,'wb') as f: shutil.copyfileobj(sys.stdin.buffer,f); f.flush(); os.fsync(f.fileno())
assert os.path.getsize(new)==size,'cut short'
if os.path.exists(live):
    c=sqlite3.connect(live)         # finishes a write that was cut off, so that one file holds everything
    try: c.execute('PRAGMA journal_mode=DELETE').fetchone(); c.execute('SELECT count(*) FROM sqlite_master').fetchone()
    except sqlite3.Error: pass      # a damaged file is kept as it is
    finally: c.close()
    os.link(live,old)               # refuses a name that is taken
    for end in ('-journal','-wal','-shm'):
        if os.path.exists(live+end): os.rename(live+end,old+end)
os.replace(new,live)
"""

def now(): return datetime.now(timezone.utc)
def docker():
    usual = Path(os.environ.get("LOCALAPPDATA",""))/"Programs/DockerDesktop/resources/bin/docker.exe"
    return shutil.which("docker") or str(usual)
def call(*args,wait=300,**kw):
    # A nightly run must not flash a window.
    done = subprocess.run([docker(),*args],stderr=subprocess.PIPE,timeout=wait,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),**kw)
    if done.returncode: raise RuntimeError("Docker refused: "+done.stderr.decode(errors="replace").strip()[-300:])
    return done.stdout
def fetch(into):
    with open(into,"wb") as f: call("exec",PROJECT+"-atlas-1","python","-c",STREAM,stdout=f,wait=DATA_WAIT)
def running(): return bool(call("ps","-q","--filter",f"volume={PROJECT}_state",stdout=subprocess.PIPE).strip())
def put(src):
    at = f"{now():%Y%m%d-%H%M%S}"
    with open(src,"rb") as f: call("run","--rm","-i","--network","none","-v",f"{PROJECT}_state:/state",PROJECT+"-atlas","python","-c",PUT,str(src.stat().st_size),at,stdin=f,stdout=subprocess.DEVNULL,wait=DATA_WAIT)
def facts(path):
    """What a good copy holds. Raises if it is not a whole Atlas database."""
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True)) as c:
        if c.execute("PRAGMA integrity_check").fetchone()!=("ok",): raise ValueError("The copy is damaged")
        tables = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        if not recovery.REQUIRED<=set(tables): raise ValueError("The copy is not a whole Atlas database")
        counts = {t:c.execute('SELECT count(*) FROM "'+t.replace('"','""')+'"').fetchone()[0] for t in tables}
    return dict(sha256=recovery.file_sha256(path),counts=counts)
def copies(folder):
    """The finished copies, newest first. Nothing else in the folder is ever looked at or removed."""
    return sorted((p for p in Path(folder).iterdir() if NAME.fullmatch(p.name) and p.with_suffix(".json").is_file()),reverse=True)
def when(path): return datetime.strptime(NAME.fullmatch(path.name)[1],"%Y%m%d-%H%M%S").replace(tzinfo=timezone.utc)
def past(found):
    """Those not dated in the future, which were made while the clock was wrong."""
    return [p for p in found if when(p)<=now()+timedelta(minutes=5)]
def fuller(found):
    """For each app, the newest copy that holds more than twice what the newest of all does, and so on from there. An app may have
    lost its records unseen."""
    held = lambda p,tables:sum(counted(p).get(t,0) for t in tables)
    for tables in recovery.APPS.values():
        most = max(held(found[0],tables),FEW/2)
        for p in found[1:]:
            if (n := held(p,tables))>2*most: most = n; yield p
def counted(path):
    try: return json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))["counts"]
    except (OSError,ValueError,KeyError): return {}
def spare(found):
    """Copies that are neither the newest of one of the last seven days that have one, nor of the last four weeks, nor fuller than
    the newest, nor from just before one of the last updates."""
    found = past(found); keep = set(fuller(found)) if found else set()
    keep |= set([p for p in found if p.with_suffix(MARK).is_file()][:UPDATES])
    for size,label in ((DAYS,lambda t:t.date()),(WEEKS,lambda t:t.isocalendar()[:2])):
        firsts = {}
        for p in found: firsts.setdefault(label(when(p)),p)
        keep |= set(list(firsts.values())[:size])
    return [p for p in found if p not in keep]

def fresh(folder,hours):
    """Whether the newest finished copy is younger than this. One dated more than some minutes in the future does not count: the clock was wrong."""
    found = past(copies(folder)) if Path(folder).is_dir() else []
    return bool(found) and now()-when(found[0])<timedelta(hours=hours)
def on_disk(*paths):
    """Make sure these have reached the disk, not only the computer's memory. A copy marked finished must survive a power cut."""
    for p in paths:
        if os.name=="nt" and Path(p).is_dir(): continue      # Windows gives no handle on a folder
        fd = os.open(p,os.O_RDONLY if Path(p).is_dir() else os.O_RDWR|getattr(os,"O_BINARY",0))
        try: os.fsync(fd)
        finally: os.close(fd)
def clear_unfinished(folder):
    """The working folders of runs that were killed, each as large as a copy. A day later none of them is still at work."""
    for p in Path(folder).glob("unfinished-*"):
        with contextlib.suppress(OSError):
            if p.is_dir() and not p.is_symlink() and time.time()-p.stat().st_mtime>86400: shutil.rmtree(p)
def add_line(path,said):
    """One more line for a log. A line that a power cut or a full disk left half written does not take this one with it."""
    with open(path,"a+b") as f:
        if f.seek(0,2):
            f.seek(-1,2)
            if f.read(1)!=b"\n": f.write(b"\n")
        f.write((json.dumps(said)+"\n").encode())
def run(folder):
    folder = Path(folder); folder.mkdir(parents=True,exist_ok=True); clear_unfinished(folder)
    name = f"atlas-{now():%Y%m%d-%H%M%S}"
    with tempfile.TemporaryDirectory(dir=folder,prefix="unfinished-") as d:
        part = Path(d)/"copy.db"; fetch(part); known = facts(part)
        note = Path(d)/"copy.json"; note.write_text(json.dumps(known,indent=1),encoding="utf-8")
        on_disk(part,note)
        os.rename(part,folder/(name+".db")); os.rename(note,folder/(name+".json"))      # the note last: it marks the copy as finished
        on_disk(folder)
    for p in spare(copies(folder)): p.with_suffix(".json").unlink(); p.with_suffix(MARK).unlink(missing_ok=True); p.unlink()
    return dict(copy=name+".db",rows=sum(known["counts"].values()),kept=len(copies(folder)))
def newest(folder):
    found = copies(folder) if Path(folder).is_dir() else []
    if not found: raise ValueError("There is no finished copy")
    return (past(found) or found)[0]
def mark(folder):
    """Says that the newest copy is the one from just before an update."""
    newest(folder).with_suffix(MARK).touch()
def chosen(folder,name=None):
    if not name: return newest(folder)
    return next((p for p in copies(folder) if p.name==name),None) or fail(f"There is no finished copy named {name}")
def fail(why): raise ValueError(why)
def unchanged(folder,name=None):
    src = chosen(folder,name); known = json.loads(src.with_suffix(".json").read_text(encoding="utf-8"))
    if facts(src)!=known: raise ValueError(src.name+" changed since it was made")
    return src,known
def restore(folder,name=None):
    src,_ = unchanged(folder,name)
    if running(): raise RuntimeError("Stop Atlas first: docker compose down, without -v")
    # Never the raw copy: a sign-in or device removed since then would work again.
    with tempfile.TemporaryDirectory() as d:
        safe = Path(d)/"restored.db"; recovery.check(src,safe); put(safe)
    return dict(copy=src.name,restored=True,signed_out="Every limited sign-in and device. Providers and agents are off")
def drill(folder,name=None):
    src,known = unchanged(folder,name)
    with tempfile.TemporaryDirectory() as d:
        back = recovery.check(src,Path(d)/"restored.db")["counts"]
    # The restore adds one line to the history, and drops what must not come back to life.
    wrong = [t for t,n in known["counts"].items() if t not in recovery.RESET and t!="sqlite_sequence" and back.get(t)!=n+(t=="audit")]
    if wrong: raise ValueError("The restored counts differ: "+", ".join(wrong))
    return dict(copy=src.name,tables=len(back),rows=sum(back.values()),matches=True)
def status(folder):
    src = newest(folder); hours = (now()-when(src))/timedelta(hours=1)
    return dict(copy=src.name,age_hours=round(hours,1),ok=0<=hours<=MAX_HOURS)

def main(args=None):
    global PROJECT
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("action",choices=["run","drill","restore","status"]); p.add_argument("folder",type=Path)
    p.add_argument("--project",default=PROJECT,help="another Compose project, such as atlas-rehearsal")
    p.add_argument("--unless-newer",type=float,metavar="HOURS",help="run only: no copy, and no line in the log, while the newest one is younger")
    p.add_argument("--copy",metavar="NAME",help="drill and restore only: this copy, such as atlas-20261231-030000.db, instead of the newest")
    a = p.parse_args(args); PROJECT = a.project
    if a.copy and a.action not in ("drill","restore"): p.error("--copy belongs to drill and restore")
    if a.unless_newer is not None and a.action!="run": p.error("--unless-newer belongs to run")
    with contextlib.suppress(OSError,ValueError,OverflowError):      # in doubt, make the copy
        if a.unless_newer is not None and fresh(a.folder,a.unless_newer):
            if sys.stdout: print("The newest copy is recent enough, so no new one was made")
            return 0
    try: said = dict(run=run,drill=drill,restore=restore,status=status)[a.action](a.folder,*([a.copy] if a.copy else []))
    except (OSError,RuntimeError,ValueError,sqlite3.Error,subprocess.SubprocessError) as e: said = dict(ok=False,error=str(e))
    said = dict(at=f"{now():%Y-%m-%d %H:%M} UTC",action=a.action,**{"ok":True,**said})
    if a.action!="status" and a.folder.is_dir():
        add_line(a.folder/"log.jsonl",said)
    if sys.stdout: print(json.dumps(said))      # there is none under pythonw
    return 0 if said["ok"] else 1
if __name__=="__main__": sys.exit(main())
