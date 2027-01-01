"""CHAT-8 to CHAT-11 in Chromium, against a pretend OpenAI on loopback: sign in, write, stop, try again, pause and sign out."""
import json, os, socket, subprocess, sys, tempfile, time, urllib.request
from contextlib import contextmanager
from browser_case import TOKEN, browser, caught, comes, looks, picture, server, section, sideways, sign_in, tab
from pretend_openai import OpenAI, said

# The addresses of OpenAI are fixed in the code, so that no setting can send a key elsewhere. Only this test changes them.
START = "import sys,app,storage,chatgpt,uvicorn;chatgpt.AUTH=sys.argv[1];chatgpt.API=sys.argv[1]+'/v1';storage.READ_WAIT=storage.WRITE_WAIT;uvicorn.run(app.app,host='127.0.0.1',port=int(sys.argv[2]),log_level='critical')"
@contextmanager
def atlas(folder,ai):
    with socket.socket() as k: k.bind(("127.0.0.1",0)); port = k.getsockname()[1]
    p = subprocess.Popen([sys.executable,"-c",START,ai.url,str(port)],env={**os.environ,"ATLAS_DB":folder+"/test.db","ATLAS_OWNER_TOKEN":TOKEN,"ATLAS_CHAT":"on"})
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
def names(page): return page.locator("#tabs button").all_inner_texts()

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:      # CHAT-8, switched off
    page = b.new_page(); sign_in(page,url); page.wait_for_timeout(300); expect("Chat" not in names(page) and "Chat is real" not in page.locator("header").inner_text(),"a chat although it is off")

ai = OpenAI()
with tempfile.TemporaryDirectory() as d, atlas(d,ai) as url, browser() as b:
    errors = []; page = b.new_page(viewport=dict(width=1440,height=900)); page.on("pageerror",lambda e:errors.append(str(e)))
    limited = post(url,"identities",name="limited",scopes=["read","task"])["token"]
    other = b.new_page(); sign_in(other,url,limited); other.wait_for_timeout(300); expect("Chat" not in names(other),"a limited sign-in sees the chat"); other.close()
    # CHAT-9: sign in. OpenAI's page is played by following what it would send back.
    sign_in(page,url); section(page,"Chat"); page.get_by_role("heading",name="Sign in with ChatGPT").wait_for(); picture(page,"chat-signed-out")
    expect(page.get_by_role("button",name="Send",exact=True).is_disabled(),"it can send before signing in")
    page.get_by_role("button",name="Continue with ChatGPT").click(); link = page.get_by_role("link",name="Open the sign-in at OpenAI"); link.wait_for(); page.wait_for_timeout(3500); expect(page.evaluate("document.activeElement.className")=="go","the keyboard leaves the sign-in link")
    back = ai.approve(link.get_attribute("href")); answer = b.new_page(); from urllib.parse import urlencode
    answer.goto(url+"/v1/chat/chatgpt/callback?"+urlencode(back)); expect("ChatGPT is connected" in answer.inner_text("body"),"the page after signing in"); answer.close()
    page.get_by_text("You're using your ChatGPT plan").wait_for(timeout=10000); page.get_by_role("button",name="Got it").click()
    expect(page.get_by_label("AI and model").locator("option").all_inner_texts()==["Test model","Small test model","Off. Waits for Anthropic"],"the models")
    expect("What is left is unknown" in page.locator(".plan").inner_text() and "Claude is off" in page.locator("#chat").inner_text() and page.locator(".plan a").get_attribute("href")=="https://chatgpt.com/settings/usage","who pays")
    # An answer grows, with Stop in reach. Enter sends, Shift and Enter does not.
    ai.go.clear(); box = page.get_by_label("Message"); box.fill("My cat"); box.press("Shift+Enter"); box.type("is Tom"); box.press("Enter")
    page.get_by_text("Writing…").wait_for(); expect("Pretend answer" in last(page).inner_text(),"no text while it is written"); expect(box.input_value()=="","the sent text stays"); picture(page,"chat-writing")
    page.get_by_role("button",name="Stop",exact=True).click(); page.get_by_text("Stopped. Stopped by you.").wait_for(); ai.go.set()
    page.get_by_role("button",name="Try again").click(); page.get_by_text("Pretend answer 2").wait_for(); expect(comes(lambda:page.get_by_role("button",name="Send",exact=True).is_enabled(),True),"it cannot go on after an answer")
    expect(ai.asked[-1]["input"]==[dict(role="user",content="My cat\nis Tom")],"what Try again sends: "+str(ai.asked[-1]["input"]))
    # The other model, on the same conversation. The choice is kept.
    page.get_by_label("AI and model").select_option("gpt-small"); write(page,"Correction: Tim"); page.get_by_text("Pretend answer 3").wait_for()
    expect(ai.asked[-1]["model"]=="gpt-small" and len(ai.asked[-1]["input"])==3,"the second model gets the whole conversation"); expect("gpt-small" in last(page).inner_text(),"an answer names its model")
    # CHAT-10: text is text.
    nasty = "<img src=x onerror=\"document.title='bad'\"><b>bold</b> [a](javascript:1)\n```html\n<script>1</script>\n```\nAfter"
    ai.answers.append(said(nasty)); write(page,"<i>mine</i>"); page.get_by_text("After",exact=True).wait_for()
    expect(page.locator(".turns img, .turns b, .turns i, .turns a, .turns script").count()==0 and page.title()!="bad" and "<script>1</script>" in page.locator(".turns pre").inner_text(),"text became part of the page")
    # A failure keeps the text and says why. A half answer is not shown as done.
    ai.answers.append(said("Half an answer")[:1]); write(page,"More"); page.get_by_text("Not finished. The connection ended before the answer was complete.").wait_for(); expect("Half an answer" in last(page).inner_text(),"the half answer is gone"); picture(page,"chat-failed")
    # A second page went on meanwhile. The refusal keeps what was typed, and the page catches up.
    listed = json.load(urllib.request.urlopen(urllib.request.Request(url+"/v1/chat",headers={"Authorization":"Bearer "+TOKEN})))["chats"][0]["id"]
    whole = json.load(urllib.request.urlopen(urllib.request.Request(url+"/v1/chat/"+listed,headers={"Authorization":"Bearer "+TOKEN})))["messages"]
    post(url,"chat/send",chat=listed,text="From the phone",provider="codex",model="gpt-test",last=whole[-1]["seq"]); time.sleep(.6)
    write(page,"From the desktop"); page.get_by_text("went on somewhere else",exact=False).wait_for(); page.get_by_text("From the phone").wait_for(); expect(box.input_value()=="From the desktop","a refusal loses what was typed")
    # CHAT-11: typed text and the keyboard survive a refresh and another section.
    box.focus(); page.evaluate("refresh()"); page.wait_for_timeout(500); expect(box.input_value()=="From the desktop" and page.evaluate("document.activeElement.tagName")=="TEXTAREA","a refresh takes the text or the keyboard")
    section(page,"Usage"); section(page,"Chat"); expect(box.input_value()=="From the desktop","another section loses the text")
    page.get_by_role("button",name="New chat").click(); expect(comes(box.input_value,"")=="","a new chat starts with old text"); page.locator(".names button").nth(1).click(); expect(comes(box.input_value,"From the desktop")=="From the desktop","going back loses the text")
    # After an outage the page does not go on saying that the chat cannot be read.
    page.route("**/v1/chat*",lambda route:route.abort()); section(page,"Usage"); section(page,"Chat"); page.get_by_text("The chat could not be read").wait_for(); page.unroute("**/v1/chat*")
    expect(comes(lambda:page.get_by_text("The chat could not be read").count(),0)==0,"the chat is read again and still called unreadable")
    # A slow send does not pull its writer back, nor put the words for one chat into another.
    held = []; page.route("**/v1/chat/send",lambda route:held.append((route,route.fetch())))
    page.get_by_role("button",name="New chat").click(); write(page,"Slow one"); page.locator(".names button").nth(1).click(); page.get_by_text("From the phone").wait_for(); box.fill("For this chat only")
    caught(page,held,1); route,got = held.pop(); route.fulfill(response=got); comes(lambda:page.locator(".names button").count(),3); page.wait_for_timeout(300)
    expect(page.get_by_text("From the phone").count()==1 and box.input_value()=="For this chat only","a slow send changed the open chat")
    # Looking away and back while it is sent leaves nothing to send twice.
    comes(lambda:page.get_by_role("button",name="Send",exact=True).is_enabled(),True); write(page,"There and back"); page.get_by_role("button",name="New chat").click(); page.locator(".names button",has_text="My cat").click(); page.get_by_text("From the phone").wait_for()
    caught(page,held,1); route,got = held.pop(); route.fulfill(response=got); expect(comes(box.input_value,"")=="","looking away and back keeps the sent text"); page.unroute("**/v1/chat/send")
    page.get_by_role("button",name="New chat").click(); expect(box.input_value()=="","the sent words came back in a new chat"); page.locator(".names button",has_text="My cat").click(); page.get_by_text("From the phone").wait_for()
    # Two new chats, the first still on its way: each keeps its own words.
    comes(lambda:page.get_by_role("button",name="Send",exact=True).is_enabled(),True); page.route("**/v1/chat/send",lambda route:held.append((route,route.fetch())),times=1)
    page.get_by_role("button",name="New chat").click(); write(page,"Topic one"); caught(page,held,1); page.get_by_role("button",name="New chat").click(); box.fill("Topic two"); route,got = held.pop(); route.fulfill(response=got)
    page.locator(".names button",has_text="Topic one").wait_for(); page.wait_for_timeout(300); expect(box.input_value()=="Topic two" and page.locator(".said").count()==0,"a second new chat became the first")
    comes(lambda:page.get_by_role("button",name="Send",exact=True).is_enabled(),True); page.get_by_role("button",name="Send",exact=True).click(); page.locator(".names button",has_text="Topic two").wait_for(); expect(page.locator(".names button",has_text="Topic").count()==2,"the two new chats became one")
    # A new chat whose answer was lost is found again, also with another model picked.
    comes(lambda:page.get_by_role("button",name="Send",exact=True).is_enabled(),True); page.get_by_role("button",name="New chat").click(); page.route("**/v1/chat/send",lambda route:(route.fetch(),route.abort()),times=1); page.get_by_label("AI and model").select_option("gpt-test"); write(page,"Fresh  one"); page.get_by_text("cannot count twice",exact=False).wait_for(); page.locator(".names button",has_text="Fresh one").wait_for()
    comes(lambda:page.get_by_role("button",name="Send",exact=True).is_enabled(),True); page.get_by_label("AI and model").select_option("gpt-small"); page.get_by_role("button",name="Send",exact=True).click(); page.get_by_text("It was not sent again").wait_for(); expect(page.locator(".names button",has_text="Fresh one").count()==1 and page.locator(".said.user",has_text="Fresh").count()==1 and box.input_value()=="","a lost new chat was made twice")
    page.locator(".names button",has_text="My cat").click(); page.get_by_text("From the phone").wait_for()
    # An answer to a send is lost on the way. The same words again count once.
    comes(lambda:page.get_by_role("button",name="Send",exact=True).is_enabled(),True); n = len(ai.asked)
    page.route("**/v1/chat/send",lambda route:(route.fetch(),route.abort()),times=1); write(page,"Only once"); page.get_by_text("cannot count twice",exact=False).wait_for(); page.locator(".said.user",has_text="Only once").wait_for(); expect(box.input_value()=="Only once","a lost send loses the text")
    comes(lambda:page.get_by_role("button",name="Send",exact=True).is_enabled(),True); page.get_by_label("AI and model").select_option("gpt-test"); page.get_by_role("button",name="Send",exact=True).click(); page.get_by_text("It was not sent again").wait_for(); expect(box.input_value()=="" and len(ai.asked)==n+1 and page.locator(".said.user",has_text="Only once").count()==1,"a lost send counted twice")
    page.route("**/v1/chat/send",lambda route:route.abort(),times=1); write(page,"Never arrived"); page.get_by_text("cannot count twice",exact=False).wait_for(); page.get_by_label("AI and model").select_option("gpt-small"); page.get_by_role("button",name="Send",exact=True).click()
    page.locator(".said.user",has_text="Never arrived").wait_for(); expect(comes(lambda:ai.asked[-1]["model"],"gpt-small")=="gpt-small","the model picked after a lost send is ignored")
    # Stop stays one button while the answer grows, and the end is said aloud.
    ai.go.clear(); ai.answers.append(said("One ","two")); write(page,"Grow"); page.get_by_text("Writing…").wait_for(); page.evaluate("window.stopper=[...document.querySelectorAll('.said button')].find(b=>b.textContent==='Stop')"); page.wait_for_timeout(1600)
    expect(page.evaluate("stopper.isConnected"),"Stop is replaced while it is pressed"); ai.go.set(); page.get_by_text("Answer finished.").wait_for()
    # Leaving before a chat has loaded does not move the other section. Failed models offer a way on.
    page.locator(".names button",has_text="My cat").click(); section(page,"Work"); page.wait_for_timeout(500); expect(page.evaluate("scrollY")==0,"the chat scrolled another section"); section(page,"Chat"); page.get_by_text("Only once",exact=True).wait_for()
    # A used-up allowance.
    comes(lambda:page.get_by_role("button",name="Send",exact=True).is_enabled(),True); ai.answers.append((429,{"error":{"code":"subscription_sharing_usage_limit_exceeded"}})); box.fill(""); write(page,"Again"); page.get_by_role("heading",name="ChatGPT is paused").wait_for()
    expect(page.get_by_role("button",name="Send",exact=True).is_disabled() and "Agents on ChatGPT wait too" in page.locator(".notice").inner_text(),"a pause is not explained"); picture(page,"chat-paused")
    for width,theme in looks(page):
        page.wait_for_timeout(60); expect(not sideways(page),f"sideways at {width} {theme}")
        for at in ("document.documentElement.scrollHeight","document.querySelectorAll('.said')[3].offsetTop"):      # at the end and further up
          page.evaluate(f"scrollTo(0,{at})"); place = page.evaluate("(()=>{const w=document.querySelector('.writer').getBoundingClientRect(),t=document.querySelector('#tabs').getBoundingClientRect();return [w.top,w.bottom,innerWidth<700?t.top:innerHeight]})()")
          expect(place[0]>0 and place[1]<=place[2]+1,f"the writer is out of reach at {width} {theme}: {place}")
        if width in (390,1440): picture(page,f"chat-{width}-{theme}")
    page.set_viewport_size(dict(width=390,height=844)); expect([t for t in page.locator("#tabs button:not(.extra)").all_inner_texts()]==["Today","Apps","Development","Agents","More"],"the phone's bar: "+str(page.locator("#tabs button:not(.extra)").all_inner_texts()))
    # The phone: resume, write, and close the page while it is written.
    page.get_by_role("button",name="Resume ChatGPT").click(); page.get_by_role("heading",name="ChatGPT is paused").wait_for(state="detached"); ai.go.clear(); write(page,"Written while away"); page.get_by_text("Writing…").wait_for()
    page.screenshot(path=os.environ["ATLAS_SHOTS"]+"/chat-phone-screen.png") if os.getenv("ATLAS_SHOTS") else None
    page.reload(); ai.go.set(); page.fill("#token",TOKEN); page.click("#connect"); page.get_by_text("Signed in to Atlas").wait_for(); tab(page,"Chat").click(); page.locator(".chats summary").click(); page.locator(".names button").nth(1).click(); page.get_by_text("Written while away").wait_for(); expect(comes(lambda:"Pretend answer" in last(page).inner_text() and "Writing" not in last(page).inner_text(),True),"an answer ended with its page")
    # Delete asks first. Signing out of ChatGPT, then of Atlas, leaves nothing.
    page.get_by_role("button",name="Delete chat").click(); page.get_by_text("Older backups keep it",exact=False).wait_for(); expect(page.evaluate("document.activeElement.textContent")=="Keep it","the keyboard is lost at the question"); page.get_by_role("button",name="Keep it").click(); page.get_by_role("button",name="Delete chat").click(); page.get_by_role("button",name="Delete it").click(); page.get_by_text("A new chat.").wait_for()
    page.get_by_text("ChatGPT account",exact=True).click(); page.get_by_text("someone@example.com",exact=False).wait_for(); page.get_by_role("button",name="Sign out of ChatGPT").click(); page.get_by_text("Signed out of ChatGPT.").wait_for(); page.get_by_role("heading",name="Sign in with ChatGPT").wait_for(); expect(len(ai.revoked)==1,"not ended at OpenAI")
    page.click("#disconnect"); expect(page.locator("#chat").inner_text()=="" ,"signing out leaves the chat on the page")
    expect(not errors,"errors on the page: "+str(errors))
ai.shutdown()
if problems: sys.exit("\n".join(problems))
print("Chat: sign in, write, stop, try again, fail, pause, delete and sign out")
