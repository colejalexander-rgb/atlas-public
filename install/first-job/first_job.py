"""One job for the real Claude Code program, by hand, on a disposable repository and a disposable Atlas of its own.
It follows "The first job, by hand" in docs/ai/ACTIVATION.md. Nothing of the installed Atlas is touched.

  python first_job.py ATLAS_FOLDER KEYS_FOLDER [STAND_IN_JSON]
With a stand-in it is a rehearsal. Without one the gateway leads to the provider itself. The sign-in is never printed.
"""
import json, os, secrets, socket, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path
HERE,KEYS = Path(sys.argv[1]).resolve(),sys.argv[2]
STAND_IN = sys.argv[3] if len(sys.argv)>3 else None
sys.path.insert(0,str(HERE)); import sample_work
PROMPT = ("In followup.py, make add(saved, request) append the request to the list saved unless it is already in it. "
          "Say in a docstring why a repeated request is ignored. Change no other file.")
TASK = "first-real-job"
def hidden(text):
    try: secret = (Path(KEYS)/"claude").read_text().strip()
    except OSError: return text
    return text.replace(secret,"[removed]") if secret else text
with tempfile.TemporaryDirectory() as d:
    with socket.socket() as s: s.bind(("127.0.0.1",0)); port = s.getsockname()[1]
    base,owner,n = f"http://127.0.0.1:{port}",secrets.token_hex(24),0
    env = {k:v for k,v in os.environ.items() if not k.startswith(("ATLAS_","RELAY_"))}
    server = subprocess.Popen([sys.executable,"-m","uvicorn","app:app","--host","127.0.0.1","--port",str(port)],cwd=HERE,env={**env,"ATLAS_DB":d+"/r.db","ATLAS_OWNER_TOKEN":owner},stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        for _ in range(200):
            try: urllib.request.urlopen(base+"/v1/health").close(); break
            except OSError: time.sleep(.05)
        def api(path,**body):
            global n; n += 1
            r = urllib.request.Request(base+"/v1/"+path,data=json.dumps(dict(body,request_id=f"q{n}")).encode() if body or "/" in path and "attempts" not in path else None,
                headers={"Authorization":"Bearer "+owner,"Content-Type":"application/json"})
            with urllib.request.urlopen(r) as f: return json.load(f)
        token = api("identities",name="first-job",scopes=["worker"])["token"]
        api("providers/claude/switch",revision=1,enabled=True); api("tasks",id=TASK,title="The first real job")
        repo = sample_work.make(Path(d)/"repo")
        cmd = [sys.executable,str(HERE/"isolated.py"),TASK,"1","--base",base,"--repo",str(repo),"--protect","test_followup.py","--box","atlas-box-claude","--gate","atlas-gate",
               "--provider","claude","--prompt",PROMPT,"--effort","low","--test",json.dumps(["python3","-B","test_followup.py"]),"--proof","{}","--ttl","60",*(["--stand-in",STAND_IN] if STAND_IN else [])]
        started = time.time()
        try: r = subprocess.run(cmd,env={**env,"ATLAS_WORKER_TOKEN":token,"ATLAS_GATE_KEYS":KEYS},capture_output=True,text=True,timeout=900); code,said = r.returncode,r.stdout+r.stderr
        except subprocess.TimeoutExpired as e: code,said = "timed out after 900 seconds",str(e.stdout or "")+str(e.stderr or "")
        attempts = [a for a in api("overview")["attempts"] if a["task"]==TASK]
        result = api(f"tasks/{TASK}/attempts/1/result") if attempts else {}
        paused = [p for p in api("overview")["providers"] if p["name"]=="claude"]
        print(hidden(json.dumps(dict(real=not STAND_IN,exit=code,seconds=round(time.time()-started),worker_said=said[-3000:],attempt=attempts[-1] if attempts else None,provider=paused,
            diff=str(result.get("diff"))[-4000:],log=str(result.get("log"))[-8000:]),indent=1)))
    finally: server.terminate(); server.wait()
