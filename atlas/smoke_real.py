"""An installed Atlas, with the practice parts left out: only real things, and Apps one tap away on a phone. PAGE-01."""
import json, sys, tempfile, urllib.error, urllib.request
from datetime import datetime, timezone
from browser_case import PATIENCE, TOKEN, browser, comes, looks, picture, server, sideways, sign_in, tab, open_app

problems = []
def expect(ok,what): problems.append(what) if not ok else None
sent = 0
def call(url,path,**body):
    global sent; sent += 1
    r = urllib.request.Request(url+"/v1/"+path,json.dumps(dict(body,request_id=f"real-{sent}")).encode(),{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(r,timeout=10) as a: return json.load(a)
    except urllib.error.HTTPError as e: raise RuntimeError(f"{path}: {e.code} {e.read()[:300]}")
def code(url,path,body=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(url+path,body,{"Content-Type":"application/json"}),timeout=10) as a: return a.status
    except urllib.error.HTTPError as e: return e.code
def host(url,name,simulated,**payload):
    at = datetime.now(timezone.utc).isoformat()
    call(url,"status/report",reading=dict(id=name,kind="host",simulated=simulated,mode="active",last_attempt="success",last_attempt_at=at,last_success_at=at,max_age_minutes=30,payload=payload))

# What only the practice parts draw.
MADE_UP = ("Send sample readings","Create sample task","Record sample failure","Record sample pass","Check sample workflows","Simulated AI usage","Providers · simulated","Scripted worker",
    "Simulated home","Desktop power","Desktop · sample data","Practice: pretend to be the sensors","Emergency: frozen desktop","Turn the light on","Changes, simulated","Add sample services","Add sample changes","Add a made-up feature to follow","Add the JOB-02 sample")
# Every button, box, fold and link on its own that can be seen and is under 44 pixels high. A link inside a sentence is not a button.
SMALL = """()=>[...document.querySelectorAll('header button,#workspace button,#workspace input:not([type=checkbox]),#workspace select,#workspace summary,#workspace a,dialog[open] button,dialog[open] input:not([type=checkbox]),dialog[open] summary')]
 .filter(n=>(n.tagName!=='A'||n.parentElement.textContent.trim()===n.textContent.trim())&&n.checkVisibility()&&n.getBoundingClientRect().height<43.5)
 .map(n=>n.tagName+' '+(n.textContent||n.id||n.labels?.[0]?.textContent||'').trim().slice(0,40)+' '+n.getBoundingClientRect().height)"""
# Text that runs out of its button.
CUT = "()=>[...document.querySelectorAll('#tabs button')].filter(n=>n.offsetParent&&n.scrollWidth>n.clientWidth+1).map(n=>n.textContent)"

with tempfile.TemporaryDirectory() as d, server(d,settings={"ATLAS_PRACTICE":"off","ATLAS_LIVE_STATUS":"on"}) as url, browser() as b:
    phone = call(url,"identities",name="phone",scopes=["read","task","home","worker"])["token"]
    # A request to restart the pretend desktop, made before there was anything to hide it from.
    def as_phone(path,**body):
        r = urllib.request.Request(url+"/v1/"+path,json.dumps(dict(body,request_id="ask-1")).encode() if body else None,{"Authorization":"Bearer "+phone,"Content-Type":"application/json"})
        with urllib.request.urlopen(r,timeout=10) as a: return json.load(a)
    as_phone("approvals",action="restart",revision=as_phone("overview")["device"]["revision"])
    page = b.new_page(viewport=dict(width=390,height=844)); errors = []; page.on("pageerror",lambda e:errors.append(str(e)))
    header = page.locator("header .tag"); body = lambda:page.locator("body").inner_text(); status = lambda:page.locator("#status").inner_text()
    def bar(): return page.evaluate("[...document.querySelectorAll('#tabs button')].filter(n=>n.offsetParent).map(n=>n.textContent)")
    def offered(): return page.evaluate("[...document.querySelectorAll('#tabs button')].map(n=>n.textContent).filter(t=>t!=='More')")
    def apps(): return page.evaluate("[...document.querySelectorAll('#apps button')].map(n=>n.textContent)")
    def found(text):
        page.click("#search"); page.fill("#find-text",text); names = page.locator("#found .hit span").all_inner_texts(); page.click("#find-close"); page.wait_for_timeout(600); return names
    def reread(): page.evaluate("wm.textContent=''"); page.click("#connect"); page.get_by_text("Updated",exact=True).wait_for()
    def go(name): tab(page,name).click()
    # REAL-3 and REAL-5: before the sign-in there is no demo, and nothing calls this sample data.
    # Before the page's script has run, or if it never does, the words on screen are already the right ones.
    still = b.new_page(java_script_enabled=False); still.goto(url); words = still.locator("body").inner_text(); still.close()
    expect("Live data" in words and not any(w in words for w in ("Reset demo","Sandbox","pretend","Sample data")),"made-up words while loading: "+words[:300])
    asked = []; page.on("request",lambda r:asked.append(r.url))
    # Also with no answer from the demo address, the page holds nothing made up.
    page.route("**/state",lambda route:route.abort())
    page.set_default_timeout(PATIENCE*1000); page.goto(url); page.locator("#signin").wait_for()
    expect(comes(header.inner_text,"Live data")=="Live data","the header before the sign-in: "+header.inner_text())
    expect(not any(page.locator(s).is_visible() for s in ("nav","#view","#demo-row")),"the old demo is shown")
    expect(not any(w in body() for w in ("Reset demo","Sandbox","pretend","Sample data")),"made-up words before the sign-in: "+body()[:300])
    expect(not any("/state" in u for u in asked),"the page asks for the demo")
    expect((code(url,"/state"),code(url,"/event",b'{"key":"a","revision":1,"action":"advance"}'))==(404,404),"the demo addresses answer")
    sign_in(page,url)
    expect("Restart" not in body() and "Approve for 10 minutes" not in body(),"a pretend restart waits for approval: "+page.locator("#workspace").inner_text()[:300])
    # REAL-2: the sections, the search and the number keys agree.
    want = ["Today","Apps","Development","Agents","Status","Records","Settings"]
    expect(offered()==want,f"the owner's sections: {offered()}")
    for gone in ("Work","Usage","Services","Home","Network","GigCheck"):
        expect(not any(n==gone for n in found(gone)),f"search offers {gone}")
    for number,name in enumerate(want,1):
        page.locator("body").press(str(number)); expect(comes(lambda:page.evaluate("tab"),name)==name,f"key {number} opens {page.evaluate('tab')}, not {name}")
    # REAL-4: no host has reported, and no pretend desktop is mentioned.
    go("Status"); expect("Status unknown" in status() and "No host has reported yet." in status() and "desktop" not in status().lower(),"the empty status: "+status())
    # REAL-3 in every section.
    for name in want:
        go(name)
        if name=="Apps":
            expect(apps()==["Job Search","Finance","Burble","Food","Income experiments"],f"the apps: {apps()}")
            for app in apps():
                open_app(page,app); page.wait_for_timeout(200)
                expect(not [w for w in MADE_UP if w in body()],f"{app}: {[w for w in MADE_UP if w in body()]}"); expect(header.inner_text()=="Live data",f"{app}: {header.inner_text()}")
        if name=="Development": page.get_by_text("No feature is recorded yet.").wait_for(); page.get_by_text("Choose the projects").click()
        page.wait_for_timeout(200)
        expect(not [w for w in MADE_UP if w in body()],f"{name}: {[w for w in MADE_UP if w in body()]}")
        expect(comes(header.inner_text,"Live data")=="Live data",f"{name}: the header reads {header.inner_text()}")
    # A page that was drawn with the practice parts loses them at the next check.
    def practising(route):
        answer = route.fetch(); data = answer.json()
        route.fulfill(response=answer,json=dict(data,practice=True,sections=data["sections"]))
    page.route("**/v1/overview",practising); go("Status"); reread(); page.get_by_text("Send sample readings").wait_for()
    page.unroute("**/v1/overview"); page.evaluate("checkStatus()")
    expect(comes(lambda:"Send sample readings" in body(),False) is False,"practice buttons stay after practice is off")
    # REAL-7: GigCheck comes back with its first shift, and the app that was open stays open.
    go("Apps"); open_app(page,"Finance")
    call(url,"gig/shifts",id="made-up",day="2026-12-20",platform="Spark",gross_cents=10000,miles100=6000,minutes=240); reread()
    expect(apps()==["Job Search","GigCheck","Finance","Burble","Food","Income experiments"],f"after a shift: {apps()}")
    expect(page.locator("#apps [aria-current=true]").text_content()=="Finance","the open app moved")
    expect("GigCheck" in found("GigCheck"),"search does not offer GigCheck again")
    # REAL-2, REAL-4 and REAL-5: each section joins once there is something for it, and samples are named.
    host(url,"box",False,condition="up",backup_off=True)
    host(url,"sample-computer",True,condition="down")
    reread(); go("Status")
    expect("All reporting and healthy" in status(),"a sample host changes the headline: "+status())
    expect("sample" not in page.locator("#hosts").inner_text() and "box" in page.locator("#hosts").inner_text(),"the hosts: "+page.locator("#hosts").inner_text()[:200])
    expect("sample-computer" not in body(),"something still names the sample host")
    expect(comes(header.inner_text,"Live data")=="Live data","a hidden sample is called out: "+header.inner_text())
    # A wide screen shows every section, and Records moves along the row when Services joins before it.
    page.set_viewport_size(dict(width=1440,height=900)); go("Records"); page.locator("#tabs button",has_text="Records").focus()
    call(url,"services",id="web",name="Web app"); page.evaluate("checkStatus()")
    expect(comes(offered,["Today","Apps","Development","Agents","Status","Services","Records","Settings"])==["Today","Apps","Development","Agents","Status","Services","Records","Settings"],f"the check does not add Services: {offered()}")
    expect(page.evaluate("document.activeElement.textContent")=="Records","the focus moved to "+page.evaluate("document.activeElement.textContent")[:40])
    page.set_viewport_size(dict(width=390,height=844)); reread()
    expect(offered()==["Today","Apps","Development","Agents","Status","Services","Records","Settings"],f"with a service: {offered()}")
    expect(bar()==["Today","Apps","Development","Agents","More"],f"the phone's bar with a service: {bar()}")
    call(url,"dns/report",resolver="pihole",simulated=False,answering=True,api_ok=True,blocking="enabled"); call(url,"radio/report",receiver="attic",simulated=False,decoder="ok",headers=[])
    reread()
    expect(offered()==["Today","Apps","Development","Agents","Status","Services","Home","Network","Records","Settings"],f"with a resolver and a receiver: {offered()}")
    for name,real in (("Home","Open Chrome Remote Desktop"),("Network","pihole")):
        go(name); page.get_by_text(real,exact=False).first.wait_for()
        expect(not [w for w in MADE_UP if w in body()] and "simulated" not in page.locator("#ws-content").inner_text(),f"{name}: made-up parts")
        expect(comes(header.inner_text,"Live data")=="Live data",f"{name}: the header reads {header.inner_text()}")
    go("Network"); call(url,"dns/forget",resolver="pihole"); page.evaluate("checkStatus()")
    expect(comes(lambda:page.evaluate("tab"),"Today")=="Today" and "Network" not in offered(),f"after the resolver is forgotten: {page.evaluate('tab')} {offered()}")
    call(url,"dns/report",resolver="pihole",simulated=False,answering=True,api_ok=True,blocking="enabled"); reread()
    call(url,"services/sample"); reread(); go("Services"); page.get_by_text("Remove sample services").wait_for()
    expect(comes(header.inner_text,"Live data · some samples")=="Live data · some samples","samples on the page: "+header.inner_text())
    page.get_by_text("Remove sample services").click()
    expect(comes(header.inner_text,"Live data")=="Live data","after the samples are gone: "+header.inner_text())
    page.click("#search"); page.locator("#keys summary").wait_for()
    expect(not page.evaluate(SMALL),f"the search: under 44 pixels {page.evaluate(SMALL)}"); page.click("#find-close"); page.wait_for_timeout(600)
    # REAL-6: the bar and the sizes, in both themes. REAL-8: the controls stay in reach.
    for name in ("Today","Agents","Status","Job Search","GigCheck","Finance","Burble","Food","Income experiments","More","Services","Development","Home","Network","Records","Settings"):
        for width,theme in looks(page,(320,390,768,1440)):
            if name=="More":
                go("Status")
                if width<700: page.locator("#tabs .more").click()
            elif name in ("Job Search","GigCheck","Finance","Burble","Food","Income experiments"): go("Apps"); open_app(page,name)
            else: go(name)
            page.wait_for_timeout(150); where = f"{name} {width} {theme}"
            expect(not sideways(page),where+" scrolls sideways")
            expect(not page.evaluate(SMALL),f"{where}: under 44 pixels {page.evaluate(SMALL)}")
            expect(not page.evaluate(CUT),f"{where}: words cut off {page.evaluate(CUT)}")
            if width<700 and name!="More": expect(bar()==["Today","Apps","Development","Agents","More"],f"{where}: the bar {bar()}")
            expect(page.get_by_text("Stop all work").is_visible(),where+": no Stop all work")
            picture(page,f"real-{name.lower()}-{width}-{theme}")
            if name=="More": page.keyboard.press("Escape")
    page.set_viewport_size(dict(width=390,height=844)); go("Records"); expect(page.get_by_text("View recent events (owner)",exact=True).is_visible(),"Records lacks its events"); go("Settings")
    for control in ("List identities","Add a limited sign-in"): expect(page.get_by_text(control,exact=True).is_visible(),"Settings lacks "+control)
    page.get_by_text("Stop all work").press("Enter"); page.get_by_text("Resume work").press("Enter"); page.get_by_text("Stop all work").wait_for()
    # REAL-8: signing out by keyboard leaves nothing of the owner's.
    go("Apps"); open_app(page,"GigCheck"); page.get_by_text("Your own records").wait_for()
    page.locator("#disconnect").press("Enter"); left = page.evaluate("document.querySelector('main').textContent")
    expect(not any(w in left for w in ("Web app","pihole","attic","to go this week","GigCheck records")) and page.locator("#tabs button").count()==0 and header.inner_text()=="Live data",f"after signing out: {header.inner_text()} {left[:300]}")
    # Another sign-in: no Apps, because it would see samples only, and still nothing made up.
    asked.clear(); sign_in(page,url,phone)
    expect(offered()==["Today","Development","Status","Services","Home","Network","Records"],f"another sign-in: {offered()}")
    expect(bar()==["Today","Development","Status","Services","More"],f"its bar: {bar()}")
    for name in offered():
        go(name); page.wait_for_timeout(250); expect(not [w for w in MADE_UP if w in body()],f"another sign-in, {name}: {[w for w in MADE_UP if w in body()]}")
        expect(not sideways(page) and not page.evaluate(CUT),f"another sign-in, {name} does not fit")
    expect(not any(n in ("Apps","Job Search","Finance") for n in found("")),"search offers it an app")
    expect(not any(w in u for u in asked for w in ("/v1/apps","ledger","job-search","/gig")),f"another sign-in asks for apps: {asked}")
    expect(not errors,str(errors))
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("Without the practice parts the page shows only real things, and Apps is on the phone's bar")
