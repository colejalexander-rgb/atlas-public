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
            with c:
                c.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                yield c
        finally:
            c.close()
    finally:
        if write: _turn.release()
