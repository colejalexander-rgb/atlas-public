"""The first thing in the container `agents` (TEAM-03): fetch the code of the Atlas that runs beside it, and run agents_home.py from it.

It stays in its image as it is, so it does as little as it can. It asks Docker which image Atlas runs from, copies Atlas's own
files out of that image and starts them. After an update, or a way back, it ends them and takes the other code. It never ends
by itself, because a container that ends would make an update of Atlas fail.
"""
import os, shutil, signal, socket, subprocess, sys, threading, time
from pathlib import Path

WORK = Path(os.environ.get("ATLAS_AGENTS_WORK","/work")); PROJECT = os.environ.get("ATLAS_AGENTS_PROJECT","atlas")
LOOK = float(os.environ.get("ATLAS_AGENTS_LOOK","10"))      # seconds between two looks at what runs
ENDING = 40                                                 # seconds that what runs gets to end its sandbox
HERE,THERE = ("127.0.0.1",int(os.environ.get("ATLAS_AGENTS_PORT","8000"))),("atlas",8000)

def say(text): print(text,flush=True)
def docker(*args,seconds=120):
    try: r = subprocess.run(["docker",*args],capture_output=True,text=True,errors="replace",stdin=subprocess.DEVNULL,timeout=seconds)
    except (OSError,subprocess.TimeoutExpired) as e: raise RuntimeError(f"Docker did not answer: {type(e).__name__}") from None
    if r.returncode: raise RuntimeError(f"Docker said no: {r.stderr.strip()[-200:]}")
    return r.stdout.strip()
def runs():
    """The image that Atlas runs from now, or None while it is away."""
    found = docker("ps","-q","--filter","status=running","--filter",f"label=com.docker.compose.project={PROJECT}","--filter","label=com.docker.compose.service=atlas").split()
    return docker("inspect","--format","{{.Image}}",found[0]) if len(found)==1 else None
def fetch(image):
    """Atlas's own files, out of its image. Nothing of the running container or its data is touched."""
    new,code = WORK/"code.new",WORK/"code"
    shutil.rmtree(new,ignore_errors=True); new.mkdir(parents=True); made = docker("create",image)
    try: docker("cp",f"{made}:/srv/atlas",str(new/"atlas"),seconds=300)
    finally: docker("rm",made)
    shutil.rmtree(code,ignore_errors=True); new.rename(code)
    return code/"atlas"/"agents_home.py"

def carry(a,b):
    try:
        while data := a.recv(65536): b.sendall(data)
    except OSError: pass
    finally:
        for s,how in ((b,socket.SHUT_WR),(a,socket.SHUT_RD)):
            try: s.shutdown(how)
            except OSError: pass
def meet(one):
    try: other = socket.create_connection(THERE,10)
    except OSError: one.close(); return
    with one,other:
        other.settimeout(None); back = threading.Thread(target=carry,args=(other,one),daemon=True); back.start(); carry(one,other); back.join()
def door():
    """Atlas answers only at an address of the computer itself, so it gets one here. Nobody outside this container reaches it."""
    s = socket.create_server(HERE)
    def wait():
        while True: threading.Thread(target=meet,args=(s.accept()[0],),daemon=True).start()
    threading.Thread(target=wait,daemon=True).start()

def main():
    child = image = None; told = None
    def end():
        if child and child.poll() is None:
            child.terminate()
            try: child.wait(ENDING)
            except subprocess.TimeoutExpired: child.kill(); child.wait()
    def stop(*_): raise SystemExit(0)
    signal.signal(signal.SIGTERM,stop); door()
    try:
        while True:
            try:
                now = runs()
                if now and now!=image: end(); child = None; program = fetch(now); image = now; said = "The code of the Atlas beside this is "+now[7:19]; say(said)
                if image and (child is None or child.poll() is not None):
                    if not program.exists(): said = "This version of Atlas has no agents_home.py, so nothing runs"
                    else: child = subprocess.Popen([sys.executable,"-B",str(program)],cwd=program.parent); said = None
                elif not image: said = "Atlas does not run here yet"
                else: said = None
            except (RuntimeError,OSError) as e: said = str(e)
            if said and said!=told: say(said)
            told = said; time.sleep(LOOK)
    finally: end()

if __name__=="__main__": main()
