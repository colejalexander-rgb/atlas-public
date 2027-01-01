"""ALERT-01 in Chromium: the card on Status in each of its states, against a pretend iPhone and a pretend Apple. No real phone was used.
Atlas itself is the real one, in this program, so a message goes the whole way: notice, sender, pretend Apple, and opened again."""
import json, os, socket, tempfile, threading, time
from unittest.mock import patch
import httpx, uvicorn
from browser_case import TOKEN, browser, caught, comes, looks, picture, section, sideways, sign_in
from test_bank import Wire
from test_push import HOST, Phone, b64
import app, core, push

problems = []
def expect(ok,what): problems.append(what) if not ok else None
AGENT = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.6 Mobile/15E148 Safari/604.1"
SMALL = "[...document.querySelectorAll('#push button')].filter(n=>n.offsetParent&&n.getBoundingClientRect().height<44).map(n=>n.textContent)"
NAMELESS = "[...document.querySelectorAll('#push button')].filter(n=>!n.textContent.trim()).length"
# What an iPhone offers a page on its Home Screen. The keys come from the pretend phone in this program.
IPHONE = """([home,able])=>{
 if(home)Object.defineProperty(navigator,'standalone',{value:true})
 window.permission='default';Object.defineProperty(window,'Notification',{value:{get permission(){return window.permission}},configurable:true})
 let sub=null;const manager={getSubscription:async()=>sub,subscribe:async o=>{
  window.pressed=navigator.userActivation.isActive;window.given=[o.userVisibleOnly,[...o.applicationServerKey]]
  if(window.refuse){window.permission='denied';throw new DOMException('no','NotAllowedError')}
  if(sub)throw Error('still subscribed')
  const keys=await window.newKeys();window.permission='granted';sub={endpoint:keys.endpoint,toJSON:()=>({endpoint:keys.endpoint,keys:{p256dh:keys.p256dh,auth:keys.auth}}),unsubscribe:async()=>{sub=null;return true}};return sub}}
 Object.defineProperty(window,'pushManager',{value:able?manager:undefined,configurable:true})}"""

class Apple:
    def __init__(self): self.asked,self.answer = [],201
    def __call__(self,request): self.asked.append(request); return self.answer if isinstance(self.answer,httpx.Response) else httpx.Response(self.answer)
class Serve:
    """The real Atlas on a free port, in a thread."""
    def __enter__(self):
        with socket.socket() as k: k.bind(("127.0.0.1",0)); port = k.getsockname()[1]
        self.server = uvicorn.Server(uvicorn.Config(app.app,host="127.0.0.1",port=port,log_level="error",timeout_graceful_shutdown=1)); self.thread = threading.Thread(target=self.server.run,daemon=True); self.thread.start()
        if not comes(lambda:self.server.started,True): raise RuntimeError("Server did not start")
        return f"http://127.0.0.1:{port}"
    def __exit__(self,*_): self.server.should_exit = True; self.thread.join(10)

apple = Apple()
with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,ATLAS_DB=d+"/test.db",ATLAS_OWNER_TOKEN=TOKEN,ATLAS_TS_HOST=HOST,ATLAS_PRACTICE="off"), \
     patch.object(push,"TRANSPORT",Wire(apple)), patch.object(push,"LOOK",.2), Serve() as url, browser() as b:
    errors,logged = [],[]
    def device(home=True,able=True,agent=AGENT,width=390,clock=False):
        """A page on one device, signed in, on Status. phones is what the pretend iPhone made of itself."""
        context = b.new_context(viewport=dict(width=width,height=844),user_agent=agent,has_touch=agent==AGENT); page = context.new_page(); page.phones = []
        if clock: page.clock.install()
        page.on("pageerror",lambda e:errors.append(str(e))); page.on("console",lambda m:logged.append(m.text))
        def new(): page.phones.append(Phone(f"phone{len(page.phones)}{time.time_ns()}")); return page.phones[-1].keys()
        if agent==AGENT: page.expose_function("newKeys",new); page.add_init_script(f"({IPHONE})({json.dumps([home,able])})")
        sign_in(page,url,to="Settings"); page.card = page.locator("#push"); page.card.locator("h2").wait_for(); return page
    def shows(page,words):
        text = lambda:page.card.inner_text() if page.card.count() else ""
        ok = comes(lambda:words in text(),True); expect(ok,f"not shown: {words!r} in {text()!r}")
    def press(page,name): page.card.get_by_role("button",name=name,exact=True).click()
    def every(page,name):
        for width,theme in looks(page,(320,390,768,1440)):
            expect(not sideways(page),f"{name} {width} {theme} scrolls sideways"); expect(not page.evaluate(SMALL),f"{name} {width}: too small {page.evaluate(SMALL)}")
            if width in (390,1440): page.card.scroll_into_view_if_needed(); picture(page,f"push-{name}-{width}-{theme}")
        expect(not page.evaluate(NAMELESS),f"{name}: a button without a name"); page.set_viewport_size(dict(width=390,height=844))
    def tell(*lines,kind="problem"):
        with core.store() as c: c.execute("INSERT INTO notices(at,kind,lines) VALUES(?,?,?)",(core.now(),kind,json.dumps(lines)))

    # A computer: one line. An iPhone in Safari: how to add it. An old iPhone: update it.
    pc = device(agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64)",width=1440); shows(pc,"Open it there to turn that on. No phone gets alerts yet."); expect(not pc.card.locator("button").count(),"a computer offers a button"); every(pc,"computer")
    tab = device(home=False); shows(tab,"Add to Home Screen"); expect(tab.card.locator("li").count()==3 and not tab.card.locator("button").count(),"the steps"); every(tab,"not-home")
    old = device(able=False); shows(old,"Alerts need iOS 18.4 or later"); every(old,"old")
    expect(tab.evaluate("fetch(document.querySelector('link[rel=manifest]').href).then(r=>r.json()).then(m=>m.display)")=="standalone","the manifest")
    expect(tab.get_by_text("Shown here only. Nothing is sent").count()==1,"the notices say that nothing is sent")

    # Refused at the phone's own question.
    no = device(); shows(no,"Off"); no.evaluate("window.refuse=true"); press(no,"Turn on alerts"); shows(no,"Allow Notifications"); shows(no,"The iPhone did not allow it."); every(no,"refused"); expect(not push.status()["devices"],"a refusal added a device")

    # On, by one press, with nothing sent from before.
    tell("From before is stopped"); page = device(); shows(page,"A lock screen shows the name of what broke"); every(page,"off")
    press(page,"Turn on alerts"); shows(page,"Alerts are on. Send a test alert to see one."); section(page,"Status"); page.get_by_text("Problems ring on your phone").wait_for(); section(page,"Settings"); expect(page.evaluate("window.pressed"),"the phone was not asked straight from the press")
    expect(page.evaluate("window.given")==[True,list(push.unb64(push.public()))],"the key given to the phone"); [made] = push.status()["devices"]; phone = page.phones[-1]
    expect(made["id"]==page.evaluate("async e=>pushId({endpoint:e})",phone.endpoint)==push.name(phone.endpoint),"the phone and Atlas work out another id")
    expect(comes(lambda:page.evaluate("document.activeElement!==document.body"),True),"the keyboard lost its place")
    press(page,"Send a test alert"); shows(page,"It should arrive in a few seconds."); expect(phone.open(apple.asked[-1].content)["notification"]["body"]=="Alerts work on this phone.","the test alert"); shows(page,"last sent"); every(page,"on")

    # A real notice rings by itself, and the page says that it did.
    before = len(apple.asked); tell("Backup is stopped"); expect(comes(lambda:len(apple.asked),before+1)==before+1,"the notice was not sent")
    got = phone.open(apple.asked[-1].content)["notification"]; expect(got==dict(title="Atlas: a problem",body="Backup is stopped",navigate=f"https://{HOST}/",silent=False),f"the message {got}")
    comes(lambda:bool(push.sent()),True); page.click("#connect"); section(page,"Status"); page.get_by_text("Sent to 1 phone").wait_for(); expect(page.get_by_text("Shown here only",exact=True).count()==1,"the older notice was not sent"); section(page,"Settings")
    pc.click("#connect"); shows(pc,"iPhone"); shows(pc,"last sent"); every(pc,"computer-on")

    # Apple refuses: the reason, in words, and it goes on by itself.
    apple.answer = httpx.Response(403,json=dict(reason="BadJwtToken"),headers={"Date":"Mon, 28 Dec 2026 00:00:00 GMT"}); press(page,"Send a test alert"); shows(page,"The test alert was not sent."); shows(page,"clock is wrong by about"); shows(page,"On, but the last alert did not arrive"); shows(page,"Send a test alert to see whether it works again."); expect("tries again" not in page.card.inner_text(),"a test is not tried again"); every(page,"trouble")
    before = len(apple.asked); tell("Bank sync is stopped"); comes(lambda:len(apple.asked)>before,True); page.click("#connect"); shows(page,"Atlas tries again by itself.")
    # Apple no longer knows the phone: what to press, and that it works.
    apple.answer = 410; press(page,"Send a test alert"); shows(page,"Apple no longer knows this phone. Press Turn on again."); every(page,"stopped"); pc.click("#connect"); shows(pc,"A phone was taken off")
    apple.answer = 201; press(page,"Turn on again"); shows(page,"Alerts are on."); expect(len(push.status()["devices"])==1 and page.phones[-1] is not phone,"a new address"); press(page,"Send a test alert"); shows(page,"It should arrive")
    # Off from another device, seen here, and on again.
    pc.click("#connect"); shows(pc,"Turned on"); expect("taken off" not in pc.card.inner_text(),"an old note stays"); press(pc,"Turn off"); shows(pc,"Alerts are off on that phone."); page.click("#connect"); shows(page,"Atlas no longer sends to this phone"); press(page,"Turn on again"); shows(page,"Alerts are on.")
    # The page asks again by itself, and what a press said goes once it is no longer so. Words that still hold stay, and so does the keyboard.
    # While the rest of the page is still being read, the new card is there already. It is drawn once, so a press or the keyboard on it is safe.
    idle = device(clock=True); slow = []; idle.route("**/v1/updates",lambda r:slow.append(r)); idle.evaluate("window.draws=0;new MutationObserver(()=>window.draws++).observe(document.querySelector('#push'),{childList:true})")
    press(idle,"Turn on alerts"); first = idle.card.get_by_role("button",name="Send a test alert",exact=True); first.focus(); shows(idle,"Alerts are on."); idle.evaluate("window.kept=document.activeElement"); caught(idle,slow,1)
    for r in slow: r.continue_()
    idle.locator("#push button:disabled").first.wait_for(state="detached"); idle.unroute("**/v1/updates"); idle.evaluate("showPush()")
    expect(idle.evaluate("window.draws")==1 and idle.evaluate("window.kept===document.activeElement"),f"one press draws the card {idle.evaluate('window.draws')} times, and the keyboard is on {idle.evaluate('document.activeElement.textContent')!r}")
    shows(idle,"Alerts are on."); [mine] = [d["id"] for d in push.status()["devices"] if d["id"]==push.name(idle.phones[-1].endpoint)]
    idle.card.get_by_role("button",name="Send a test alert",exact=True).focus(); idle.evaluate("window.kept=document.activeElement"); idle.evaluate("showPush()"); shows(idle,"Alerts are on."); expect(idle.evaluate("window.kept===document.activeElement"),"the card was drawn again for nothing")
    push.remove(mine); idle.clock.fast_forward(31000); shows(idle,"Atlas no longer sends to this phone"); expect("Alerts are on." not in idle.card.inner_text(),"old words stay")
    idle.route("**/v1/push",lambda r:r.abort()); idle.clock.fast_forward(31000); shows(idle,"Whether alerts are on is unknown."); idle.unroute("**/v1/push"); idle.clock.fast_forward(31000); shows(idle,"Press Turn on again.")
    # An answer that comes late draws nothing over a newer one.
    late = []; idle.route("**/v1/push",lambda r:late.append((r,r.fetch())) if not late else r.continue_()); idle.evaluate("void showPush()"); comes(lambda:idle.evaluate("1") and bool(late),True)
    press(idle,"Turn on again"); shows(idle,"Alerts are on."); late[0][0].fulfill(response=late[0][1]); idle.wait_for_timeout(1000); shows(idle,"Send a test alert"); expect("no longer" not in idle.card.inner_text(),"a late answer was drawn"); idle.unroute("**/v1/push")
    # The session ends while a press waits. After signing in again the card is there.
    held = []; idle.route("**/v1/push/test",held.append); press(idle,"Send a test alert"); comes(lambda:idle.evaluate("1") and bool(held),True); idle.click("#disconnect"); idle.fill("#token",TOKEN); idle.click("#connect"); idle.get_by_text("Signed in to Atlas").wait_for(); section(idle,"Settings")
    held[0].abort(); shows(idle,"Send a test alert"); expect(idle.card.locator("button:disabled").count()==0,"dead buttons"); press(idle,"Turn off"); shows(idle,"Alerts are off on this phone.")
    # Atlas made itself a new key while the card was open: the next press uses the new one.
    kept = push.load(); push.file().unlink(); fresh = push.public(); push.save({**kept,"key":push.load()["key"]}); idle.clock.fast_forward(31000); idle.wait_for_timeout(500); press(idle,"Turn on alerts"); shows(idle,"Alerts are on.")
    expect(idle.evaluate("window.given[1]")==list(push.unb64(fresh)),"an old key was given to the phone"); push.save(kept)
    # Someone else signs in here while the owner's press waits: nothing of the card, and no question that Atlas has to refuse.
    held.clear(); idle.clock.fast_forward(31000); press(idle,"Turn on again"); shows(idle,"Alerts are on."); press(idle,"Send a test alert"); comes(lambda:idle.evaluate("1") and bool(held),True); idle.click("#disconnect")
    other = httpx.post(url+"/v1/identities",headers={"Authorization":"Bearer "+TOKEN},json=dict(name="other",scopes=["read"],request_id="other-sign-in"),trust_env=False).json()["token"]
    idle.fill("#token",other); idle.click("#connect"); idle.get_by_text("Signed in to Atlas").wait_for(); refused = []; idle.on("response",lambda r:refused.append(r.url) if r.status==403 and r.url.endswith("/push") else None)
    held[0].abort(); idle.wait_for_timeout(300); idle.clock.fast_forward(31000); idle.wait_for_timeout(500); expect(not refused and not idle.locator("#push button").count(),f"another sign-in gets the card or asks for it: {refused}"); idle.context.close(); push.remove(push.name(idle.phones[-1].endpoint))
    # Atlas does not answer: said so, nothing guessed, and the buttons work again.
    page.route("**/v1/push/test",lambda r:r.abort()); press(page,"Send a test alert"); shows(page,"Atlas did not answer"); page.unroute("**/v1/push/test"); press(page,"Send a test alert"); shows(page,"It should arrive")
    page.route("**/v1/push",lambda r:r.fulfill(status=503,json=dict(detail="Database busy. Retry shortly."))); page.click("#connect"); shows(page,"Whether alerts are on is unknown. Database busy."); every(page,"unknown"); page.unroute("**/v1/push"); page.click("#connect"); shows(page,"Turned on")
    press(page,"Turn off"); shows(page,"Alerts are off on this phone."); expect(not push.status()["devices"] and page.evaluate("window.pushManager.getSubscription()") is None,"off is not off")
    # Nothing of it stays after signing out, and no secret was ever on the page or in its log.
    press(page,"Turn on alerts"); shows(page,"Alerts are on."); shown = page.content(); page.click("#disconnect"); expect(not page.locator("#push button").count(),"the card stays after signing out")
    for secret in ("SECRET",*(b64(p.auth) for p in page.phones)): expect(secret not in shown+"".join(logged),"a secret on the page")
    expect(not errors,f"page errors {errors}"); expect(not [l for l in logged if "Content Security" in l],f"the page's rules refused something {logged}")
    expect({r.url.host for r in apple.asked}=={"web.push.apple.com"},"another address was asked")
if problems: raise SystemExit("\n".join(problems))
print("Alerts on the phone: every state of the card, on, test, a real notice, trouble, stopped, again and off")
