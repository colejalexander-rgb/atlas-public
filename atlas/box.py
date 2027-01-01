"""A throwaway container for whatever an agent runs. Nothing of the computer is shared with it.

A job's files are copied in and its result is copied out, so the container has no folder, token, network or Docker control.
What comes out is untrusted: take() limits its size and writes regular files and links into the job's own folder only.
The container lives as long as its worker holds its input open, so it ends even when the worker is killed.
"""
import os, re, shutil, stat, subprocess, sys, tarfile, tempfile, time, uuid
from pathlib import Path
from providers import Off
from settings import NEW, OLD, setting

HERE = Path(__file__).resolve().parent
JOB,HOME,NOTES = "/job","/tmp/home","/tmp/progress"
SIZE = 128        # megabytes a job's folder may hold
FILES = 20_000    # and how many files
DEEP = 60         # and how deep its folders go. Python and Git both give up on endless ones
STARTING = 120    # seconds Docker gets for one step of its own. A slow disk needs 40 to start a container (STICK-01)
LIMITS = ["--network","none","--read-only","--cap-drop","ALL","--security-opt","no-new-privileges","--user","10001:10001",
    "--memory","768m","--memory-swap","768m","--cpus","1","--pids-limit","256","--shm-size","16m","--ulimit","core=0",
    "--tmpfs",f"{JOB}:rw,exec,nosuid,nodev,size={SIZE}m,nr_inodes={FILES*2},uid=10001,gid=10001,mode=0700","--tmpfs","/tmp:rw,exec,nosuid,nodev,size=64m,nr_inodes=5000,mode=1777"]

class Bad(Exception):
    """The job left something that cannot be taken out safely. It is the job's failure, not the sandbox's."""

def quiet():
    """The environment for Docker's own program: what the person has, without Atlas's tokens."""
    return {k:v for k,v in os.environ.items() if not k.startswith((NEW,OLD))}
def docker(*args,seconds=STARTING,**more):
    try: return subprocess.run(["docker",*args],capture_output=True,env=quiet(),timeout=seconds,**({} if "input" in more else {"stdin":subprocess.DEVNULL}),**more)
    except FileNotFoundError: raise Off("Docker is not installed here, so there is no sandbox and nothing starts") from None
    except subprocess.TimeoutExpired: raise Off(f"Docker did not answer within {seconds:.0f} seconds") from None

def label():
    """What this computer's boxes are found by. Tests that run side by side use their own."""
    return "atlas.box="+setting("BOX_LABEL","agent")
def gitish(part): return part.casefold().rstrip(". ") in (".git","git~1")
def unpack(archive,folder):
    """Replace what is in the folder by what the archive holds. Returns what was left out.
    Git's own files are never replaced: they say where the history is and what Git may run on this computer."""
    folder,links,out,total = Path(folder).resolve(),[],set(),0
    for old in folder.iterdir():
        if old.name==".git": continue
        if old.is_dir() and not old.is_symlink(): shutil.rmtree(old)
        else: old.unlink()
    try:
        with tarfile.open(archive,"r:") as t:      # never compressed, so it cannot grow while it is read
            for n,m in enumerate(t):
                if n>FILES: raise Bad(f"The job left more than {FILES} files")
                parts = [p for p in m.name.split("/") if p not in ("",".")]
                if not parts: continue
                if m.name.startswith("/") or ".." in parts: raise Bad("The job left a file outside its folder")
                if len(parts)>DEEP: raise Bad(f"The job left folders more than {DEEP} deep")
                if any(map(gitish,parts)): out.add("Git files of its own"); continue
                path = folder.joinpath(*parts)
                if m.isdir(): path.mkdir(parents=True,exist_ok=True)
                elif m.issym(): links.append((path,m.linkname))
                elif m.isreg() and not m.issparse():
                    total += m.size
                    if m.size<0 or total>SIZE<<20: raise Bad(f"The job left more than {SIZE} MB")
                    path.parent.mkdir(parents=True,exist_ok=True)
                    with open(path,"xb") as f: shutil.copyfileobj(t.extractfile(m),f)
                    path.chmod(0o755 if m.mode&stat.S_IXUSR else 0o644)
                else: out.add("special files")
        # Links come last, so that no file or folder is ever made through one, and no link is made through another.
        for path,_ in links: path.parent.mkdir(parents=True,exist_ok=True)
        for path,target in links:
            if path.parent.resolve()!=path.parent: raise Bad("The job left a link inside a link")
            path.symlink_to(target)
    except (OSError,tarfile.TarError,ValueError,EOFError,RecursionError,MemoryError) as e: raise Bad(f"What the job left could not be read: {type(e).__name__}") from None
    return sorted(out)

class Box:
    """with Box(image) as b: put files in, run commands through b.command, take files out.
    With a gateway (gate.py) it also gets that gateway's small folder, to read only, and still no network of its own."""
    def __init__(self,image,gate=None):
        if not re.fullmatch(r"[a-z0-9][A-Za-z0-9._/:@-]{0,199}",image or ""): raise Off("That is not the name of a sandbox image")
        self.image,self.name,self.gone,self.left_out,self.p,self.gate = image,"atlas-box-"+uuid.uuid4().hex,None,[],None,gate
    def __enter__(self):
        if docker("image","inspect",self.image).returncode: raise Off(f"The sandbox {self.image} is missing or Docker is not running, so nothing starts. See atlas/box.Dockerfile")
        for old in docker("ps","-aq","--filter","label="+label(),"--filter","status=exited").stdout.decode().split(): docker("rm",old)
        self.p = subprocess.Popen(["docker","run","-i","--rm","--pull","never","--log-driver","none","--name",self.name,"--label",label(),*LIMITS,*(self.gate.mount if self.gate else []),"--entrypoint","cat",self.image],
            env=quiet(),stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
        try:
            until = time.monotonic()+STARTING
            while docker("exec",self.name,"mkdir","-p",HOME,NOTES).returncode:
                if self.p.poll() is not None or time.monotonic()>until: raise Off("The sandbox did not start, so nothing runs")
                time.sleep(.05)
            if self.gate: self.relay(until)
        except BaseException: self.close(); raise
        return self
    def relay(self,until):
        """Start what carries a program's requests to the gateway's socket (gate_relay.py), and wait until it listens."""
        from gate import PORT
        docker("exec","-d",self.name,"python3","-B","/opt/agent/gate_relay.py")
        while docker("exec",self.name,"python3","-c",f"import socket; socket.create_connection(('127.0.0.1',{PORT}),1)").returncode:
            if self.p.poll() is not None or time.monotonic()>until: raise Off("The way to the gateway did not open, so nothing runs")
            time.sleep(.05)
    def __exit__(self,*_): self.close()
    def close(self):
        """End it with everything in it. gone is True only once Docker says that it does not exist any more."""
        try:
            self.p.stdin.close()
            docker("rm","-f",self.name)
            for _ in range(40):
                r = docker("ps","-aq","--filter",f"name=^/{self.name}$")
                self.gone = r.returncode==0 and not r.stdout.strip()
                if self.gone: break
                time.sleep(.05)
        except (Off,OSError): self.gone = False
        finally:
            if self.p.poll() is None: self.p.kill()
            self.p.wait()
    def command(self,cmd,hears=False,**env):
        """The same command, to be run inside. hears: it gets what stands on this program's input. Python and Atlas's own pretend AI have another place there."""
        own = lambda x:"python3" if x==sys.executable else "/opt/agent/"+x[len(str(HERE))+1:] if x.startswith(str(HERE)+os.sep) else x
        return ["docker","exec",*(["-i"] if hears else []),"-w",JOB,*(x for k,v in {"HOME":HOME,"PYTHONDONTWRITEBYTECODE":"1",**(self.gate.env if self.gate else {}),**env}.items() for x in ("-e",f"{k}={v}")),self.name,*map(own,cmd)]
    def put(self,folder,into=JOB,seconds=STARTING):
        with tempfile.TemporaryFile() as f:
            try:
                with tarfile.open(fileobj=f,mode="w") as t: t.add(folder,".",filter=lambda m:None if any(map(gitish,m.name.split("/"))) else m)
            except RecursionError: raise Bad("The job's folders are too deep") from None
            f.seek(0)
            try: r = subprocess.run(["docker","exec","-i",self.name,"tar","-xf","-","--no-same-owner","-C",into],stdin=f,capture_output=True,env=quiet(),timeout=max(1,seconds))
            except subprocess.TimeoutExpired: raise Off("Copying the job into the sandbox took too long") from None
        if r.returncode: raise Bad("The job's files do not fit in the sandbox")
    def take(self,folder,seconds=STARTING):
        """End what still runs inside, then copy the job's folder out."""
        docker("exec",self.name,"sh","-c","kill -9 -1")
        with tempfile.NamedTemporaryFile() as f:
            p = subprocess.Popen(["docker","exec",self.name,"tar","-cf","-","--hard-dereference","-C",JOB,"."],stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.DEVNULL,env=quiet(),start_new_session=True)
            try:
                until = time.monotonic()+max(1,seconds)
                while p.poll() is None:
                    if os.fstat(f.fileno()).st_size>(SIZE+64)<<20: raise Bad(f"The job left more than {SIZE} MB")
                    if time.monotonic()>until: raise Bad("Copying the result out of the sandbox took too long")
                    time.sleep(.02)
            finally:
                if p.poll() is None: p.kill()
                p.wait()
            if p.returncode: raise Bad("The result could not be copied out of the sandbox")
            self.left_out = unpack(f.name,folder)
    def note(self,name,most=300_000):
        """A small file that the program writes about its progress, or None."""
        r = docker("exec",self.name,"head","-c",str(most),f"{NOTES}/{name}"); return r.stdout if r.returncode==0 else None
    def ask(self): docker("exec",self.name,"touch",f"{NOTES}/drain")
