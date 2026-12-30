"""Disposable real Uvicorn / CLI / server-restart acceptance. No external calls."""
import os,sys,subprocess,tempfile,socket,time,json,urllib.request
with tempfile.TemporaryDirectory() as d:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port=sock.getsockname()[1]
    base=f"http://127.0.0.1:{port}"
    token="smoke-worker-owner-"*3
    env={**os.environ,"ATLAS_DB":d+"/test.db","ATLAS_OWNER_TOKEN":token}
    def request(path,body=None,bearer=token):
        data=json.dumps(body).encode() if body is not None else None
        with urllib.request.urlopen(urllib.request.Request(base+"/v1/"+path,data=data,headers={"Authorization":"Bearer "+bearer,"Content-Type":"application/json"}),timeout=10) as r: return json.load(r)
    def start():
        p=subprocess.Popen([sys.executable,"-m","uvicorn","app:app","--host","127.0.0.1","--port",str(port)],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        for i in range(100):
            try:
                request("health");return p
            except OSError: time.sleep(.05)
        p.terminate();p.wait();raise RuntimeError("Server start blocked")
    p=start()
    try:
        worker_token=request("identities",{"request_id":"issue","name":"sample-worker","scopes":["worker"]})["token"]
        request("tasks",{"request_id":"create","id":"test","title":"synthetic Job Search"})
        def cli(rev):
            output=subprocess.check_output([sys.executable,"worker.py","test",str(rev),"--base",base,"--adapter","job-search"],env={**env,"ATLAS_WORKER_TOKEN":worker_token})
            return json.loads(output)
        assert cli(1)["status"]=="failed"
        claim=request("workers/claim",{"request_id":"claim-expiring","task_id":"test","revision":3,"ttl":3},worker_token)
        p.terminate();p.wait(timeout=10);p=start()
        assert request("workers/status",bearer=worker_token)["lease"]["lease_id"]==claim["lease_id"]
        time.sleep(max(0,claim["expires_epoch"]-time.time())+.1)
        assert request("workers/sweep",{"request_id":"sweep"})["reclaimed"]
        assert cli(5)["status"]=="review"
        assert request("tasks/test/accept",{"request_id":"accept","revision":7})["status"]=="accepted"
        overview=request("overview")
        assert [a["outcome"] for a in overview["attempts"]]==["failed","interrupted","passed"]
        assert overview["accepted"]==1 and overview["actual_paid_spend"]==0
        print("Real CLI + HTTP + restart lease recovery smoke passed (3 attempts, 1 accepted)")
    finally:
        p.terminate();p.wait(timeout=10)
