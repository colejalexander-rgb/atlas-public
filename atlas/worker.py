"""One-shot, no-live-provider scripted worker, with a fixed project adapter.
Only loopback HTTP is supported. No shell, network targets, or imported instructions.
"""
import http.client, time, urllib.error, argparse, json, sqlite3, urllib.parse, urllib.request, uuid
from pathlib import Path
from dataclasses import dataclass
from typing import Protocol
from settings import setting
@dataclass(frozen=True)
class Result:
    outcome:str
    evidence:str
class Adapter(Protocol):
    def run(self,attempt:int)->Result: ...
class JobFollowup:
    def run(self,attempt):
        # Deliberate failure on first attempt; subsequent retries use stable request key.
        # In-memory synthetic records only, never the actual job-search data.
        with sqlite3.connect(":memory:") as c:
            c.execute("CREATE TABLE reminders(request_id TEXT PRIMARY KEY)")
            c.execute("INSERT INTO reminders VALUES('sample')")
            try:
                c.execute(("INSERT" if attempt==1 else "INSERT OR IGNORE")+" INTO reminders VALUES('sample')")
            except sqlite3.IntegrityError:
                return Result("failed","Synthetic duplicate insert rejected; retry with idempotent insert")
            count=c.execute("SELECT count(*) FROM reminders").fetchone()[0]
            return Result("passed" if count==1 else "failed",f"Synthetic follow-up count={count}; expected 1")
class JobSearch:
    def run(self,attempt):
        from adapters.jobsearch.jobsearch import Tracker, screen
        fixtures=json.loads((Path(__file__).parent/"adapters/jobsearch/synthetic_jobs.json").read_text())
        sample=next(j for j in fixtures if j.get("synthetic") and screen(j)["lane"]=="ready")
        t=Tracker(":memory:")
        try:
            key=t.add(sample,"2026-12-27")
            assert t.event(key,"sample-apply","applied","2026-12-27","DEMO","2027-01-04")=="recorded"
            try:
                replay=t.event(key,"changed-id" if attempt==1 else "sample-apply","applied","2026-12-27","DEMO","2027-01-04")
            except ValueError:
                return Result("failed","Synthetic Job Search tracker rejected a second application; retry exact request ID")
            summary=t.summary("2027-01-04")
            passed=replay=="duplicate" and summary["applications_recorded"]==1 and len(summary["followups_due"])==1
            return Result("passed" if passed else "failed",f"Synthetic Job Search: replay={replay}; applications={summary['applications_recorded']}, due={len(summary['followups_due'])}; expected 1 each")
        finally:
            t.db.close()
ADAPTERS={"job-followup":JobFollowup(),"job-search":JobSearch()}
def base_url(raw):
    u=urllib.parse.urlsplit(raw)
    if u.scheme!="http" or u.hostname not in ("127.0.0.1","localhost") or u.username or u.password or u.path not in ("","/") or u.query or u.fragment:
        raise ValueError("Worker requires an explicit loopback HTTP base URL")
    return raw.rstrip("/")
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): raise ValueError("Redirect denied")
def post(base,token,path,body,patience=None,area="workers"):
    """Send one request, or read when there is no body. Retry ambiguous failures three times, or for patience seconds if given."""
    # No environmental proxies, redirects, or external URL resolution.
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    if body is not None: body={"request_id":uuid.uuid4().hex,**body}
    # Reuse serialized bytes after an ambiguous transport failure.
    req=urllib.request.Request(base_url(base)+"/v1/"+area+"/"+path,data=body and json.dumps(body).encode(),headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
    deadline=None if patience is None else time.monotonic()+patience
    retry=0
    while True:
        retry+=1
        pause=min(2,0.25*retry)
        remaining=10 if deadline is None else deadline-time.monotonic()
        last=retry>=3 if deadline is None else remaining<=pause
        try:
            with opener.open(req,timeout=max(1,min(10,remaining))) as r:
                return json.load(r)
        except urllib.error.HTTPError as error:
            if error.code not in (502,503,504) or last:
                raise
        except (OSError,http.client.IncompleteRead,json.JSONDecodeError):
            if last:
                raise
        time.sleep(pause)
def run(base,token,task,revision,adapter="job-followup"):
    began=time.monotonic()
    lease=post(base,token,"claim",{"task_id":task,"revision":revision,"adapter":adapter})
    result=ADAPTERS[lease["adapter"]].run(lease["attempt"])
    # Finished work is worth delivering until the lease ends. After that the server refuses it.
    patience=lease["expires_epoch"]-lease["started_epoch"]-(time.monotonic()-began)
    return post(base,token,"finish",{"lease_id":lease["lease_id"],"outcome":result.outcome,"evidence":result.evidence},max(0,patience))
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("task")
    p.add_argument("revision",type=int)
    p.add_argument("--base",default="http://127.0.0.1:8876")
    p.add_argument("--adapter",choices=sorted(ADAPTERS),default="job-followup")
    a=p.parse_args()
    token=setting("WORKER_TOKEN")
    if not token: p.error("Set ATLAS_WORKER_TOKEN privately")
    print(json.dumps(run(a.base,token,a.task,a.revision,a.adapter)))
