"""ADV-8 in Chromium: the owner switches the two advisors on, asks, and reads every state. A pretend OpenAI and a worker that this test plays."""
import json, os, socket, subprocess, sys, tempfile, time, urllib.error, urllib.request
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlencode
from browser_case import TOKEN, browser, comes, looks, picture, section, sideways, sign_in
from pretend_openai import OpenAI, said

# The addresses of OpenAI are fixed in the code, so that no setting can send a key elsewhere. Only tests change them. Atlas looks for a question to send often.
START = "import sys,app,advisors,chatgpt,storage,uvicorn;advisors.LOOK=.3;chatgpt.AUTH=sys.argv[1];chatgpt.API=sys.argv[1]+'/v1';storage.READ_WAIT=storage.WRITE_WAIT;uvicorn.run(app.app,host='127.0.0.1',port=int(sys.argv[2]),log_level='critical')"
@contextmanager
def atlas(folder,ai):
    words = Path(folder)/"words.txt"; words.write_text("# made up\nZebracorp\n",encoding="utf-8")
    with socket.socket() as k: k.bind(("127.0.0.1",0)); port = k.getsockname()[1]
    p = subprocess.Popen([sys.executable,"-c",START,ai.url,str(port)],env={**os.environ,"ATLAS_DB":folder+"/test.db","ATLAS_OWNER_TOKEN":TOKEN,"ATLAS_CHAT":"on","ATLAS_PRIVATE_WORDS":str(words)})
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
def call(url,path,body=None,token=TOKEN):
    call.n += 1; data = None if body is None else json.dumps(dict(body,request_id=f"a{call.n}")).encode()
    q = urllib.request.Request(url+"/v1/"+path,data=data,headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"}); return json.load(urllib.request.urlopen(q))
call.n = 0

NASTY = "<img src=x onerror=\"document.title='bad'\"><script>document.title='bad'</script> [a](javascript:1) "+"W"*300
ai = OpenAI()
with tempfile.TemporaryDirectory() as d, atlas(d,ai) as url, browser() as b:
    errors = []; page = b.new_page(viewport=dict(width=1440,height=900)); page.on("pageerror",lambda e:errors.append(str(e)))
    card = lambda name:page.locator(".advisors>.host",has=page.get_by_role("heading",name=name,exact=True)); says = lambda name:card(name).inner_text()
    row = lambda n:page.locator(".asked .item").filter(has_text=f"Question {n} to"); word = lambda n:row(n).locator(".row b").inner_text()
    fresh = lambda:page.evaluate("checkStatus()"); focused = lambda:page.evaluate("document.activeElement.textContent")
    def press(name,where=None): n = (where or page).get_by_role("button",name=name,exact=True); n.focus(); page.keyboard.press("Enter")
    def settings(name):
        box = card(name).locator("details")
        if not box.evaluate("n=>n.open"): box.locator("summary").focus(); page.keyboard.press("Enter")
    def ask(who,text,lean=""):
        if not page.locator(".ask").evaluate("n=>n.open"): page.get_by_text("Ask an advisor",exact=True).click()
        page.get_by_label("Advisor to ask").select_option(who); page.get_by_label("Your question").fill(text); page.get_by_label("What you would do (optional)").fill(lean); press("Ask")
    # Both are off at first, and say so.
    sign_in(page,url,to="Agents"); card("Fable").wait_for()
    expect(all(w in says("Fable") for w in ("Off","2 of 2","Fable is switched off.","The question waits")),"Fable at first: "+says("Fable"))
    expect(all(w in says("Astra") for w in ("Off","1 of 1","Astra is switched off.","None chosen","Atlas will ask ChatGPT by itself","use your ChatGPT plan")),"Astra at first: "+says("Astra"))
    expect("Nothing is asked yet." in page.locator(".asked").inner_text(),"an empty list")
    ask("fable","Anyone?"); page.locator(".ask").get_by_text("Fable is switched off",exact=False).first.wait_for(); expect(page.get_by_label("Your question").input_value()=="Anyone?","a refused question is lost"); page.get_by_label("Your question").fill("")
    # A switch: by keyboard, which keeps it. Astra needs a sign-in first.
    press("Agree and switch on Astra"); card("Astra").get_by_text("Sign in with ChatGPT first").wait_for(); expect("Off" in says("Astra"),"on without a sign-in")
    press("Switch on Fable"); card("Fable").get_by_role("button",name="Switch off Fable").wait_for(); expect(comes(focused,"Switch off Fable")=="Switch off Fable","the switch loses the keyboard: "+focused()); expect("Claude is switched off for agents." in says("Fable"),"why Fable is not asked: "+says("Fable"))
    call(url,"providers/claude/switch",dict(revision=next(p for p in call(url,"overview")["providers"] if p["name"]=="claude")["revision"],enabled=True))
    # The number a week, typed while a check comes by.
    settings("Fable"); count = page.get_by_label("Questions a week for Fable"); count.fill("9"); fresh(); page.wait_for_timeout(400); expect(count.input_value()=="9","a check wipes what is typed"); count.fill("99"); press("Save Fable settings"); card("Fable").get_by_text("Choose a number from 0 to 20.").wait_for(); count.fill("9"); page.get_by_label("When Fable’s limit is reached").select_option("opus"); press("Save Fable settings")
    expect(comes(lambda:"9 of 9" in says("Fable"),True) and "Opus answers instead" in says("Fable"),"the saved settings: "+says("Fable"))
    # Sign in, agree, choose the model.
    back = ai.approve(call(url,"chat/chatgpt/sign-in",{})["address"]); urllib.request.urlopen(url+"/v1/chat/chatgpt/callback?"+urlencode(back)).close()
    press("Agree and switch on Astra"); card("Astra").get_by_text("You agreed",exact=False).wait_for(); expect("Choose a model for Astra first." in says("Astra"),"without a model: "+says("Astra"))
    settings("Astra"); chooser = page.get_by_label("Model for Astra"); expect(comes(lambda:chooser.locator("option").all_inner_texts(),["Not chosen","Test model","Small test model"])==["Not chosen","Test model","Small test model"],f"the models: {chooser.locator('option').all_inner_texts()}")
    chooser.select_option("gpt-test"); press("Save Astra settings"); expect(comes(lambda:"gpt-test" in says("Astra"),True),"the chosen model: "+says("Astra"))
    # Astra: Atlas sends by itself. The question and the answer are shown as text, exactly.
    ai.go.clear(); ai.answers.append(said("Take the first. ",NASTY)); ask("astra","Which of the two? "+NASTY,"The second"); page.locator(".ask").get_by_text("Kept as question 1.",exact=False).wait_for(); expect(page.get_by_label("Your question").input_value()=="","the asked text stays")
    expect(comes(lambda:len(ai.asked),1)==1,"nothing is sent"); fresh(); expect(comes(lambda:word(1),"Asking")=="Asking",f"asking: {page.locator('.asked').inner_text()!r}"); ai.go.set()
    expect(comes(lambda:(fresh(),page.wait_for_timeout(200),word(1))[2],"Answered")=="Answered","answered: "+word(1)); expect("Answered by gpt-test" in row(1).inner_text() and "0 of 1" in says("Astra") and "This week’s questions are used." in says("Astra"),"after the answer: "+row(1).inner_text()+says("Astra"))
    press("Read question 1"); row(1).get_by_text("What was sent: question").wait_for(); expect(comes(focused,"Hide question 1")=="Hide question 1","reading loses the keyboard: "+focused())
    exact = lambda name:row(1).get_by_role("region",name=name).text_content(); q = call(url,"advisors/1")
    expect(exact("What was sent: question")==q["text"]==ai.asked[0]["input"][0]["content"] and exact("What was sent: instructions")==q["about"]==ai.asked[0]["instructions"],"not exactly what was sent")
    expect(exact("Advice from gpt-test. It decides nothing.")=="Take the first. "+NASTY and "Tokens in 7, out 3" in row(1).inner_text(),"the advice: "+row(1).inner_text())
    expect(page.locator("#ws-content img, #ws-content script").count()==0 and page.title()!="bad","text became part of the page")
    # Fable, with this test as the worker: every other state.
    worker = call(url,"identities",dict(name="w",scopes=["worker"]))["token"]
    begin = lambda n:call(url,f"advisors/{n}/begin",{},worker)["claim"]; give = lambda n,claim,outcome,text:call(url,f"advisors/{n}/give",dict(claim=claim,outcome=outcome,text=text,model="claude-fable-5-1"),worker)
    more = lambda *ns:[call(url,"advisors/ask",dict(advisor="fable",question=f"Fable question {n}")) for n in ns]; more(2,3,4,5,6)
    give(2,begin(2),"answered",NASTY); give(3,begin(3),"failed","The model stopped "+NASTY); give(4,begin(4),"unclear","The line broke"); begin(5); more(7); fresh()
    expect(comes(lambda:word(5),"Asking")=="Asking" and [word(n) for n in (6,7)]==["Waiting"]*2,f"the states of the newest: {page.locator('.asked').inner_text()}")
    expect("Fable question 6" in row(6).inner_text(),"the list does not say what was asked")
    older = page.get_by_role("button",name="Show older questions (1)"); older.wait_for(); older.focus(); page.keyboard.press("Enter"); expect([word(n) for n in (1,2,3,4)]==["Answered","Answered","Failed","Unclear"] and "The model stopped <img" in row(3).inner_text() and "The line broke." in row(4).inner_text() and "Answered by the pretend AI in place of claude-fable-5-1" in row(2).inner_text(),"the older states: "+page.locator(".asked").inner_text())
    press("Read question 6"); row(6).get_by_text("The full text: question").wait_for(); press("Withdraw question 6"); expect(comes(lambda:word(6),"Failed")=="Failed" and "Withdrawn by you." in row(6).inner_text() and "The full text: question" in row(6).inner_text(),"withdrawn: "+row(6).inner_text()); expect(comes(focused,"Hide question 6")=="Hide question 6","withdrawing loses the keyboard: "+focused())
    expect(not page.get_by_role("button",name="Withdraw question 5").count(),"a question that is being asked can be withdrawn")
    press("Read question 2"); row(2).get_by_role("region",name="Advice from the pretend AI in place of claude-fable-5-1. It decides nothing.").wait_for()
    # Looks: with long hostile text open.
    for width,theme in looks(page,(320,390,768,1440)):
        page.wait_for_timeout(60); expect(not sideways(page),f"{width} {theme} scrolls sideways")
        for name in ("Fable","Astra"):
            box = card(name).locator("details")
            if not box.evaluate("n=>n.open"): box.locator("summary").click()
        small = page.evaluate("[...document.querySelectorAll('.advisors button,.advisors summary,.advisors .field,.ask .field,.ask button,.ask summary,.asked button')].filter(n=>n.checkVisibility()&&n.getBoundingClientRect().height<43.5).map(n=>n.textContent||n.ariaLabel)"); expect(not small,f"{width} {theme}: too small {small}")
        out = page.evaluate("[...document.querySelectorAll('.advisors *,.ask *,.asked *')].filter(n=>n.checkVisibility()&&!n.closest('pre,option')&&n.getBoundingClientRect().right>innerWidth+1).map(n=>n.tagName)"); expect(not out,f"{width} {theme}: leaves the screen {out}")
        picture(page,f"advisors-{width}-{theme}")
    # What cannot be read is not shown as current, and what is being typed stays. Then everything returns.
    page.get_by_label("Your question").fill("Half a thought"); page.route("**/v1/advisors**",lambda r:r.abort()); fresh(); page.get_by_text("The advisors are unavailable.",exact=False).wait_for(); expect(not card("Fable").is_visible() and not page.locator(".asked").is_visible(),"old advisors stay"); page.unroute("**/v1/advisors**"); fresh(); card("Fable").wait_for(); expect(page.get_by_label("Your question").input_value()=="Half a thought","typed text is lost")
    section(page,"Status"); section(page,"Agents"); card("Fable").wait_for(); expect(page.get_by_label("Your question").input_value()=="Half a thought","typed text is lost between sections")
    press("Switch off Astra"); expect(comes(lambda:"Astra is switched off." in says("Astra"),True) and "Atlas will ask ChatGPT by itself" in says("Astra"),"switched off: "+says("Astra"))
    # Signing out leaves nothing, and another sign-in asks for nothing and is shown nothing.
    page.click("#disconnect"); expect(page.evaluate("!advisorBox.children.length&&!advisors.data&&!advisors.open.size"),"something stays after signing out")
    guest = call(url,"identities",dict(name="guest",scopes=["read","task"]))["token"]; asked = []; page.on("request",lambda r:asked.append(r.url) if "/v1/advisors" in r.url else None)
    sign_in(page,url,guest,to="Agents"); page.wait_for_timeout(500); expect(not asked and not page.get_by_role("heading",name="Advisors").count() and "Fable" not in page.locator("#ws-content").inner_text(),f"another sign-in: {asked}")
    expect(not errors,f"page errors: {errors}")
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("Advisors: both switches, every state, exactly what was sent, hostile text as text, 4 widths in 2 themes")
