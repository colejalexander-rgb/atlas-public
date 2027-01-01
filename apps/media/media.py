"""Atlas Media on sample files: quarantine imports, exact-title playback on a stand-in player, and savings.

Roadmap M2 to M4. No media server, TV or seedbox is contacted.
A file reaches the library only when it is complete, is the kind its name says, matches any expected
size and hash, and passes the scanner. An import that is cut off leaves at most a part file in quarantine, which the next import clears,
and never anything in the library.
"""
import hashlib, json, os, re, subprocess, tempfile
from contextlib import contextmanager
from datetime import date
from pathlib import Path
try: import fcntl
except ImportError: fcntl = None   # Windows

KINDS = {".mp4":lambda head:head[4:8]==b"ftyp",".m4v":lambda head:head[4:8]==b"ftyp",
         ".mkv":lambda head:head[:4]==b"\x1a\x45\xdf\xa3",".srt":lambda head:b"\0" not in head}
MOST = 50*1024**3
SCANNABLE = 2000*1024**2   # clamscan cannot look inside anything much larger

class Refused(Exception): pass

def index(library):
    try: return json.loads((Path(library)/"index.json").read_text(encoding="utf-8"))
    except FileNotFoundError: return {}

def clamscan(path):
    """True if clean, False if not. None when it was not scanned: no scanner, or a file too large for it."""
    if Path(path).stat().st_size>SCANNABLE: return None
    # By default clamscan passes over anything above its limits and still reports clean.
    limits = [f"--max-filesize={SCANNABLE}",f"--max-scansize={SCANNABLE}","--alert-exceeds-max=yes"]
    try: r = subprocess.run(["clamscan","--no-summary",*limits,str(path)],capture_output=True,timeout=3600)
    except FileNotFoundError: return None
    except subprocess.TimeoutExpired: return False
    # A line reads "PATH: SIGNATURE FOUND". The path can hold any words, so only the signature is read.
    found = [line[:-len(b" FOUND")].rpartition(b": ")[2] for line in r.stdout.splitlines() if line.endswith(b" FOUND")]
    if r.returncode==1 and found and all(s.startswith(b"Heuristics.Limits.Exceeded") for s in found): return None
    return r.returncode==0

def fingerprint(path):
    with open(path,"rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()

@contextmanager
def alone(folder):
    """One import at a time may clear leftovers or start a part. Held for a moment, on the folder itself.
    Gives False on a drive without locks, where nothing can be told apart and so nothing is cleared."""
    if not fcntl: yield True; return
    held = os.open(folder,os.O_RDONLY)
    try:
        try: fcntl.flock(held,fcntl.LOCK_EX); locks = True
        except OSError: locks = False
        yield locks
    finally: os.close(held)

def clear(quarantine):
    """Remove parts left by imports that were killed. A running import holds a lock on its part, which ends with it."""
    kinds = "|".join(re.escape(k) for k in KINDS)
    for part in quarantine.iterdir():
        if not re.fullmatch(rf".+({kinds})\.[a-z0-9_]{{8}}\.part",part.name) or part.is_symlink() or not part.is_file(): continue
        try:
            if fcntl:
                with open(os.open(part,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),"rb") as f:
                    fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
                    part.unlink()
            else: part.unlink()   # Windows itself refuses while an import has the file open
        except OSError: pass      # in use, or not ours to remove

def bring_in(source,quarantine,library,sha256=None,size=None,scan=clamscan,allow_unscanned=False):
    """Copy, check, then move. Nothing in the library is ever replaced."""
    source,quarantine,library = Path(source),Path(quarantine),Path(library)
    name = source.name
    if not re.fullmatch(r"[\w][\w .,'()\[\]-]{0,150}\.[a-z0-9]{2,4}",name) or source.suffix not in KINDS: raise Refused("unsupported file name or kind")
    if source.is_symlink() or not source.is_file(): raise Refused("not an ordinary file")
    before = source.stat()
    if before.st_size>MOST or before.st_size==0: raise Refused("empty or too large")
    if size is not None and before.st_size!=size: raise Refused("size differs from the one expected: the transfer is incomplete")
    target = library/name
    if target.exists() or name in index(library): raise Refused("already in the library")
    quarantine.mkdir(parents=True,exist_ok=True); library.mkdir(parents=True,exist_ok=True)
    # A name nobody can guess or already hold, so no second import and no planted link can touch it.
    with alone(quarantine) as locks:
        if locks: clear(quarantine)
        handle,part = tempfile.mkstemp(dir=quarantine,prefix=name+".",suffix=".part")
        out = os.fdopen(handle,"wb")   # stays open until the end: that is what marks this part as in use
        if fcntl and locks: fcntl.flock(out,fcntl.LOCK_SH)
    part = Path(part)
    try:
        digest,head = hashlib.sha256(),b""
        with open(source,"rb") as src:
            while block := src.read(1<<20):
                head = head or block[:4096]
                digest.update(block); out.write(block)
        out.flush()
        after = source.stat()
        if (after.st_size,after.st_mtime_ns)!=(before.st_size,before.st_mtime_ns) or part.stat().st_size!=before.st_size:
            raise Refused("the source changed while it was copied: is it still arriving?")
        digest = digest.hexdigest()
        if sha256 is not None and digest!=sha256.lower(): raise Refused("contents differ from the expected hash")
        if not KINDS[source.suffix](head): raise Refused("contents do not match the file's kind")
        verdict = scan(part)
        if verdict is False: raise Refused("the scanner rejected it")
        if verdict is None and not allow_unscanned: raise Refused("it was not scanned: no scanner is installed, or the file is too large for it")
        if fingerprint(part)!=digest: raise Refused("the copy changed while it was checked")
        part.chmod(0o644)   # readable by the media server once published
        try: os.link(part,target)   # fails rather than replace, and publishes the whole file at once
        except FileExistsError: raise Refused("already in the library")
        except OSError: raise Refused("could not publish it: quarantine and library must be on the same drive")
    finally:
        try: out.close()
        finally: part.unlink(missing_ok=True)
    entries = index(library)
    entries[name] = dict(title=source.stem,size=before.st_size,sha256=digest,scanned=verdict is True)
    tmp = library/"index.json.tmp"
    tmp.write_text(json.dumps(entries,indent=1),encoding="utf-8")
    os.replace(tmp,library/"index.json")
    return entries[name]

class SamplePlayer:
    """Stands in for Jellyfin or Plex on a TV: either can sit behind `play`, so neither is assumed."""
    def __init__(self,titles,awake=False,wakes=True):
        self.titles,self.awake,self.wakes,self.playing = list(titles),awake,wakes,None
    def wake(self):
        if self.wakes: self.awake = True
    def start(self,title):
        if self.awake: self.playing = title

def play(player,title):
    """Waking and playing are checked apart. Only the exact title plays, never a close match."""
    found = [t for t in player.titles if t.casefold()==title.strip().casefold()]
    if len(found)!=1: return dict(awake=player.awake,playing=None,reason="not in the library" if not found else "more than one title matches")
    player.wake()
    if not player.awake: return dict(awake=False,playing=None,reason="the screen did not wake")
    player.start(found[0])
    ok = player.playing==found[0]
    return dict(awake=True,playing=player.playing if ok else None,reason=None if ok else "playback was not confirmed")

def savings(subscriptions,added_monthly_cents=0,today=None):
    """Only cancelled subscriptions count, less what the replacement costs to run."""
    today = (today or date.today()).isoformat()
    # A cancellation planned for later has not saved anything yet.
    gross = sum(s["monthly_cents"] for s in subscriptions if s.get("cancelled_on") and s["cancelled_on"]<=today)
    possible = sum(s["monthly_cents"] for s in subscriptions)
    if added_monthly_cents<0 or any(s["monthly_cents"]<0 for s in subscriptions): raise ValueError("amounts cannot be negative")
    return dict(monthly_saved_cents=gross-added_monthly_cents,yearly_saved_cents=(gross-added_monthly_cents)*12,
                still_possible_cents=possible-gross)
