"""Bring back the records of one app from a copy, and keep what every other app holds now. Standard library only.

  python install/restore_app.py FOLDER APP --dry-run     say how many rows would go and come, and change nothing
  python install/restore_app.py FOLDER APP               do it, from the newest copy in FOLDER
      --copy atlas-YYYYMMDD-HHMMSS.db                    from this copy instead

APP is finance, job-search, gigcheck or burble. FOLDER is where desktop_backup.py keeps the copies. Stop Atlas first, with
docker compose down and never with -v, also for a trial. Sign-ins and devices stay as they are.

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
    with open(into,"wb") as f: backup.call("run","--rm","--pull","never","--network","none","-v",f"{backup.PROJECT}_state:/state:ro",backup.PROJECT+"-atlas","python","-c",READ,stdout=f)
def stopped():
    if backup.running(): raise RuntimeError("Stop Atlas first: docker compose down, without -v")
def chosen(folder,name=None):
    if name is None: return backup.newest(folder)
    found = [p for place in (folder,folder/KEPT) if place.is_dir() for p in backup.copies(place) if p.name==name]
    if not found: raise ValueError("There is no finished copy with that name")
    return found[0]
def keep(live,known,folder):
    """Keep this file as a finished copy, in the form that desktop_backup.py makes and checks."""
    folder.mkdir(exist_ok=True); name = f"atlas-{backup.now():%Y%m%d-%H%M%S}"
    if (folder/(name+".db")).exists(): raise RuntimeError("A copy of this second exists already. Try again")
    with tempfile.TemporaryDirectory(dir=folder,prefix="unfinished-") as d:
        part,note = Path(d)/"copy.db",Path(d)/"copy.json"; shutil.copyfile(live,part)
        if backup.facts(part)!=known: raise RuntimeError("The fresh copy is not the same as the database")
        note.write_text(json.dumps(known,indent=1),encoding="utf-8")
        os.rename(part,folder/(name+".db")); os.rename(note,folder/(name+".json"))
    return name+".db"

def restore(folder,app,name=None,trial=False):
    stopped()
    src = chosen(folder,name)      # before the fresh copy, which must not be taken for the newest one
    with tempfile.TemporaryDirectory() as d:
        live,new,after = (Path(d)/n for n in ("live.db","new.db","after.db"))
        read(live)
        try: known = backup.facts(live)
        except (ValueError,sqlite3.Error): raise RuntimeError("The whole database is damaged, not one app's records. Use desktop_backup.py restore") from None
        fresh = None if trial else keep(live,known,folder/KEPT)
        if backup.facts(src)!=json.loads(src.with_suffix(".json").read_text(encoding="utf-8")): raise ValueError(src.name+" changed since it was made")
        rows = recovery.one(live,src,app,new)
        if not trial:
            made = backup.facts(new)["sha256"]
            stopped()
            try:
                backup.put(new); read(after)
                if backup.facts(after)["sha256"]!=made: raise RuntimeError("The database is not the one that was put there")
            except Exception as e:
                raise Unsure(f"{e}. It is not certain which database is in place. Do not start Atlas yet. Run the same with --dry-run: when no row would go or come, it was done. {KEPT}/{fresh} holds everything from before") from e
    return dict(app=app,copy=src.name,fresh=fresh,rows=rows)

def words(done,trial):
    made = backup.when(Path(done["copy"])); hours = (backup.now()-made).total_seconds()/3600
    yield f"{'Trial, nothing was changed. This' if trial else 'Done. This'} is {done['app']} from {done['copy']}, made {made:%Y-%m-%d %H:%M} UTC, {hours:.0f} hours ago"
    moved = {table:n for table,n in done["rows"].items() if n["go"] or n["come"]}
    for table,n in moved.items(): yield f"  {table}: {n['go']} {'would go' if trial else 'went'}, {n['come']} {'would come' if trial else 'came'}, {n['stay']} the same"
    yield f"  {'The other' if moved else 'All'} {len(done['rows'])-len(moved)} tables of this app hold the same rows in both"
    if trial: yield "A row that changed since counts once as going and once as coming"
    else: yield f"The way back: --copy {done['fresh']}. Now start Atlas: docker compose up -d --wait"

def main(args=None):
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("folder",type=Path); p.add_argument("app",choices=sorted(recovery.APPS))
    p.add_argument("--copy",metavar="NAME",help="a copy in FOLDER or in its "+KEPT); p.add_argument("--dry-run",action="store_true",help="change nothing")
    p.add_argument("--project",default=backup.PROJECT,help="another Compose project, such as atlas-rehearsal")
    a = p.parse_args(args); backup.PROJECT = a.project
    try: done,error = restore(a.folder,a.app,a.copy,a.dry_run),None
    except Unsure as e: error = str(e)
    except (OSError,RuntimeError,ValueError,sqlite3.Error,subprocess.SubprocessError) as e: error = f"{e}. Nothing was changed"
    if not a.dry_run and a.folder.is_dir():
        said = dict(at=f"{backup.now():%Y-%m-%d %H:%M} UTC",action="restore-app",app=a.app,ok=not error,**(dict(error=error) if error else {k:done[k] for k in ("copy","fresh","rows")}))
        with contextlib.suppress(OSError), open(a.folder/"log.jsonl","a",encoding="utf-8") as f: f.write(json.dumps(said)+"\n")
    print(error or "\n".join(words(done,a.dry_run)))
    return 1 if error else 0
if __name__=="__main__": sys.exit(main())
