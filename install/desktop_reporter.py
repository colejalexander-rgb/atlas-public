"""Send the Windows desktop's processor, memory, disk, time since start, three services and backup age to Atlas. SAFE-01.

  python install/desktop_reporter.py --backup D:\\AtlasBackup --drive C:\\ --drive D:\\ --print
  python install/desktop_reporter.py --backup D:\\AtlasBackup --drive C:\\ --drive D:\\ --live

It reads only, and its sign-in needs the "report" scope, which can do nothing else in Atlas. Readings are marked as sample
data unless --live is given and Atlas has ATLAS_LIVE_STATUS=on. Anything that cannot be read is sent as missing, never as
zero. No file name, folder or error text is sent. Standard library only. HOST.md section 9 has the task that runs it.
It keeps log.txt and seen.json beside the token file, and writes nothing in the backup folder.
"""
import argparse, ctypes, json, os, shutil, subprocess, sys, time, uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent/"linux"))      # behind atlas/, which has a usage.py of its own
import desktop_backup, dns_reporter, offsite_backup, reporter
from changes_reader import note

EVERY = 5*60            # how often the task runs
MAX_AGE = 15            # minutes after which Atlas no longer believes a reading
SETTLE = 15*60          # after a start, how long a service that does not run yet is left out
GAP = 15*60             # a longer pause between two runs means the computer was off, asleep or signed out
FAILED_AFTER = 30       # hours: a failed run is told only when the newest copy is older than this
WAIT = 20               # seconds for one command

class Memory(ctypes.Structure):      # MEMORYSTATUSEX
    _fields_ = [("length",ctypes.c_uint32),("load",ctypes.c_uint32),
                *((name,ctypes.c_uint64) for name in ("total","free","page_total","page_free","virtual_total","virtual_free","extended"))]

# ─── What Windows is asked. Tests put made-up answers in place of these ────────
def kernel32(): return ctypes.windll.kernel32
def system_times():
    """(idle, kernel, user) since the start, over all processors. The kernel time holds the idle time too."""
    found = [ctypes.c_uint64() for _ in range(3)]
    if not kernel32().GetSystemTimes(*map(ctypes.byref,found)): raise OSError("no processor times")
    return tuple(x.value for x in found)
def memory_status():
    """(total, free) bytes."""
    m = Memory(length=ctypes.sizeof(Memory))
    if not kernel32().GlobalMemoryStatusEx(ctypes.byref(m)): raise OSError("no memory figures")
    return m.total,m.free
def tick_count():
    """Milliseconds since Windows started. A shutdown with Fast Startup on does not set it back."""
    read = kernel32().GetTickCount64; read.restype = ctypes.c_uint64
    return read()
def command(*args):
    return subprocess.run(args,stdin=subprocess.DEVNULL,capture_output=True,timeout=WAIT,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
def tool(name):
    """A program of Windows itself, by its full path, so that no file of the same name elsewhere is run."""
    return os.path.join(os.environ.get("SystemRoot",r"C:\Windows"),"System32",name)

# ─── The figures ─────────────────────────────────────────────────────────────
def attempt(read):
    """A value that cannot be read is missing. It must never stop the rest of the reading."""
    try: return read()
    except (OSError,ValueError,KeyError,TypeError,AttributeError,ZeroDivisionError,OverflowError,subprocess.SubprocessError): return None
def percent(part,whole): return round(min(100,max(0,100*part/whole)),1)
def cpu():
    idle,kernel,user = system_times()
    time.sleep(.5)
    idle2,kernel2,user2 = system_times()
    total = kernel2+user2-kernel-user
    return percent(total-(idle2-idle),total)
def memory():
    total,free = memory_status()
    return percent(total-free,total)
def uptime(): return int(tick_count()//1000)
def disk(drives):
    """The fullest of the named drives. When one cannot be read, a lower figure from the others would close its alarm,
    so then only a figure that raises the alarm itself is sent."""
    found,unread = [],False
    for drive in drives:
        u = attempt(lambda:shutil.disk_usage(drive))
        full = u and attempt(lambda:percent(u.used,u.used+u.free))
        if full is None: unread = True
        else: found.append(full)
    if not found or unread and max(found)<90: return None
    return max(found)

def docker():
    # One that does not answer in time counts as not read: Atlas runs in this same Docker, so a busy moment is no stop.
    return "running" if command(desktop_backup.docker(),"version").returncode==0 else "stopped"
def tailscale():
    done = command(tool("sc.exe"),"query","Tailscale")
    if done.returncode not in (0,1060): raise OSError("sc gave no answer")      # 1060: there is no such service
    return "running" if done.returncode==0 and b"RUNNING" in done.stdout else "stopped"
def google_drive():
    done = command(tool("tasklist.exe"),"/FI","IMAGENAME eq GoogleDriveFS.exe","/NH")
    if done.returncode: raise OSError("tasklist gave no answer")
    return "running" if b"googledrivefs.exe" in done.stdout.lower() else "stopped"
def services(young,offsite=None):
    asked = [("docker",docker),("tailscale",tailscale),("google-drive",google_drive)]
    # Told as a service, so that an old or failed encrypted copy shows on Status like anything else that stopped working. A log that
    # cannot be read counts as a problem, because leaving it out would look as if all were well.
    if offsite: asked.append(("encrypted-copy",lambda:"running" if attempt(lambda:offsite_backup.healthy(offsite)) else "unhealthy"))
    out = []
    for name,read in asked:
        state = attempt(read)
        if state is None or young and state!="running": continue
        out.append(dict(name=name,state=state))
    return out

def backup(folder):
    """The backup part of a reading, by SAFE-3, from the copies and from log.jsonl. Dates and results only."""
    folder = Path(folder)
    copies = desktop_backup.copies(folder) if folder.is_dir() else []
    made = desktop_backup.when(desktop_backup.newest(folder)) if copies else None
    try: lines = (folder/"log.jsonl").read_text(encoding="utf-8",errors="replace").splitlines()
    except FileNotFoundError: lines = []
    last_run = tested = None
    for line in reversed(lines):                                  # from the end. A line cut off by a power cut is skipped
        try:
            said = json.loads(line); action,ok = said["action"],said["ok"] is True
            if action=="drill" and tested is None and ok and said["matches"] is True:
                tested = datetime.strptime(said["at"],"%Y-%m-%d %H:%M UTC").replace(tzinfo=timezone.utc)
        except (ValueError,KeyError,TypeError,RecursionError): continue
        if action=="run" and last_run is None: last_run = ok
        if last_run is not None and tested: break
    failed = made is None or last_run is False and desktop_backup.now()-made>timedelta(hours=FAILED_AFTER)
    return dict(result="error" if failed else "success",completed_at=made and made.isoformat(),target_hours=desktop_backup.MAX_HOURS,
                restore_verified=tested is not None,restore_at=tested and tested.isoformat())

# ─── Since when the computer has been up ─────────────────────────────────────
def seen(path,now):
    """How long this run of runs has lasted, in seconds, and what to remember for the next one. None when nothing is known.
    Windows counts its own time on through a shutdown with Fast Startup and through a sign-out, after which Docker and
    Google Drive start again. A long pause between two runs is taken as such a start."""
    try:
        old = json.loads(Path(path).read_text(encoding="utf-8")); since,last = old["since"],float(old["last"])
        if since is not None: since = float(since)
    except (OSError,ValueError,KeyError,TypeError,OverflowError): return None,dict(since=None,last=now)
    if not -60<=now-last<=GAP: since = now
    age = None if since is None or since>now+60 else max(0,now-since)
    return age,dict(since=since,last=now)

def backup_part(folder):
    """Another program can hold a file for a moment, and a missing part raises two alarms on Status, so try twice."""
    found = attempt(lambda:backup(folder))
    if found is None: time.sleep(1); found = attempt(lambda:backup(folder))
    return found
def reading(a,young_for=None):
    up = attempt(uptime)
    since = [s for s in (up,young_for) if s is not None]
    at = desktop_backup.now().isoformat()
    payload = dict(condition="up",cpu_pct=attempt(cpu),memory_pct=attempt(memory),disk_pct=disk(a.drive),uptime_s=up,
        services=services(bool(since) and min(since)<SETTLE,a.offsite),
        backup=backup_part(a.backup) if a.backup else None)
    return dict(id=a.id,kind="host",simulated=not a.live,mode="active",last_attempt="success",last_attempt_at=at,
                last_success_at=at,max_age_minutes=MAX_AGE,payload=payload)

REFUSED = {"401":"Atlas no longer accepts this sign-in. A restore signs every limited sign-in out. Make a new one, as in HOST.md section 9",
           "403":"Atlas refused the reading. Either live readings are switched off, or this sign-in may not send readings under this name"}
def options(argv):
    home = Path.home()/"AtlasStatus"
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--id",default="desktop",help="the name shown in Atlas")
    p.add_argument("--token-file",default=str(home/"token"),help="the reporter's own sign-in")
    p.add_argument("--backup",help="the folder that desktop_backup.py copies into")
    p.add_argument("--offsite",nargs="?",const=str(Path.home()/"AtlasOffsite"),help="also tell whether offsite_backup.py is up to date. Its folder, if not the usual one")
    p.add_argument("--drive",action="append",default=[],help="a drive to watch, such as C:\\. Repeatable, and the fullest is sent")
    p.add_argument("--base",default="http://127.0.0.1:8876",help="Atlas's address")
    p.add_argument("--live",action="store_true",help="mark the reading as real, not sample data")
    p.add_argument("--print",action="store_true",help="show the reading without sending it")
    return p.parse_args(argv)
def work(a):
    """One run. Gives the line for the log."""
    state = Path(a.token_file).with_name("seen.json")
    age,keep = seen(state,desktop_backup.now().timestamp())
    if a.print: print(json.dumps(reading(a,age),indent=1)); return None
    try: token = dns_reporter.secret(a.token_file,"token")
    except SystemExit as e: sys.exit(str(e.code).replace("AtlasReader","AtlasStatus"))      # it names the other reader's folder
    # Before anything can fail, so that a run while Atlas is away still counts as a run.
    try: state.write_text(json.dumps(keep),encoding="utf-8")
    except OSError: pass
    body = reading(a,age)
    try: reporter.send(a.base,token,dict(request_id=uuid.uuid4().hex,reading=body))
    except reporter.Refused as e: sys.exit(REFUSED.get(str(e.code).rsplit(" ",1)[-1],str(e.code)))
    part = body["payload"]["backup"]
    return f"Told Atlas: {len(body['payload']['services'])} services, last backup "+(part["result"] if part else "not read")
def main(argv=None):
    a = options(argv)
    # pythonw shows nothing, so the log is where a run says how it ended. --print writes nothing.
    log = None if a.print else Path(a.token_file).with_name("log.txt")
    try: said = work(a)
    except SystemExit as e:
        if log and e.code: note(log,f"Failed: {e.code}")
        raise
    except Exception as e:
        if log: note(log,f"Failed: {type(e).__name__}")
        raise
    if log: note(log,said)
if __name__=="__main__": main()
