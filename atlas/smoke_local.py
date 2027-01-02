"""LOCAL-01 in Chromium, against a pretend model server on loopback: switch on, write, a game, and no other AI."""
import json, os, socket, subprocess, sys, tempfile, time, urllib.request
from contextlib import contextmanager
from unittest.mock import patch
from browser_case import TOKEN, browser, looks, picture, section, sideways, sign_in
from test_local_model import KEY, Model
from pretend_openai import OpenAI

# The addresses of OpenAI are fixed in the code, so that no setting can send a key elsewhere. Only this test changes them.
START = "import sys,app,storage,chatgpt,uvicorn;chatgpt.AUTH=sys.argv[1];chatgpt.API=sys.argv[1]+'/v1';storage.READ_WAIT=storage.WRITE_WAIT;uvicorn.run(app.app,host='127.0.0.1',port=int(sys.argv[2]),log_level='critical')"
@contextmanager
def atlas(folder,ai):
    with socket.socket() as k: k.bind(("127.0.0.1",0)); port = k.getsockname()[1]
    p = subprocess.Popen([sys.executable,"-c",START,ai.url,str(port)],env={**os.environ,"ATLAS_DB":folder+"/test.db","ATLAS_OWNER_TOKEN":TOKEN})
    url = f"http://127.0.0.1:{port}"
    try:
        for _ in range(100):
            try: urllib.request.urlopen(url+"/v1/health").close(); break
            except OSError: time.sleep(.1)
        else: raise RuntimeError("Server did not start")
        yield url
    finally: p.terminate(); p.wait(timeout=10)
problems = []
def expect(ok,what): problems.append(what) if not ok else None
def post(url,path,**body):
    post.n += 1; q = urllib.request.Request(url+"/v1/"+path,data=json.dumps(dict(body,request_id=f"c{post.n}")).encode(),headers={"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"}); return json.load(urllib.request.urlopen(q))
post.n = 0
def write(page,text): page.get_by_label("Message").fill(text); page.get_by_role("button",name="Send",exact=True).click()
def last(page): return page.locator(".said").last

model,ai = Model(),OpenAI()
with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,ATLAS_MODEL_URL=f"http://127.0.0.1:{model.server_port}",ATLAS_MODEL_KEY=KEY), atlas(d,ai) as url, browser() as b:
    errors = []; page = b.new_page(viewport=dict(width=390,height=844)); page.on("pageerror",lambda e:errors.append(str(e)))
    helper = post(url,"identities",name="helper",scopes=["report"])["token"]
    def report(state):
        q = urllib.request.Request(url+"/v1/local/report",data=json.dumps(dict(request_id="r",state=state,model="made-up-model")).encode(),headers={"Authorization":"Bearer "+helper,"Content-Type":"application/json"}); return json.load(urllib.request.urlopen(q))
    sign_in(page,url); section(page,"Settings")
    page.get_by_role("button",name="Switch on the model on my PC").click(); page.get_by_role("button",name="Switch off the model on my PC").wait_for()
    report("ready"); section(page,"Chat"); page.get_by_label("AI and model").locator("option",has_text="made-up-model").wait_for(state="attached",timeout=20000)
    page.get_by_label("AI and model").select_option("local:made-up-model")
    expect("The text stays at home" in page.locator(".plan").inner_text(),"no word that it stays at home")
    write(page,"A private note"); page.get_by_text("From home").wait_for(); expect("My PC · made-up-model" in last(page).inner_text(),"who answered"); picture(page,"chat-my-pc")
    page.get_by_text("This chat stays on My PC").wait_for()
    expect(page.get_by_label("AI and model").locator("optgroup").evaluate_all("g=>g.map(x=>x.label)")==["My PC"],"another AI is offered for a private chat")
    report("game"); page.get_by_text("A game is running on the desktop").wait_for(timeout=20000)
    expect(page.get_by_role("button",name="Send",exact=True).is_disabled(),"it can send during a game")
    expect(not sideways(page),"the page scrolls sideways"); expect(not errors,f"script errors: {errors}")
assert not problems,problems
print("smoke_local passed")
