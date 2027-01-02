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
# For what is worked out once and kept (SPEED-05): a connection that only asks SQLite whether another one has committed.
_watching,_watch,_explained,_outside = Lock(),None,None,0      # _watch: (the file, that connection). _explained: its answer after the last write of this process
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

def _answer(path):
    """SQLite's data_version, which changes with every commit of any other connection, of this program or another. Under _watching."""
    global _watch,_explained
    stat = os.stat(path); file = (str(path),stat.st_dev,stat.st_ino)
    if not _watch or _watch[0]!=file:
        if _watch: _watch[1].close()
        _watch,_explained = (file,sqlite3.connect(path,timeout=0,isolation_level=None,check_same_thread=False)),None
    return _watch[1].execute("PRAGMA data_version").fetchone()[0]

def _version(c):
    return c.execute("PRAGMA data_version").fetchone()[0]

def _account(path,c=None,mine=None):
    """Takes note of what was committed since the last look. Before a write of this process, none of it is that write's.
    After it, c is the write's connection and mine what _version(c) said before: c does not count its own commit, so the
    same answer means that nobody else committed in between and _written names all there is.
    It never stops a write. Where nothing can be told, whatever was kept counts as old."""
    global _explained,_outside
    if not _watch: return      # nothing was ever kept
    with _watching:
        try:
            answer = _answer(path)      # asked first, so that what c is then asked about covers it
            if c: c.execute("PRAGMA busy_timeout=0")      # the write is done: never make it wait for another program's lock
            ours = mine is not None and _version(c)==mine
            if not ours and answer!=_explained: _outside += 1
            _explained = answer
        except (OSError,sqlite3.Error): _explained,_outside = None,_outside+1

def unchanged_since(c,prefix):
    """A value that stays the same only while no table whose name begins with prefix can have been written, or None where that
    cannot be told. c is a reading that changes nothing: from its first look at the database until it ends nothing can be committed.
    That holds in SQLite's rollback journal, which Atlas uses, and would not in WAL mode. It also takes the database file to be
    replaced only while Atlas is stopped, and job tables to change their rows, not their columns, once Atlas has started."""
    global _explained,_outside
    c.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone()
    with _watching:
        try:
            path = database(); answer = _answer(path)
        except (OSError,sqlite3.Error): return None
        if answer!=_explained: _explained,_outside = answer,_outside+1
        return _watch[0],_outside,max((n for table,n in list(_written.items()) if table.startswith(prefix)),default=0)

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
                if write: _account(path); mine = _version(c)      # what others committed before this write, while none of them can
                yield c
            # Only what was kept is told: a write that failed has rolled back, and one that changed no row is none.
            if tables and c.total_changes>before: _wrote(tables)
            if write: _account(path,c,mine)
        finally:
            c.close()
    finally:
        if write: _turn.release()
