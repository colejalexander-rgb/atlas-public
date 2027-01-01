"""Send the copies that desktop_backup.py makes to Google Drive, and ask Google whether they arrived. SAFE-04. It uses rclone.

  sudo python3 install/drive_copy.py connect        sign in to Google once, with your own client. Again when the sign-in ends
      --days 7                                  how long the sign-in lasts, if not as Google says. It stays until changed. 0: it does not end
      --new-secret                              type a new client secret. Otherwise the saved ID and secret are used
  sudo python3 install/drive_copy.py signed-in --at "2027-01-01 12:24"    note when a sign-in was made before this program kept it
  sudo python3 install/drive_copy.py run FOLDER     send the newest finished copy and check what Google holds. Keeps seven days and four weeks
      --accept-smaller                              once, when the records really did shrink
  sudo python3 install/drive_copy.py drill          download the newest copy from Google and restore it to a temporary place
  sudo python3 install/drive_copy.py fetch NEW-FOLDER   bring a copy back, ready for "desktop_backup.py restore NEW-FOLDER"
      --copy atlas-DATE.db                          an older one instead of the newest
  sudo python3 install/drive_copy.py status         say which copies are there. Exit code 1 when the newest is over 3 hours old
  python3 install/drive_copy.py units FOLDER --copies /srv/atlas-backup      write the systemd schedule files, without installing them

  --repository     another place: an rclone address, or a folder

The copies are NOT encrypted: anyone who gets into the Google account can read them.
A copy counts as arrived only when Google itself lists both of its files with the size and MD5 sum of the files here.
It reads the folder of copies and never writes there. rclone.conf and log.jsonl stay in the --home folder, which only root
reads. Beside that folder it writes status.json, which holds dates and results only, for linux/reporter.py --backup-status.
"""
import argparse, base64, contextlib, getpass, hashlib, json, os, re, secrets, sqlite3, subprocess, sys, tempfile, time
import urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent/"linux"))
import desktop_backup, offsite_backup
from desktop_backup import NAME, now, when

PLACE = "atlas-drive:AtlasCopies"
HOME = "/var/lib/atlas-backup/drive"
MAX_HOURS = 3           # copies are made every hour, on a computer that stays on
TEST_DAYS = 3           # a download and restore runs daily
SHRUNK = .75            # a newest copy below this share of the largest one there is told, and nothing older is removed
WAIT = 3600             # seconds for one step
NO_FOLDER = 3           # rclone's exit code for a folder that is not there
AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN = "https://oauth2.googleapis.com/token"
ABOUT = "https://www.googleapis.com/drive/v3/about?fields=kind"
SCOPE = "https://www.googleapis.com/auth/drive.file"      # only the files this client made
PORT = 53682            # the port rclone uses too. HOST.md section 7 forwards it from the computer with the browser
SIGN_IN = 600           # seconds to finish in the browser
TESTING_DAYS = 7        # what a sign-in lasts while its Google app is in testing
API_OFF = "The Google Drive API is off in your Google project. Enable it in the Google Cloud console, wait a few minutes and run this again"
AGAIN = "Google no longer accepts the sign-in. Run: sudo python3 install/drive_copy.py connect"

def api_off(said): return any(w in said for w in ("accessNotConfigured","SERVICE_DISABLED","has not been used in project"))

def google(url,form=None,bearer=None):
    """One question to Google: (status, text). Nothing it is asked with is ever printed."""
    request = urllib.request.Request(url,data=form and urllib.parse.urlencode(form).encode(),headers={"Authorization":"Bearer "+bearer} if bearer else {})
    try:
        with urllib.request.urlopen(request,timeout=30) as r: return r.status,r.read().decode(errors="replace")
    except urllib.error.HTTPError as e: return e.code,e.read().decode(errors="replace")

def browser(url,state):
    """Show the address, and wait on this computer only for Google to send the browser back with a code."""
    got = {}
    class Back(BaseHTTPRequestHandler):
        timeout = 10
        def log_message(self,*a): pass      # the address holds the code
        def do_GET(self):
            said = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(self.path).query))
            ours = said.get("state")==state and ("code" in said or "error" in said)
            if ours: got.update(said)
            self.send_response(200 if ours else 404); self.send_header("Content-Type","text/plain; charset=utf-8"); self.end_headers()
            self.wfile.write(b"Done. Close this tab and look at the terminal." if ours else b"Not found")
    with HTTPServer(("127.0.0.1",PORT),Back) as server:
        print("Open this address in your browser and sign in with the Google account for the copies:\n\n"+url+"\n",flush=True)
        server.timeout = 5; end = time.monotonic()+SIGN_IN
        while not got and time.monotonic()<end: server.handle_request()
    if not got: raise RuntimeError("Nothing came back from the browser in time. Is the port forwarded? Nothing was changed")
    if "code" not in got: raise RuntimeError(f"Google did not allow it: {got['error'][:100]}. Nothing was changed")
    return got["code"]


def md5(path):
    with open(path,"rb") as f: return hashlib.file_digest(f,lambda:hashlib.md5(usedforsecurity=False)).hexdigest()
def mark(path): return (path.stat().st_size,md5(path))
def pair(name): return name,name[:-3]+".json"

class Place:
    def __init__(self,address,home): self.address,self.home = address,Path(home)
    def at(self,name): return self.address.rstrip("/")+"/"+name
    def rclone(self,*args):
        # Settings of another rclone on this computer must not lead a copy elsewhere.
        env = {k:v for k,v in os.environ.items() if not k.upper().startswith("RCLONE_")}
        if self.address.startswith("atlas-drive:"):
            conf = self.home/"rclone.conf"
            if not conf.is_file(): raise RuntimeError("Google Drive is not connected yet. Run: sudo python3 install/drive_copy.py connect")
            offsite_backup.private(conf,"Google Drive connection"); env["RCLONE_CONFIG"] = str(conf)
        done = subprocess.run([offsite_backup.program("rclone"),*map(str,args)],env=env,stdin=subprocess.DEVNULL,capture_output=True,
            timeout=WAIT,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        if done.returncode:
            said = done.stderr.decode(errors="replace").strip()
            if any(w in said for w in ("invalid_grant","invalid_client","token expired")): said = AGAIN
            elif api_off(said): said = API_OFF
            raise offsite_backup.Refused(done.returncode,f"{said[-400:] or 'It was stopped'} (rclone {args[0]})")
        return done.stdout.decode(errors="replace")
    def client(self,new=False):
        """The client that was typed before, so that signing in again asks for nothing. Never another one for the same copies:
        Google shows them only to the client that made them."""
        conf = self.home/"rclone.conf"
        if conf.is_file():
            found = dict(re.findall(r"(?m)^(client_id|client_secret) = (\S+)$",conf.read_text(encoding="utf-8")))
            if len(found)==2:
                typed = getpass.getpass("New client secret (stays hidden): ").strip() if new else found["client_secret"]
                return self.checked((found["client_id"],typed))
        found = input("Client ID: ").strip(),getpass.getpass("Client secret (stays hidden): ").strip()
        return self.checked(found)
    def checked(self,found):
        if not all(re.fullmatch(r"[A-Za-z0-9._-]{10,200}",x) for x in found): raise ValueError("That is not a client ID and secret. Copy each alone, as Google shows it. Nothing was changed")
        return found
    def connect(self,days=None,new_secret=False):
        self.home.mkdir(parents=True,exist_ok=True,mode=0o700)
        ident,secret = self.client(new_secret)
        state,proof = secrets.token_urlsafe(24),secrets.token_urlsafe(48)
        back = f"http://127.0.0.1:{PORT}/"
        url = AUTH+"?"+urllib.parse.urlencode(dict(client_id=ident,redirect_uri=back,response_type="code",scope=SCOPE,access_type="offline",
            prompt="consent",state=state,code_challenge_method="S256",code_challenge=base64.urlsafe_b64encode(hashlib.sha256(proof.encode()).digest()).rstrip(b"=").decode()))
        code = browser(url,state)
        status,text = google(TOKEN,dict(client_id=ident,client_secret=secret,code=code,code_verifier=proof,redirect_uri=back,grant_type="authorization_code"))
        got = json.loads(text) if status==200 else {}
        if not (got.get("refresh_token") and got.get("access_token")):
            raise RuntimeError("Google refused the sign-in"+(": the client ID or secret is wrong. connect --new-secret asks for the secret again" if "invalid_client" in text else "")+". Nothing was changed")
        token = dict(access_token=got["access_token"],token_type="Bearer",refresh_token=got["refresh_token"],
            expiry=(now()+timedelta(seconds=int(got.get("expires_in",0)))).strftime("%Y-%m-%dT%H:%M:%SZ"))
        conf,new = self.home/"rclone.conf",self.home/"rclone.conf.new"
        new.unlink(missing_ok=True)
        with os.fdopen(os.open(new,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"w",encoding="utf-8") as f:
            f.write(f"[atlas-drive]\ntype = drive\nclient_id = {ident}\nclient_secret = {secret}\nscope = drive.file\ntoken = {json.dumps(token)}\n")
        os.replace(new,conf)
        # Google names a lifetime only for a sign-in that ends by itself, as one does while its app is in testing.
        lasts = got.get("refresh_token_expires_in")
        kept = self.signed(now(),days,max(1,round(int(lasts)/86400)) if lasts else 0)
        # Saved first: what follows is put right in the Google console, not by signing in once more.
        status,text = google(ABOUT,bearer=token["access_token"])
        if api_off(text): raise RuntimeError(API_OFF)
        if status!=200: raise RuntimeError(f"Signed in, but Google Drive answered {status}. Try run, and see what it says")
        if not kept["sign_in_ends"]: kept["note"] = "No end is known for this sign-in, so no reminder will come. If it does end after 7 days, add --days 7"
        if self.address==PLACE: start_copy()      # copies that had stopped are tried at once, not in up to an hour
        return dict(connected=True,drive_api="on",**kept)
    def signed(self,at,days=None,usual=TESTING_DAYS):
        """Keep when the sign-in was made and how long it lasts. A number the owner chose stays at later sign-ins."""
        if days is None: days = (signin(self.home) or {}).get("chosen")
        kept = dict(at=at.isoformat(),days=usual if days is None else days,chosen=days)
        new = self.home/"signin.json.new"; new.write_text(json.dumps(kept),encoding="utf-8")      # whole or not at all: half of it would end the reminders
        os.replace(new,self.home/"signin.json")
        end = ends(kept)
        return dict(sign_in_ends=end and f"{end.astimezone():%A %d %B %Y, %H:%M %Z}")
    def signed_in(self,at,days=None):
        if not (self.home/"rclone.conf").is_file(): raise RuntimeError("Nothing is signed in here")
        try: when_ = datetime.fromisoformat(at).astimezone(timezone.utc)      # without a zone: this computer's
        except ValueError: raise ValueError('Give the date as "2027-01-01 12:24"') from None
        if when_>now(): raise ValueError("That is still to come")
        return self.signed(when_,days)
    def there(self):
        """What Google says it holds: name to a set of (size, MD5). Drive allows one name twice."""
        try: listed = json.loads(self.rclone("lsjson","--files-only","--hash","--hash-type","MD5",self.address))
        except offsite_backup.Refused as e:
            if e.code!=NO_FOLDER: raise
            return {}
        found = {}
        for f in listed: found.setdefault(f["Name"],set()).add((f["Size"],(f.get("Hashes") or {}).get("md5")))
        return found
    def send(self,path): self.rclone("copyto","--checksum",path,self.at(path.name))
    # For good, not into Drive's bin, where an hourly copy would fill the account within weeks.
    def remove(self,name): self.rclone("deletefile","--drive-use-trash=false",self.at(name))

    def run(self,folder,accept=False):
        src = newest(desktop_backup.copies(folder) if Path(folder).is_dir() else [])
        files = (src,src.with_suffix(".json")); want = {p.name:mark(p) for p in files}
        arrived = lambda have:all(want[n] in have.get(n,()) for n in want)
        self.rclone("mkdir",self.address)
        have = self.there()
        if not arrived(have):
            # A damaged copy never leaves the computer.
            if desktop_backup.facts(src)!=json.loads(files[1].read_text(encoding="utf-8")): raise ValueError(src.name+" changed since it was made")
            for p in files: self.send(p)      # the record last: it marks the copy as finished
            have = self.there()
            if not arrived(have): raise RuntimeError(src.name+" did not arrive whole")
        # Sizes count from the last copy that the owner accepted as smaller.
        since = src.name if accept else next((s["copy"] for s in offsite_backup.lines(self.home) if s.get("accepted")),"")
        largest = max(size for n in whole(have) if n>=since or n==src.name for size,_ in have[n])
        smaller = want[src.name][0]<SHRUNK*largest
        if not smaller: self.prune(folder,have,src.name)
        return dict(copy=src.name,made=when(src).isoformat(),bytes=want[src.name][0],smaller=smaller,largest=largest,**(dict(accepted=True) if accept else {}))
    def prune(self,folder,have,sent):
        """Only files of Atlas's own names. What was just sent stays."""
        kept_whole = whole(have)
        # Named as the files here, so that their records and marks count: a fuller copy and one from before an update stay.
        old = [p.name for p in desktop_backup.spare([Path(folder)/n for n in sorted(kept_whole,reverse=True)])]
        for name in old:
            if name==sent: continue
            for n in reversed(pair(name)): self.remove(n)      # the record first
        # Halves left by a run that was cut off. Only older ones: a newer one may be on its way from elsewhere.
        for n in have:
            name = Path(n).stem+".db"
            if NAME.fullmatch(name) and n in pair(name) and name not in kept_whole and name<sent: self.remove(n)
    def fetch(self,into,name=None):
        into = Path(into); found = [Path(n) for n in sorted(whole(self.there()),reverse=True)]
        if into.exists() and (not into.is_dir() or any(into.iterdir())): raise ValueError(f"{into} already holds something. Name a new folder")
        chosen = next((p for p in found if p.name==name),None) if name else newest(found)
        if not chosen: raise ValueError("That copy is not there. status lists them")
        into.mkdir(parents=True,exist_ok=True,mode=0o700)
        for n in pair(chosen.name): self.rclone("copyto",self.at(n),into/n)
        desktop_backup.unchanged(into)
        return dict(copy=chosen.name,folder=str(into),matches=True)
    def drill(self):
        with tempfile.TemporaryDirectory() as d:
            self.fetch(Path(d)/"copy"); return desktop_backup.drill(Path(d)/"copy")
    def status(self):
        found = sorted(whole(self.there()),reverse=True); src = newest([Path(n) for n in found])
        hours = (now()-when(src))/timedelta(hours=1)
        return dict(copy=src.name,age_hours=round(hours,1),copies=found,ok=0<=hours<=MAX_HOURS)

def whole(have): return {n for n in have if NAME.fullmatch(n) and pair(n)[1] in have}
def newest(paths): return offsite_backup.current([(p,when(p)) for p in paths])[0]

def note(home,said):
    desktop_backup.add_line(home/"log.jsonl",said)
def start_copy():
    """Ask systemd for a copy now, where the hourly timer is on. Where it is off, nothing is sent."""
    ask = lambda *words:subprocess.run(["systemctl",*words],capture_output=True,timeout=30).returncode
    with contextlib.suppress(OSError,subprocess.SubprocessError):
        if ask("is-active","--quiet","atlas-drive-copy.timer")==0: ask("start","--no-block","atlas-drive-copy.service")
def signin(home):
    try: return json.loads((Path(home)/"signin.json").read_text(encoding="utf-8"))
    except (OSError,ValueError): return None
def ends(kept): return datetime.fromisoformat(kept["at"])+timedelta(days=kept["days"]) if kept and kept["days"] else None
def sign_in(home):
    """For Status: when the sign-in ends, and whether copies stopped because it has. Only a copy that arrives ends that:
    signing in again does not yet, and neither does a run that failed for another reason."""
    ended = False
    for s in offsite_backup.lines(home):
        if s["action"]!="run": continue
        if s["ok"]: break
        if str(s.get("error","")).startswith(AGAIN): ended = True; break
    end = ends(signin(home)); sent = offsite_backup.last(home,"run",ok=True)
    # Copies that still arrive well after that time show that the number of days is wrong.
    if end and sent and datetime.strptime(sent["at"],"%Y-%m-%d %H:%M UTC").replace(tzinfo=timezone.utc)>end+timedelta(hours=2): end = None
    return dict(ends_at=end and end.isoformat(),ended=ended) if end or ended else None

def report(home):
    """status.json in the form linux/reporter.py reads. The time of the last good copy is when the newest copy that Google
    confirmed was made, so that it ages by itself when nothing new arrives. Dates and results only."""
    sent = offsite_backup.last(home,"run",ok=True); test = offsite_backup.last(home,"drill"); passed = offsite_backup.last(home,"drill",ok=True)
    at = passed and datetime.strptime(passed["at"],"%Y-%m-%d %H:%M UTC").replace(tzinfo=timezone.utc)
    good = bool(at) and test["ok"] and now()-at<timedelta(days=TEST_DAYS)
    said = dict(last_attempt="success" if sent and not sent["smaller"] else "error",last_attempt_at=now().isoformat(),
        last_success_at=sent and sent["made"],target_hours=MAX_HOURS,restore=test and dict(result="success" if good else "error",at=at and at.isoformat()),
        sign_in=sign_in(home))
    file = home.parent/"status.json"; new = file.with_suffix(".tmp")
    new.write_text(json.dumps(said,indent=1),encoding="utf-8"); new.chmod(0o644); os.replace(new,file)
    if home==Path(HOME): home.parent.chmod(0o711)      # the reporter may open the file by name, and list nothing

UNIT = """[Unit]
Description={what}
Wants=network-online.target docker.service
After=network-online.target docker.service

[Service]
Type=oneshot
UMask=0077
TimeoutStartSec=2h
{lines}
"""
TIMER = """[Unit]
Description={what}

[Timer]
{when}

[Install]
WantedBy=timers.target
"""
def open_to_others(copies):
    """These hold every record in plain form. Only their owner may reach them."""
    copies = Path(copies)
    if copies.is_dir() and copies.stat().st_mode & 0o077: raise ValueError(f"Others on this computer can read the copies. Run: sudo chmod -R go= {copies}")
def others_can_change(code):
    """The timers run as root, so what they run must be root's alone."""
    return any((s := p.stat()).st_uid!=0 or s.st_mode & 0o022 for p in (code,*code.parents,*code.glob("*.py")))
@contextlib.contextmanager
def one_at_a_time(home):
    """The daily test waits for an hourly run, and the other way round."""
    if not home.is_dir(): yield; return
    import fcntl      # not on Windows
    with open(home/"lock","a") as f: fcntl.flock(f,fcntl.LOCK_EX); yield
def units(folder,copies):
    here = Path(__file__).resolve().parent
    if any(others_can_change(here.parent/n) for n in ("install","linux","atlas")):
        raise ValueError("Others can change these programs, and the timers would run them as root. Copy them first, as SETUP.md shows")
    # These end up in a systemd command line, so no spaces, quotes or substitutions.
    if not all(re.fullmatch(r"[A-Za-z0-9_./-]+",str(x)) for x in (here,copies)): raise ValueError("That folder name has a character that is not allowed")
    run = lambda *words:"ExecStart=/usr/bin/python3 "+" ".join(map(str,words))
    found = {}
    for name,what,lines,every in (
            ("atlas-drive-copy","Copy Atlas and send it to Google Drive",
                [run(here/"desktop_backup.py","run",copies),run(here/"drive_copy.py","run",copies)],"OnBootSec=2min\nOnUnitActiveSec=1h"),
            ("atlas-drive-drill","Download the newest Atlas copy from Google Drive and restore it as a test",
                [run(here/"drive_copy.py","drill")],"OnCalendar=daily\nPersistent=true\nRandomizedDelaySec=1h")):
        found[name+".service"] = UNIT.format(what=what,lines="\n".join(lines)); found[name+".timer"] = TIMER.format(what=what,when=every)
    folder.mkdir(parents=True,exist_ok=True)
    for name,text in found.items(): (folder/name).write_text(text,encoding="utf-8")
    return len(found)

def main(args=None):
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("action",choices=["connect","signed-in","run","drill","fetch","status","units"]); p.add_argument("folder",type=Path,nargs="?")
    p.add_argument("--repository",default=PLACE); p.add_argument("--home",type=Path,default=Path(HOME))
    p.add_argument("--copy"); p.add_argument("--copies",type=Path); p.add_argument("--accept-smaller",action="store_true")
    p.add_argument("--days",type=int); p.add_argument("--new-secret",action="store_true"); p.add_argument("--at")
    a = p.parse_args(args)
    if (a.folder is None)!=(a.action in ("connect","signed-in","drill","status")): p.error("run, fetch and units take one folder, the others none")
    if a.copy and a.action!="fetch": p.error("--copy belongs to fetch")
    if a.accept_smaller and a.action!="run": p.error("--accept-smaller belongs to run")
    if (a.copies is None)==(a.action=="units"): p.error("units needs --copies, and only units takes it")
    if a.days is not None and (a.action not in ("connect","signed-in") or not 0<=a.days<=3650): p.error("--days is 0 to 3650, for connect and signed-in")
    if a.new_secret and a.action!="connect": p.error("--new-secret belongs to connect")
    if (a.at is None)==(a.action=="signed-in"): p.error("signed-in needs --at, and only signed-in takes it")
    place = Place(a.repository,a.home)
    try:
        if a.action=="units":
            print(f"Wrote {units(a.folder,a.copies.resolve())} files to {a.folder}. Nothing is scheduled yet"); return 0
        if a.action=="run": open_to_others(a.folder)
        with one_at_a_time(a.home) if a.action in ("run","drill") else contextlib.nullcontext():
            said = place.run(a.folder,a.accept_smaller) if a.action=="run" else place.fetch(a.folder,a.copy) if a.action=="fetch" else place.connect(a.days,a.new_secret) if a.action=="connect" else place.signed_in(a.at,a.days) if a.action=="signed-in" else getattr(place,a.action)()
    except (OSError,RuntimeError,ValueError,KeyError,sqlite3.Error,subprocess.SubprocessError) as e: said = dict(ok=False,error=str(e))
    said = dict(at=f"{now():%Y-%m-%d %H:%M} UTC",action=a.action,**{"ok":True,**said})
    # A trial at another place must not make Status believe that the usual one is fine.
    if a.action in ("run","drill") and a.repository==PLACE and a.home.is_dir():
        note(a.home,said); report(a.home)
    # A new sign-in or date shows on Status at once, once there is a copy to speak of.
    if a.action in ("connect","signed-in") and a.repository==PLACE and offsite_backup.last(a.home,"run"): report(a.home)
    if sys.stdout: print(json.dumps(said))
    return 0 if said["ok"] else 1
if __name__=="__main__": sys.exit(main())
