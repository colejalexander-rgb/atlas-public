"""REAL-5 and REAL-7 with real containers: the loop's home beside a made-up Atlas. It gets no network to a provider, so nothing real can start.
Run only where ATLAS_NEEDS_AGENTS=1 asks for it, with the images atlas-agents-test-atlas and atlas-agents-test-agents built before."""
import json, os, subprocess, tempfile, time, unittest
from pathlib import Path

ATLAS,NAME = Path(__file__).resolve().parent.parent/"atlas","atlas-agents-test"
QUICK = "services: {atlas: {ports: !override [], healthcheck: {interval: 2s}}}\n"
@unittest.skipUnless(os.environ.get("ATLAS_NEEDS_AGENTS"),"needs Docker and two images")
class Beside(unittest.TestCase):
    def test_it_builds_waits_and_holds_what_it_should_and_no_more(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d)/"env").write_text(f"COMPOSE_PROJECT_NAME={NAME}\nATLAS_OWNER_TOKEN={'made-up-'*5}\n"); (Path(d)/"quick.yaml").write_text(QUICK)
            def run(*a,code=0,**kw):
                r = subprocess.run(["docker","compose","--project-directory",str(ATLAS),"--env-file",d+"/env","-f",str(ATLAS/"compose.yaml"),"-f",d+"/quick.yaml","-f",str(ATLAS/"compose.agents.yaml"),*a],capture_output=True,text=True,timeout=600,**({"stdin":subprocess.DEVNULL} if "input" not in kw else {}),**kw)
                if code is not None: self.assertEqual(r.returncode,code,r.stderr[-1500:])
                return r.stdout
            inside = lambda *a,**kw:run("exec","-T","agents",*a,**kw)
            def comes(what,most):
                end = time.monotonic()+most; s = {}
                while time.monotonic()<end:
                    said = inside("python3","-B","/work/code/atlas/agents_home.py","--look",code=None).strip()
                    if said and (s := json.loads(said.splitlines()[-1]))["built"] and s["what"]==what: return
                    time.sleep(1)
                self.fail(f"{s} {run('logs','agents')[-2000:]}")
            self.addCleanup(lambda:subprocess.run(["docker","compose","-p",NAME,"down","-v"],capture_output=True))
            run("up","-d","--wait","--no-build"); comes("signins",500)
            self.assertIn('"mode":"simulation"',inside("python3","-c","import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/v1/health').read().decode())"))
            inside("sh","-c","touch /keys/x || touch /opt/x",code=1); self.assertNotIn("docker.sock",run("exec","-T","atlas","sh","-c","ls /var/run /run; cat /proc/mounts")); self.assertIn("0000000000000000",inside("sh","-c","grep CapEff /proc/self/status"))
            token = json.loads(inside("python3","-c","import json,sys,urllib.request as u; print(u.urlopen(u.Request('http://127.0.0.1:8000/v1/identities',data=json.dumps(dict(name='look',scopes=['read'],request_id='a')).encode(),headers={'Authorization':'Bearer '+sys.stdin.read().strip(),'Content-Type':'application/json'})).read().decode())",input="made-up-"*5))["token"]
            inside("sh","-c","umask 077; cat > /work/signins.json",input=json.dumps(dict(loop=token,worker="w"*40,reviewer="r"*40))); comes("key",60)
            t = time.monotonic(); run("stop","agents"); self.assertLess(time.monotonic()-t,20)

if __name__=="__main__": unittest.main()
