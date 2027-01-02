r"""Run a model on the owner's Windows desktop while Atlas wants it and no game runs. LOCAL-01.

  pythonw install\model_host.py                      stay running, as the Windows task does
  python install\model_host.py --check               say once what it sees, and start nothing
  python install\model_host.py --firewall 100.x.y.z  print the rule that lets only that computer in

It starts llama.cpp's server on this computer's Tailscale address, with a key, and stops it for a game, when the switch in
Atlas is off and when Atlas cannot be reached. To Atlas it says only: off, starting, ready, game or trouble, never the
name of a program. Its folder (AtlasModel in the home folder) holds config.json, the Atlas sign-in (token), which may only
report, the model server's key (key) and log.txt. Standard library only. HOST.md has the setup and the way back.
"""
import argparse, csv, ctypes, http.client, ipaddress, io, json, os, subprocess, sys, time, urllib.error, urllib.parse, urllib.request, uuid
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent/"linux"))      # behind atlas/, which has a usage.py of its own
import dns_reporter
from changes_reader import note

LOOK = 10            # seconds between two looks
QUIET = 300          # seconds without a game before the model comes back
LOST = 300           # seconds without an answer from Atlas before the model is stopped
AGAIN = 60           # seconds before a server that stopped by itself is started again
BUSY = 50            # percent of the graphics card's 3D engine that another program uses, on two looks, counts as a game
SLEEP = 600          # seconds without a question before the server gives the card back by itself
TAILSCALE = ipaddress.ip_network("100.64.0.0/10")
NO_WINDOW = getattr(subprocess,"CREATE_NO_WINDOW",0)
ALL = int(ipaddress.ip_address("255.255.255.255"))

class Unready(Exception): pass

# ─── What Windows is asked. Tests put made-up answers in place of these ────────
def steam_game():
    """Whether Steam says one of its games runs. None where it cannot be read."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r"Software\Valve\Steam") as k: return winreg.QueryValueEx(k,"RunningAppID")[0]!=0
    except FileNotFoundError: return False      # no Steam
    except (ImportError,OSError): return None
def full_screen():
    """Whether Windows holds notices back because a program has the whole screen or a presentation runs."""
    try:
        state = ctypes.c_int()
        if ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state)): return None
        return state.value in (2,3,4)
    except (AttributeError,OSError): return None
def engines():
    """One reading of every 3D engine's use, as typeperf writes it."""
    exe = os.path.join(os.environ.get("SystemRoot",r"C:\Windows"),"System32","typeperf.exe")
    return subprocess.run([exe,r"\GPU Engine(*engtype_3D)\Utilization Percentage","-sc","1"],stdin=subprocess.DEVNULL,capture_output=True,timeout=20,creationflags=NO_WINDOW,text=True,errors="replace").stdout

def graphics(text,own):
    """The percent of the 3D engine that programs other than the model server use, or None. No name is kept."""
    rows = [r for r in csv.reader(io.StringIO(text)) if len(r)>1]
    if len(rows)<2: return None
    total = 0.0
    for name,value in zip(rows[0][1:],rows[1][1:]):
        if own and f"(pid_{own}_" in name: continue
        try: total += float(value)
        except ValueError: pass
    return total

class Games:
    """Whether a game runs. Any one sign is enough. Not knowing counts as a game, so the card is never held against one."""
    def __init__(self): self.busy,self.unread = 0,0
    def seen(self,own):
        signs = [steam_game(),full_screen()]
        try: used = graphics(engines(),own)
        except (OSError,subprocess.SubprocessError): used = None
        self.busy = self.busy+1 if used is not None and used>=BUSY else 0
        self.unread = self.unread+1 if used is None else 0
        if True in signs or self.busy>=2: return True
        # Without the counters a windowed game outside Steam is unseen. One slow reading does not count.
        return None if self.unread>=2 or (used is None and None in signs) else False

# ─── The settings ────────────────────────────────────────────────────────────
def settings(folder):
    try: said = json.loads((folder/"config.json").read_text(encoding="utf-8-sig"))
    except (OSError,ValueError): raise Unready(f"Cannot read {folder/'config.json'}") from None
    if not isinstance(said,dict) or not all(isinstance(said.get(k),str) for k in ("atlas","server","model","host","name")): raise Unready("config.json needs atlas, server, model, host and name")
    atlas = urllib.parse.urlsplit(said["atlas"])
    if atlas.scheme!="https" and not (atlas.scheme=="http" and atlas.hostname in ("127.0.0.1","localhost")): raise Unready("Atlas's address must use https")
    try: private = ipaddress.ip_address(said["host"]) in TAILSCALE
    except ValueError: private = False
    if not private: raise Unready("host must be this computer's Tailscale address, which begins with 100.")
    if "table" in said and not (isinstance(said["table"],str) and Path(said["table"]).is_file()): raise Unready("There is no file at the table named in config.json")
    for k in ("server","model"):
        if not Path(said[k]).is_file(): raise Unready(f"There is no file at the {k} named in config.json")
    port = said.get("port",8878)
    if type(port) is not int or not 1024<=port<=65535: raise Unready("port must be a number from 1024 to 65535")
    return dict(said,port=port,context=said.get("context",32768))
def command(s,folder):
    return [s["server"],"--model",s["model"],*(["--ple",s["table"]] if "table" in s else []),"--alias",s["name"],"--host",s["host"],"--port",str(s["port"]),"--api-key-file",str(folder/"key"),
        "--ctx-size",str(s["context"]),"--reasoning","off","--no-webui","--sleep-idle-seconds",str(SLEEP)]
def firewall(address,port):
    """One rule that shuts the port to every IPv4 address but one. A block rule wins over any rule that lets the program in."""
    n = int(ipaddress.IPv4Address(address)); ip = lambda x:str(ipaddress.IPv4Address(x))
    return (f'New-NetFirewallRule -DisplayName "Atlas model: only the server" -Direction Inbound -Action Block -Protocol TCP '
            f'-LocalPort {port} -RemoteAddress "0.0.0.0-{ip(n-1)}","{ip(n+1)}-{ip(ALL)}"')

# ─── Talking to Atlas and the server ─────────────────────────────────────────
class Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a): return None
OPENER = urllib.request.build_opener(Stay,urllib.request.ProxyHandler({}))      # no proxy and no redirect, so the sign-in reaches Atlas or nobody
def tell(s,token,state):
    """Report, and hear whether the model is wanted. None when Atlas did not answer."""
    body = dict(request_id=uuid.uuid4().hex,state=state,model=s["name"])
    q = urllib.request.Request(s["atlas"].rstrip("/")+"/v1/local/report",data=json.dumps(body).encode(),headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
    try:
        with OPENER.open(q,timeout=8) as r: return json.load(r)["wanted"] is True
    except urllib.error.HTTPError as e:
        if e.code in (401,403): raise Unready("Atlas did not take the sign-in. A restore signs it out. HOST.md section 17 says how to give a new one") from None
        return None
    except (OSError,ValueError,KeyError,TypeError,http.client.HTTPException): return None
def answers(s):
    try:
        with OPENER.open(f"http://{s['host']}:{s['port']}/health",timeout=3) as r: return r.status==200
    except (OSError,http.client.HTTPException): return False

def job():
    """A Windows job that ends the server when this program ends, however it ends. None elsewhere."""
    if os.name!="nt": return None
    from ctypes import wintypes
    class Basic(ctypes.Structure): _fields_ = [("a",ctypes.c_int64),("b",ctypes.c_int64),("flags",wintypes.DWORD),("c",ctypes.c_size_t),("d",ctypes.c_size_t),("e",wintypes.DWORD),("f",ctypes.c_size_t),("g",wintypes.DWORD),("h",wintypes.DWORD)]
    class Extended(ctypes.Structure): _fields_ = [("basic",Basic),("io",ctypes.c_uint64*6),("i",ctypes.c_size_t),("j",ctypes.c_size_t),("k",ctypes.c_size_t),("l",ctypes.c_size_t)]
    k = ctypes.WinDLL("kernel32",use_last_error=True)
    k.CreateJobObjectW.restype = wintypes.HANDLE
    k.SetInformationJobObject.argtypes = [wintypes.HANDLE,ctypes.c_int,ctypes.c_void_p,wintypes.DWORD]
    k.AssignProcessToJobObject.argtypes = [wintypes.HANDLE,wintypes.HANDLE]
    handle = k.CreateJobObjectW(None,None); limits = Extended(); limits.basic.flags = 0x2000      # kill on close
    if not handle or not k.SetInformationJobObject(handle,9,ctypes.byref(limits),ctypes.sizeof(limits)): raise Unready("Windows would not make a job for the server")
    return lambda process:k.AssignProcessToJobObject(handle,int(process._handle))      # false when Windows refuses

class Host:
    def __init__(self,s,folder,token,start=None,clock=time.monotonic):
        self.s,self.folder,self.token,self.clock = s,folder,token,clock
        self.start = start or self.run
        self.server,self.games,self.wanted = None,Games(),False
        self.heard,self.game_at,self.failed_at,self.said = None,None,None,None
        self.hold = job() if start is None else None
    def run(self):
        with open(self.folder/"server.log","wb") as out:      # only the last start is kept, so it cannot fill the disk
            process = subprocess.Popen(command(self.s,self.folder),stdin=subprocess.DEVNULL,stdout=out,stderr=out,creationflags=NO_WINDOW)
        if self.hold and not self.hold(process):      # it could outlive this program and keep the card
            process.kill(); raise Unready("Windows would not tie the server to this program")
        return process
    def stop(self):
        if not self.server: return
        if self.server.poll() is None:
            self.server.terminate()
            try: self.server.wait(15)
            except subprocess.TimeoutExpired: self.server.kill(); self.server.wait(15)
        self.server = None
    def look(self):
        """One round. Gives what Atlas was told."""
        now = self.clock()
        game = self.games.seen(self.server.pid if self.server else None)
        if game is not False: self.game_at = now
        if self.server and self.server.poll() is not None: self.server,self.failed_at = None,now
        if self.heard is not None and now-self.heard>LOST: self.wanted = False
        held = self.game_at is not None and (game is not False or now-self.game_at<QUIET)
        failed = self.failed_at is not None and now-self.failed_at<AGAIN
        if not self.wanted or held or failed: self.stop()
        elif not self.server:
            try: self.server = self.start()
            except OSError: self.failed_at,failed = now,True
        state = "game" if held and self.wanted else "trouble" if failed and self.wanted else "off" if not self.server else "ready" if answers(self.s) else "starting"
        wanted = tell(self.s,self.token,state)
        if wanted is not None: self.wanted,self.heard = wanted,now
        if state!=self.said: note(self.folder/"log.txt",f"The model is {state}"); self.said = state
        return state

def alone():
    """Only one copy may run. The name is held until Windows ends this program."""
    if os.name!="nt": return True
    k = ctypes.WinDLL("kernel32",use_last_error=True); held = k.CreateMutexW(None,False,"AtlasModelHost")
    if ctypes.get_last_error()!=183: return True
    k.CloseHandle(ctypes.c_void_p(held)); return False

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--folder",default=str(Path.home()/"AtlasModel"))
    p.add_argument("--check",action="store_true",help="say once what it sees, and start nothing")
    p.add_argument("--firewall",metavar="ADDRESS",help="print the firewall rule for the server's Tailscale address")
    p.add_argument("--port",type=int,default=8878,help=argparse.SUPPRESS)
    a = p.parse_args(argv); folder = Path(a.folder)
    if a.firewall: return print(firewall(a.firewall,a.port))
    try:
        s = settings(folder); token = dns_reporter.secret(folder/"token","token")
        if len(dns_reporter.secret(folder/"key","key"))<32: raise Unready("The key must be at least 32 characters")
        if a.check:
            if tell(s,token,"off") is None: raise Unready("Atlas did not answer")
            games = Games(); games.seen(None); game = games.seen(None)      # twice, as the counters are judged on two looks
            if game is None: raise Unready("Cannot tell whether a game runs, so the model would never start")
            return print(f"Settings are read and Atlas took the sign-in. Game now: {'yes' if game else 'no'}")
        for _ in range(30):      # a copy that is ending still holds the name
            if alone(): break
            time.sleep(1)
        else: return
        host = Host(s,folder,token)
        try:
            while True:
                host.look(); time.sleep(LOOK)
        finally: host.stop()
    except (Unready,SystemExit) as e:
        if e.__class__ is SystemExit and not e.code: raise
        why = str(e.code if isinstance(e,SystemExit) else e)
        if not a.check: note(folder/"log.txt",f"Failed: {why}")
        sys.exit(why)
    except Exception as e:
        note(folder/"log.txt",f"Failed: {type(e).__name__}"); raise
if __name__=="__main__": main()
