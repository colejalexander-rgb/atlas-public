"""Opens the one SQLite file, one write at a time, and brings its tables up to date first. It knows no other part of Atlas but the settings."""
import os, sqlite3
from collections import deque
from contextlib import contextmanager
from threading import Lock
from time import monotonic
from settings import database

_init_lock = Lock()

class Line:
    """A lock that is handed over in the order it was asked for. A plain Lock lets a newcomer in first."""
    def __init__(self): self.guard,self.waiting = Lock(),deque()       # the first one in the line holds the turn
    def acquire(self,timeout):
        mine = Lock(); mine.acquire()
        with self.guard: self.waiting.append(mine); first = len(self.waiting)==1
        if first or mine.acquire(timeout=timeout): return True
        with self.guard:
            if mine.acquire(blocking=False): return True                # its turn came just as the time ran out
            self.waiting.remove(mine); return False
    def release(self):
        with self.guard:
            self.waiting.popleft()
            if self.waiting: self.waiting[0].release()

_turn = Line()      # held by the one write under way
_initialized = None
_tables = None      # makes every table. app.py gives it, once it has read every module

_written,_count = {},0        # table to the number of the write that last touched it, and that number. LIVE-01
_writes = (sqlite3.SQLITE_INSERT,sqlite3.SQLITE_UPDATE,sqlite3.SQLITE_DELETE)

def written_since(seen):
    """The number of the newest write, and the tables written after write number seen. None asks for the number alone."""
    if seen is None: return _count,[]
    return _count,sorted(t for t,n in list(_written.items()) if n>seen)
def _wrote(tables):
    global _count
    number = _count+1
    for t in tables: _written[t] = number
    _count = number

def use_tables(make):
    global _tables
    _tables = make

def initialize(c, path):
    # Tests and offline tools can switch databases without a server restart.
    global _initialized
    stat = os.stat(path)
    key = (path, stat.st_dev, stat.st_ino)
    with _init_lock:
        if key == _initialized and stat.st_size:
            return
        with c:
            c.execute("BEGIN IMMEDIATE")
            _tables(c)
        _initialized = key

# Seconds to wait for the database lock. A page read should fail fast. A write is worth queuing for.
READ_WAIT = 0.25
WRITE_WAIT = 5

@contextmanager
def db(write=True,wait=None):
    if _tables is None: raise RuntimeError("The database was opened before its tables were known. Import app first")
    path,limit=database(),wait if wait is not None else WRITE_WAIT if write else READ_WAIT
    started=monotonic()
    # SQLite only looks again now and then, so in a burst one write could be passed over until its time was up.
    # Here the writes of this process wait for each other instead, and SQLite's wait is for other programs.
    if write and not _turn.acquire(timeout=limit):
        late=sqlite3.OperationalError("database is locked"); late.sqlite_errorcode=sqlite3.SQLITE_BUSY; raise late
    try:
        c=sqlite3.connect(path,timeout=max(0,limit-(monotonic()-started)))
        try:
            initialize(c,path)
            tables,before = set(),c.total_changes
            if write:
                def watch(action,name,*_):
                    if action in _writes and not name.startswith("sqlite_"): tables.add(name)
                    return sqlite3.SQLITE_OK
                c.set_authorizer(watch)
            with c:
                c.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                yield c
            # Only what was kept is told: a write that failed has rolled back, and one that changed no row is none.
            if tables and c.total_changes>before: _wrote(tables)
        finally:
            c.close()
    finally:
        if write: _turn.release()
