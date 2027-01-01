"""Bring back the records of one app from a copy, and keep what every other app holds now. Standard library only.

  python install/restore_app.py FOLDER APP --dry-run     say how many rows would go and come, and change nothing
  python install/restore_app.py FOLDER APP               do it, from the newest copy in FOLDER
      --copy atlas-YYYYMMDD-HHMMSS.db                    from this copy instead

APP is finance, job-search, gigcheck, burble, food, resale or income. FOLDER is where desktop_backup.py keeps the copies. Stop Atlas first, also for
a trial: docker compose down, never with -v, in the folder atlas. Sign-ins and devices stay as they are.

Before it changes anything it keeps a copy of everything in FOLDER/before-one-app. Those copies are never the newest one by
themselves and are never removed. To go back, run it again with --copy and the name it gave. The replaced database also stays
beside the new one, as before-restore-DATE.db.
"""
import argparse, contextlib, json, os, shutil, sqlite3, subprocess, sys, tempfile
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
import desktop_backup as backup
from desktop_backup import recovery

KEPT = "before-one-app"
HOME = Path(__file__).resolve().parent.parent/"atlas"      # docker compose means another, empty Atlas in the folder above it
# Runs in a container of its own that can only read the volume. A write that was cut off is finished in the container's own copy.
READ = """
import os,shutil,sqlite3,sys,tempfile
from settings import database
live=database()
with tempfile.TemporaryDirectory() as d:
    mine=d+'/live.db'; shutil.copyfile(live,mine); cut=[end for end in ('-journal','-wal') if os.path.exists(live+end)]
    for end in cut: shutil.copyfile(live+end,mine+end)
    if cut: c=sqlite3.connect(mine); c.execute('PRAGMA journal_mode=DELETE').fetchone(); c.execute('SELECT count(*) FROM sqlite_master').fetchone(); c.close()
    with open(mine,'rb') as f: shutil.copyfileobj(f,sys.stdout.buffer)
"""

class Unsure(RuntimeError): pass      # raised once the database may have been replaced

def read(into):
    """The database of a stopped Atlas."""
    with open(into,"wb") as f: backup.call("run","--rm","--pull","never","--network","none","-v",f"{backup.PROJECT}_state:/state:ro",backup.PROJECT+"-atlas","python","-c",READ,stdout=f,wait=backup.DATA_WAIT)
def stopped():
    if backup.running(): raise RuntimeError(f"Stop Atlas first: docker compose down, without -v, in {HOME}")
def chosen(folder,name=None):
    if name is None: return backup.newest(folder)
    found = [p for place in (folder,folder/KEPT) if place.is_dir() for p in backup.copies(place) if p.name==name]
    if not found: raise ValueError("There is no finished copy with that name")
    return found[0]
def keep(live,known,folder):
    """Keep this file as a finished copy, in the form that desktop_backup.py makes and checks."""
    folder.mkdir(exist_ok=True); backup.clear_unfinished(folder); name = f"atlas-{backup.now():%Y%m%d-%H%M%S}"
    if (folder/(name+".db")).exists(): raise RuntimeError("A copy of this second exists already. Try again")
    with tempfile.TemporaryDirectory(dir=folder,prefix="unfinished-") as d:
        part,note = Path(d)/"copy.db",Path(d)/"copy.json"; shutil.copyfile(live,part)
        if backup.facts(part)!=known: raise RuntimeError("The fresh copy is not the same as the database")
        note.write_text(json.dumps(known,indent=1),encoding="utf-8")
        backup.on_disk(part,note)
        os.rename(part,folder/(name+".db")); os.rename(note,folder/(name+".json"))
        backup.on_disk(folder)
    return name+".db"

def reason(e):
    """What went wrong, in words of our own where the error's could be long or repeat a record."""
    if isinstance(e,subprocess.TimeoutExpired): return "Docker did not finish in time"
    if isinstance(e,sqlite3.Error):
        code = getattr(e,"sqlite_errorname",None) or type(e).__name__
        return "There is no room left on the disk" if code=="SQLITE_FULL" else f"The new file could not be made ({code})"
    if isinstance(e,KeyboardInterrupt): return "Interrupted"
    return str(e) or type(e).__name__

def restore(folder,app,name=None,trial=False):
    stopped()
    src,fresh,begun = chosen(folder,name),None,False
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            live,new,again,after = (Path(d)/n for n in ("live.db","new.db","again.db","after.db"))
            read(live)
            try: known = backup.facts(live)
            except (ValueError,sqlite3.Error): raise RuntimeError("The database could not be read as a whole. Try again. If it says the same, the damage is not in one app's records alone, and desktop_backup.py restore is the way") from None
            try: good = backup.facts(src)==json.loads(src.with_suffix(".json").read_text(encoding="utf-8"))
            except (ValueError,sqlite3.Error): raise ValueError(src.name+" or its .json is damaged. Your own records are not touched. Choose another copy with --copy") from None
            if not good: raise ValueError(src.name+" changed since it was made. Choose another copy with --copy")
            rows = recovery.one(live,src,app,new); made = backup.facts(new)["sha256"]
            if not trial:
                fresh = keep(live,known,folder/KEPT)
                stopped(); read(again)
                if backup.facts(again)!=known: raise RuntimeError("Atlas was started meanwhile and its database changed. Stop it and run this again")
                stopped()
                begun = True; backup.put(new); read(after)
                if backup.facts(after)["sha256"]!=made: raise RuntimeError("The database is not the one that was put there")
    except BaseException as e:
        if not begun: raise
        raise Unsure(f"{reason(e)}. It is NOT certain which records are in place. Do not start Atlas yet. Wait a few minutes and run the same with --dry-run, later again if it says to stop Atlas. When no row would go or come, it was done. Otherwise run it again. {KEPT}/{fresh} holds everything from before") from e
    return dict(app=app,copy=src.name,fresh=fresh,rows=rows,left=d if Path(d).exists() else None)

def words(done,trial):
    made = backup.when(Path(done["copy"])); hours = (backup.now()-made).total_seconds()/3600
    yield f"{'Trial, nothing was changed. This' if trial else 'Done. This'} is {done['app']} from {done['copy']}, made {made:%Y-%m-%d %H:%M} UTC, {hours:.0f} hours ago"
    moved = {table:n for table,n in done["rows"].items() if n["go"] or n["come"]}
    for table,n in moved.items(): yield f"  {table}: {n['go']} {'would go' if trial else 'went'}, {n['come']} {'would come' if trial else 'came'}, {n['stay']} the same"
    yield f"  Tables with the same rows in both: {len(done['rows'])-len(moved)} of {len(done['rows'])}"
    if done["left"]: yield f"Another program holds a file in {done['left']}, so a whole copy of the database may still be there. Delete that folder"
    if trial: yield "A row that changed since counts once as going and once as coming"
    else: yield f"The way back: --copy {done['fresh']}. Now start Atlas in {HOME}: docker compose up -d --wait"

def main(args=None):
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder",type=Path); p.add_argument("app",choices=sorted(recovery.APPS))
    p.add_argument("--copy",metavar="NAME",help="a copy in FOLDER or in its "+KEPT); p.add_argument("--dry-run",action="store_true",help="change nothing")
    p.add_argument("--project",default=backup.PROJECT,help="another Compose project, such as atlas-rehearsal")
    a = p.parse_args(args); backup.PROJECT = a.project
    try: done,error = restore(a.folder,a.app,a.copy,a.dry_run),None
    except Unsure as e: error = str(e)
    except (OSError,RuntimeError,ValueError,sqlite3.Error,subprocess.SubprocessError,KeyboardInterrupt) as e: error = f"{reason(e)}. Nothing was changed"
    if not a.dry_run and a.folder.is_dir():
        said = dict(at=f"{backup.now():%Y-%m-%d %H:%M} UTC",action="restore-app",app=a.app,ok=not error,**(dict(error=error) if error else {k:done[k] for k in ("copy","fresh","rows")}))
        with contextlib.suppress(OSError): backup.add_line(a.folder/"log.jsonl",said)
    print(error or "\n".join(words(done,a.dry_run)))
    return 1 if error else 0
if __name__=="__main__": sys.exit(main())
