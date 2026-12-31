"""What a version of Atlas does to a database, tried on a copy, and whether an installed one is whole. UPDATE-01.

  python trial.py start < COPY    start Atlas on the copy as the server would, and say whether that changed a table or a row
  python trial.py look            the installed database: whole or not, and how many records each app has

install/updater.py runs both inside the image. They print names of tables and counts, never a record.
A trial lasts two seconds. Of the installed settings it has only those that decide what a start clears (NEEDED in the updater),
so it does not see what only a set-up Atlas does later.
"""
import asyncio, hashlib, json, os, shutil, sqlite3, sys, tempfile
from contextlib import closing
from pathlib import Path

def state(path):
    """The shape of the database, and one digest for the rows of each table."""
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True)) as c:
        c.text_factory = bytes      # a text that cannot be read must not stop the look
        shape = sorted(map(repr,c.execute("SELECT type,name,tbl_name,sql FROM sqlite_master")))
        rows = {}
        for name, in c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall():
            name = name.decode(); digest = hashlib.sha256()
            for row in c.execute('SELECT * FROM "'+name.replace('"','""')+'"'): digest.update(repr(row).encode())
            rows[name] = digest.hexdigest()
    return shape,rows
def start(path):
    before = state(path); os.environ["ATLAS_DB"] = str(path)
    import app
    async def run():
        async with app.app.router.lifespan_context(app.app): await asyncio.sleep(2)      # as the server does it, first turns of the timed jobs included
    asyncio.run(run())
    after = state(path)
    return dict(shape=before[0]!=after[0],tables=sorted(t for t in {*before[1],*after[1]} if before[1].get(t)!=after[1].get(t)))
def look(path):
    import recovery
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True)) as c:
        whole = c.execute("PRAGMA integrity_check").fetchone()==("ok",)
        there = {t for t, in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        apps = sorted(set().union(*recovery.APPS.values())-{"job_staged","job_dropped"})
        # Parts of an unfinished import, and postings the rules dropped, come and go by themselves.
        counts = {t:c.execute(f'SELECT count(*) FROM "{t}"').fetchone()[0] for t in apps if t in there}
    return dict(whole=whole and recovery.REQUIRED<=there,counts=counts,apps=apps)

if __name__=="__main__":
    if sys.argv[1:]==["start"]:
        with tempfile.TemporaryDirectory() as d:
            copy = Path(d)/"atlas.db"
            with open(copy,"wb") as f: shutil.copyfileobj(sys.stdin.buffer,f)
            print(json.dumps(start(copy)))
    elif sys.argv[1:]==["look"]:
        from settings import database
        print(json.dumps(look(database())))
    else: sys.exit(__doc__)
