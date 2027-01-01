"""Record denied requests without letting repeats fill the audit log or hold the write lock.

The first denial for an actor, route and status is written at once. Without a recognised sign-in, every route counts as one. Repeats inside the
window are counted in memory and written as one row, when the window ends, the owner reads
the log or the server stops. A crash loses only repeat counts that were not yet written.
"""
import json, logging, sqlite3
from threading import Lock
from time import monotonic as clock
from settings import database

WINDOW = 60
WAIT = 0.25      # seconds. Audit traffic never queues behind real writes
_lock = Lock()
_seen = {}

def _path():
    return database()

def _write(key, count, first, last):
    from storage import db
    _,actor,route,status = key
    try:
        # When the database is held for longer, the counts are kept for the next try.
        with db(wait=WAIT) as c:
            c.execute("INSERT INTO audit(at,actor,action,result) VALUES(?,?,'denied',?)",
                      (last,actor,json.dumps(dict(route=route,status=status,count=count,first=first),sort_keys=True)))
    except sqlite3.OperationalError:
        logging.warning("Denied %s %s for %s, %s times (audit database busy)",route,status,actor,count)
        with _lock:
            entry = _seen[key]
            entry.update(count=entry["count"]+count,first=first,last=max(last,entry["last"]))

def _take(entry):
    taken = entry["count"],entry["first"],entry["last"]
    entry.update(count=0,first=None)
    return taken

def record(actor, route, status, at):
    """Never pass request bodies, headers or tokens here."""
    # Without a recognised sign-in the route is not kept, so that these rows do not grow with the number of routes.
    if actor=="unverified" or status==401: route = "any route"
    key = (_path(),actor,route,status)
    with _lock:
        entry = _seen.setdefault(key,dict(count=0,first=None,last=at,due=clock()))
        entry.update(count=entry["count"]+1,first=entry["first"] or at,last=at)
        if clock()<entry["due"]:
            return
        entry["due"] = clock()+WINDOW
        taken = _take(entry)
    _write(key,*taken)

def flush():
    """Write every repeat counted so far for the open database."""
    with _lock:
        ready = [(k,_take(e)) for k,e in _seen.items() if k[0]==_path() and e["count"]]
    for key,taken in ready:
        _write(key,*taken)
