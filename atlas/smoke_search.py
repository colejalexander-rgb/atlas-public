"""Search and keyboard shortcuts in Chromium: what they find, where they go, and when they must stay out of the way."""
import json, sys, tempfile, urllib.request
from browser_case import TOKEN, browser, looks, picture, section, server, sideways, sign_in

problems = []
def expect(ok,what): problems.append(what) if not ok else None
def post(url,path,**body):
    q = urllib.request.Request(url+"/v1/"+path,data=json.dumps(dict(body,request_id=path.replace("/","-"))).encode(),headers={"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    return json.load(urllib.request.urlopen(q))
def shown(page): return page.locator("#find").is_visible()
def here(page): return page.locator("#tabs [aria-current=true]").text_content()
def focus(page): return page.evaluate("document.activeElement.id||document.activeElement.textContent")
def hits(page): return page.locator(".hit span").all_inner_texts()
def find(page,words,wait="Sample GigCheck"):
    page.keyboard.press("Control+k")
    if wait: page.locator(".hit",has_text=wait).wait_for()
    page.keyboard.type(words)

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    errors = []; page = b.new_page(viewport=dict(width=1440,height=900)); page.on("pageerror",lambda e:errors.append(str(e)))
    page.goto(url); page.keyboard.press("Control+k"); page.keyboard.press("2"); expect(not shown(page) and not page.locator("#search").is_visible(),"search is offered before signing in")
    post(url,"services/sample"); post(url,"features/sample"); post(url,"crew",id="builder",name="Builder",duty="Writes the change",part="staff",provider="claude"); sign_in(page,url)
    # Everything it can go to, with trouble first and its state said in words.
    find(page,""); page.locator(".hit",has_text="JOB-02").wait_for(); listed = hits(page)
    expect(listed[0]=="Today" and {"Usage","Go to Stop all work"}<=set(listed) and listed.index("Sample Finance")<listed.index("Sample GigCheck"),f"the list: {listed}")
    expect("service · stopped · sample data" in page.locator(".hit",has_text="Sample Finance").inner_text(),"a service does not say it is stopped, or that it is a sample")
    expect(page.locator(".hit[aria-selected=true]").count()==1 and page.get_attribute("#find-text","aria-activedescendant")=="hit-0","a screen reader is not told which one is chosen")
    # Going to a service opens its row and puts the keyboard on it.
    page.keyboard.type("gigcheck"); expect(hits(page)[0]=="GigCheck","a name that starts with the words is not first"); page.keyboard.press("ArrowDown"); page.keyboard.press("Enter")
    row = page.locator(".service[open]"); row.wait_for(); page.wait_for_function("()=>document.activeElement.tagName==='SUMMARY'")
    expect(here(page)=="Status" and focus(page).startswith("Sample GigCheck") and not shown(page),f"search did not go to the service: {here(page)} {focus(page)}")
    find(page,"overdue job"); page.keyboard.press("Enter"); page.get_by_text("What blocks completion").wait_for(); expect(here(page)=="Development","search did not open the feature")
    find(page,"finance app"); page.keyboard.press("Enter"); page.get_by_text("No finance records are in Atlas yet.",exact=False).wait_for(); expect(here(page)=="Apps","search did not open the app")
    find(page,"pi-hole"); expect(hits(page)==["Network"],f"a word about a section does not find it: {hits(page)}")
    page.keyboard.press("Control+a"); page.keyboard.type("<img src=x>"); expect(hits(page)==[] and "Nothing matches." in page.locator("#find-note").inner_text(),"no answer when nothing matches"); page.keyboard.press("Enter"); expect(shown(page),"Enter on nothing closes the search")
    page.keyboard.press("Escape"); expect(not shown(page) and here(page)=="Apps","Escape")
    # An agent is found by what it does, says its state, and opens with its name under the keyboard.
    find(page,"writes the change",wait=None); row = page.locator(".hit",has_text="Builder"); row.wait_for(); expect("agent · off" in row.inner_text(),f"an agent does not say its state: {row.inner_text()}"); page.keyboard.press("Enter")
    page.locator(".talk h3",has_text="Builder").wait_for(); page.wait_for_function("()=>document.activeElement.textContent==='Builder'"); expect(here(page)=="Agents" and not shown(page),f"search did not go to the agent: {here(page)}")
    page.route("**/v1/crew/map*",lambda r:r.abort()); find(page,"",wait=None); page.get_by_text("The agents could not be loaded",exact=False).wait_for(); expect("Status" in hits(page) and "Builder" not in hits(page),"what is left when the agents fail"); page.unroute("**/v1/crew/map*"); page.keyboard.press("Escape")
    # It only ever goes to the stop switch. Pressing it stays a separate step.
    find(page,"stop all"); page.keyboard.press("Enter"); expect(focus(page)=="Stop all work","search does not reach the stop switch"); page.wait_for_timeout(300); expect(page.get_by_text("Resume work").count()==0,"search stopped all work")
    # Neither a held Enter, a second one, nor a double click may reach what was under the search.
    stops = []; page.on("request",lambda r:stops.append(r.url) if r.method=="POST" else None)
    find(page,"stop all"); [page.keyboard.down("Enter") for _ in range(6)]; page.wait_for_timeout(700); [page.keyboard.down("Enter") for _ in range(3)]; page.keyboard.up("Enter")
    find(page,"stop all"); page.keyboard.press("Enter"); page.keyboard.press("Enter")
    page.set_viewport_size(dict(width=390,height=844)); page.evaluate("showTab('Status'),scrollTo(0,0)"); under = page.locator("#controls").get_by_text("Stop all work").bounding_box(); page.wait_for_timeout(600)
    page.click("#search"); page.locator(".hit").first.wait_for(); page.mouse.dblclick(under["x"]+30,under["y"]+20); page.wait_for_timeout(700)
    expect(not shown(page) and not stops,f"a double press while choosing reached a button: {stops}"); page.set_viewport_size(dict(width=1440,height=900))
    # Single keys: sections in order, and never while typing or with another key held.
    for n,name in enumerate(("Today","Apps","Development","Agents","Status","Work","Usage","Home","Network"),1):
        page.keyboard.press(str(n%10)); expect(here(page)==name,f"{n} opened {here(page)}, not {name}")
    page.keyboard.press("Alt+1"); expect(here(page)=="Network","a browser shortcut also changed the section")
    page.keyboard.press("5"); page.get_by_text("Add or change a service").click(); page.get_by_label("Service name").fill(""); page.get_by_label("Service name").press_sequentially("Plan 9/?"); expect(page.get_by_label("Service name").input_value()=="Plan 9/?" and here(page)=="Status" and not shown(page),"a shortcut took a key that was being typed")
    page.locator("#search").focus(); page.keyboard.press("?"); expect(page.locator("#keys").get_attribute("open") is not None,"? does not show the shortcuts")
    page.locator("#single").uncheck(); page.keyboard.press("Escape"); page.keyboard.press("1"); page.keyboard.press("/"); expect(here(page)=="Status" and not shown(page),"single keys still work when switched off")
    sign_in(page,url); page.locator("#search").focus(); page.keyboard.press("3"); expect(here(page)=="Status","the choice is forgotten after a reload")
    page.keyboard.press("Control+k"); page.locator("#keys summary").click(); page.locator("#single").check(); page.click("#find-close"); expect(not shown(page),"Close"); page.wait_for_timeout(600)
    # A list that cannot be loaded is said to be missing. The rest still works.
    page.route("**/v1/services",lambda r:r.abort()); find(page,"",wait=None); page.get_by_text("The services could not be loaded",exact=False).wait_for(); expect("Status" in hits(page) and not any("Finance"==h[7:] for h in hits(page)),"what is left when services fail"); page.unroute("**/v1/services"); page.keyboard.press("Escape")
    # A late answer keeps the place of someone already moving through the list.
    held = []; page.route("**/v1/services",lambda r:held.append(r)); page.keyboard.press("Control+k"); page.wait_for_timeout(300); page.keyboard.press("ArrowDown"); page.keyboard.press("ArrowDown"); chosen = page.locator(".hit[aria-selected=true]").inner_text(); held[0].continue_(); expect("Loading" in page.locator("#find-note").inner_text(),"nothing says the lists are still loading"); page.locator(".hit",has_text="Sample GigCheck").wait_for(); expect(page.locator(".hit[aria-selected=true]").inner_text()==chosen,"a late answer moves the choice"); page.keyboard.press("Escape")
    held.clear(); page.keyboard.press("Control+k"); page.wait_for_timeout(200); page.keyboard.type("sample network"); note = page.locator("#find-note").inner_text(); expect("Nothing matches" not in note and "Loading" in note,f"a list still loading reads as nothing found: {note}"); held[0].continue_(); page.locator(".hit",has_text="Sample Network").wait_for()
    # Someone who has moved on to type is not pulled back when the section arrives.
    held.clear(); page.keyboard.press("Enter"); page.wait_for_timeout(100); page.locator("#search").focus(); [r.continue_() for r in held]; page.wait_for_timeout(700); expect(focus(page).strip()=="Search Ctrl K" or focus(page)=="search",f"a late section takes the keyboard: {focus(page)}")
    page.unroute("**/v1/services")
    # An open search drops old states with the rest of the page, and signing out empties it.
    page.keyboard.press("Control+k"); page.locator(".hit",has_text="Sample GigCheck").wait_for(); page.route("**/v1/overview",lambda r:r.abort()); page.evaluate("checkStatus()"); page.get_by_text("services, changes, features and agents are not listed",exact=False).wait_for(); expect("Sample GigCheck" not in hits(page) and "Builder" not in hits(page),"an old state stays in an open search"); page.unroute("**/v1/overview"); page.keyboard.press("Escape"); page.evaluate("checkStatus()")
    # A hostile name is only ever text. A select keeps its keys, and a held Ctrl K does not flicker.
    post(url,"services",id="odd",name="<img src=x onerror=window.bad=1>",group="Apps"); find(page,"onerror",wait="onerror"); expect(page.locator("#find img").count()==0 and page.evaluate("window.bad")is None,"a name is drawn as code"); page.keyboard.press("Escape")
    page.keyboard.press("5"); page.wait_for_timeout(800); form = page.get_by_label("Which"); form.is_visible() or page.get_by_text("Add or change a service").click(); form.focus(); page.keyboard.press("4"); expect(here(page)=="Status","a select loses its keys")
    [page.keyboard.down("k") for _ in [page.keyboard.down("Control")] for _ in range(4)]; page.keyboard.up("k"); page.keyboard.up("Control"); expect(shown(page),"a held Ctrl K opens and closes the search"); page.keyboard.press("Escape")
    page.set_viewport_size(dict(width=1366,height=625)); page.locator("#search").focus(); page.keyboard.press("?"); page.wait_for_timeout(300); expect(page.evaluate("document.querySelector('#single').getBoundingClientRect().bottom<=innerHeight"),"the shortcuts run off a small computer screen"); page.keyboard.press("Escape")
    for width,theme in looks(page):
        page.click("#search"); page.locator(".hit",has_text="Sample GigCheck").wait_for(); box = page.locator("#find").bounding_box()
        expect(not sideways(page) and box["x"]>=0 and box["x"]+box["width"]<=width and box["y"]+box["height"]<=844,f"{width} {theme} search leaves the screen"); expect(page.locator(".hit").evaluate_all("a=>a.every(n=>n.getBoundingClientRect().height>=44)"),f"{width} a result is too small to tap")
        picture(page,f"search-{width}-{theme}"); page.keyboard.press("Escape")
    # REAL-12. What the Records page held is found where it went.
    for word,section_ in (("memory","Development"),("projects","Development"),("activity","Settings"),("events","Settings"),("denied","Settings")):
        find(page,word); expect(section_ in hits(page),f"search for {word}: {hits(page)}"); page.keyboard.press("Escape")
    page.set_viewport_size(dict(width=390,height=844)); page.click("#search"); page.locator(".hit",has_text="Usage").click(); expect(here(page)=="Usage" and page.evaluate("scrollY")==0,"a tap on a result")
    # Losing access while it is open leaves nothing behind.
    token = post(url,"identities",name="phone",scopes=["read"])["token"]; phone = b.new_page(); sign_in(phone,url,token); phone.keyboard.press("Control+k"); phone.locator(".hit",has_text="Sample GigCheck").wait_for(); expect("Go to Stop all work" not in hits(phone),"a read-only sign-in is offered the stop switch")
    post(url,"identities/phone/revoke"); phone.evaluate("checkStatus()"); phone.get_by_text("no longer accepted",exact=False).wait_for(); expect(not shown(phone) and phone.locator("#found").inner_text()=="" and phone.evaluate("things.length+hits.length")==0,"search keeps a list after access is withdrawn")
    expect(not errors,str(errors))
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("Search and shortcuts passed at 4 widths, 2 themes and with the lists missing")
