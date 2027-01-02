"""SERV-5 in Chromium: the Services section on sample data, offline, for a read-only sign-in, and while typing."""
import json, sys, tempfile, urllib.request
from browser_case import TOKEN, browser, looks, picture, section, server, sideways, sign_in

problems = []
def expect(ok,what): problems.append(what) if not ok else None
def text(page): return page.locator("#ws-content").inner_text()
def row(page,name): return page.locator(".service",has=page.get_by_role("heading",name=name))
def open_row(page,name):
    if row(page,name).get_attribute("open") is None: row(page,name).locator("summary").first.click()

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    errors = []; page = b.new_page(); page.on("pageerror",lambda e:errors.append(str(e))); sign_in(page,url)
    section(page,"Status"); page.get_by_text("No service is listed yet.").wait_for()
    page.get_by_text("Add sample services").click(); page.get_by_role("heading",name="Sample GigCheck").wait_for()
    # Closed rows already say what matters, with trouble first in each group.
    names = page.locator(".service h3").all_inner_texts(); expect(names[0].startswith("Sample Finance"),f"a stopped service is not first: {names}")
    expect("1 stopped · 2 unknown · 2 running" in text(page),"the count of states"); expect("stopped" in row(page,"Sample Finance").inner_text(),"a closed row hides its state")
    slots = page.request.get(url+"/v1/services",headers={"Authorization":"Bearer "+TOKEN}).json()["services"]
    for s in slots:
        strip = row(page,s["name"]).locator(".day"); drawn = strip.locator("i").evaluate_all("a=>a.map(n=>n.className)")
        expect(drawn==[x["state"] for x in s["last_day"]] and len(drawn)==48,f"the strip of {s['name']} differs from the record: {drawn}")
    expect("no reading in 48" in row(page,"Sample New Service").locator(".day").get_attribute("aria-label") and "Opens unknown" in row(page,"Sample New Service").locator(".day").get_attribute("aria-label"),"a service never heard from has a strip that claims a reading")
    # A refresh keeps an open row open and the keyboard where it was.
    row(page,"Sample GigCheck").locator("summary").press("Enter"); page.evaluate("loadServices()"); page.wait_for_timeout(400)
    expect(row(page,"Sample GigCheck").get_attribute("open") is not None and page.evaluate("document.activeElement.parentElement.service")=="sample-gigcheck","a refresh closes a row or loses the focus")
    for s in slots: open_row(page,s["name"])
    cards = dict(zip(("finance","gigcheck","job","network","new"),(row(page,"Sample "+n).inner_text() for n in ("Finance","GigCheck","Job Search","Network","New Service"))))
    expect("running" in cards["job"] and "up 100% of checks" in cards["job"],"a service that is fine: "+cards["job"])
    expect("unknown (was running)" in cards["network"],"a silent service reads as current: "+cards["network"])
    expect("not checked" in cards["new"] and "never" in cards["new"] and "0%" not in cards["new"],"a service never heard from: "+cards["new"])
    expect("stopped" in cards["finance"] and "Ran out of memory" in cards["finance"],"a stopped service gives no reason: "+cards["finance"])
    page.get_by_text("History of Sample GigCheck").click(); page.get_by_text("Day by day (UTC)").wait_for(); page.get_by_text("Older days").click()
    expect(page.get_by_role("link",name="Open Sample GigCheck").get_attribute("href")=="https://example.com/sample-gigcheck","the address")
    for width,theme in looks(page):
        expect(not sideways(page),f"{width} {theme} scrolls sideways"); picture(page,f"services-{width}-{theme}")
    # Add one, correct it, retire it and bring it back.
    page.get_by_text("Add or change a service").click(); page.get_by_label("Service name").fill("My web app"); page.get_by_label("Address, starting with http").fill("javascript:alert(1)")
    page.evaluate("checkStatus()"); page.wait_for_timeout(500)
    expect(page.get_by_label("Service name").input_value()=="My web app","a check wipes what is being typed"); expect(page.get_by_text("Day by day (UTC)").is_visible(),"a check closes an open history")
    page.get_by_text("Save service").click(); page.wait_for_timeout(400); expect(page.get_by_role("heading",name="My web app").count()==0,"a script was accepted as an address")
    page.get_by_label("Address, starting with http").fill("http://box:8090/"); page.get_by_text("Save service").click(); page.get_by_role("heading",name="My web app").wait_for()
    page.get_by_text("Add or change a service").click(); page.get_by_label("Which").select_option("My web app (my-web-app)"); expect(page.get_by_label("Address, starting with http").input_value()=="http://box:8090/","choosing a service does not fill the form")
    page.get_by_label("Service name").fill("Site"); page.get_by_text("Save service").click(); open_row(page,"Site"); page.get_by_text("Retire Site").click(); page.get_by_text("Bring back Site").click(); page.get_by_role("link",name="Open Site").wait_for()
    # The list alone fails, then all of Atlas does.
    page.route("**/v1/services",lambda r:r.abort()); page.click("#connect"); page.get_by_text("The list is unavailable.",exact=False).wait_for()
    expect("running" not in text(page),"an old state stays when the list fails"); section(page,"Work"); page.get_by_text("Create sample task").wait_for(); page.unroute("**/v1/services")
    section(page,"Status"); page.get_by_role("heading",name="Site").wait_for()
    page.route("**/v1/**",lambda r:r.abort()); page.evaluate("checkStatus()"); page.get_by_text("Atlas cannot be reached",exact=False).first.wait_for(); expect("running" not in text(page),"an old state stays while offline")
    page.unroute("**/v1/**"); page.evaluate("checkStatus()"); page.get_by_role("heading",name="Site").wait_for()
    page.get_by_text("Remove sample services").click(); page.get_by_text("Add sample services").wait_for(); expect("GigCheck" not in text(page) and "Site" in text(page),"removing the samples")
    # A sign-in that can only read sees the list and no buttons that change it.
    q = urllib.request.Request(url+"/v1/identities",data=json.dumps(dict(request_id="i",name="phone",scopes=["read"])).encode(),headers={"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    phone = b.new_page(); sign_in(phone,url,json.load(urllib.request.urlopen(q))["token"]); section(phone,"Status"); phone.get_by_role("heading",name="Site").wait_for()
    expect(not any(w in text(phone) for w in ("Retire","Add or change","sample services")),"a read-only sign-in is offered owner buttons")
    # Made-up readings for what the samples do not hold: an unhealthy service, unknown opens beside none, and a group from somewhere else.
    week = lambda **k: dict(dict(checks=9,up_pct=100,hours_seen=9,hours_expected=9,opens=0,errors=0,memory_mb=1,storage_mb=1),**k)
    def fake(id,state="running",group="Apps",day=None,**k):
        slots = (day or [("up",0)])*48
        return dict(dict(id=id,revision=1,name=id,group=group,address=None,host=None,simulated=False,state=state,last_state=state,stale=False,heard_at=1767000000,state_since=None,reason=None,
            this_week=week(),last_week=week(opens=77),last_day=[dict(start=i,state=s,opens=o) for i,(s,o) in enumerate(slots[:48])]),**k)
    listed = [fake("aa-fine",address="http://box:8090/",day=[("up",0),("up",None),("up",4),("down",100),("none",200),("up",2)]),fake("mm-poorly","unhealthy"),fake("zz-stopped","stopped"),fake("thin",this_week=week(hours_seen=1,hours_expected=120,opens=None)),
        fake("elsewhere",group="Garage"),fake("gone","unknown",stale=True,last_state="running"),*[fake(f"filler-{i}") for i in range(20)]]
    page.route("**/v1/services",lambda r:r.fulfill(json=dict(services=listed,retired=[]))); page.set_viewport_size(dict(width=768,height=844)); page.evaluate("loadServices()"); row(page,"aa-fine").wait_for()
    order = page.locator(".service h3").all_inner_texts(); expect(order[:3]==["zz-stopped","mm-poorly","gone"],f"trouble is not first: {order[:4]}")
    expect("1 stopped · 1 unhealthy · 1 unknown · 23 running" in text(page),"the count of states"); expect(page.locator("#ws-content h2",has_text="Garage").count()==1 and order[-1]=="elsewhere","a service in another group is left out")
    bars = row(page,"aa-fine").locator(".day i").evaluate_all("a=>a.slice(0,6).map(n=>{const s=getComputedStyle(n),b=n.getBoundingClientRect(),p=n.parentElement.getBoundingClientRect();return [Math.round(b.height),s.backgroundColor,s.borderTopWidth,Math.round(b.top-p.top)]})")
    zero,blind,most,down,none,some = bars; expect(len({str(x[:3]) for x in (zero,blind,most,down,none)})==5,f"two kinds of half hour look the same: {bars}")
    expect(most[0]>some[0]>zero[0]>none[0] and down[3]==0 and zero[3]>0,f"the bars do not show the opens: {bars}")
    expect(most[0]==26 and some[0]==17,"a hidden down/none open count distorted the visible scale")
    marks = {s:page.locator(".service .state."+s).first.evaluate("n=>{const s=getComputedStyle(n,'::before');return [s.backgroundColor,s.borderRadius,s.clipPath,s.borderTopWidth].join()}") for s in ("running","stopped","unhealthy","unknown")}
    expect(len(set(marks.values()))==4,f"two states share a mark: {marks}"); expect(page.locator(".service .state.unhealthy").bounding_box()["height"]<30,"a state word breaks in two")
    expect("1 of 120 hours checked" in row(page,"thin").inner_text() and "opens unknown" in row(page,"thin").inner_text(),"a closed row hides how little was checked"); expect("0 opens" in row(page,"aa-fine").inner_text(),"the week shown is not this week"); expect("(was running)" in row(page,"gone").inner_text(),"a closed row hides that it went silent")
    # The focused Open link survives even a rename, by service ID rather than label.
    open_row(page,"aa-fine"); row(page,"aa-fine").get_by_role("link",name="Open aa-fine").focus()
    listed[0]["name"]="aa-renamed"; page.evaluate("loadServices()")
    row(page,"aa-renamed").get_by_role("link",name="Open aa-renamed").wait_for()
    expect(page.evaluate("document.activeElement.matches(\'a.service-open\') && document.activeElement.closest(\'.service\').service===\'aa-fine\'"),"a refresh loses the focused service link")
    # The check every 30 seconds leaves the page and the keyboard alone.
    open_row(page,"zz-stopped"); page.evaluate("scrollTo(0,600)"); at = page.evaluate("scrollY"); page.evaluate("loadServices()"); page.wait_for_timeout(300); expect(at>0 and page.evaluate("scrollY")==at,"a refresh scrolls the page")
    row(page,"zz-stopped").locator("summary").focus(); page.evaluate("window.wait=loadServices(),document.querySelector('#theme').focus(),window.wait"); expect(page.evaluate("document.activeElement.id")=="theme","a refresh takes the keyboard back")
    page.click("#disconnect"); page.fill("#token",TOKEN); page.click("#connect"); page.get_by_text("Signed in to Atlas").wait_for(); section(page,"Status"); row(page,"zz-stopped").wait_for(); expect(row(page,"zz-stopped").get_attribute("open") is None,"an open row survives signing out")
    page.click("#disconnect"); expect(text(page)=="","something stays after disconnect"); expect(not errors,str(errors))
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("The Services section passed at 4 widths and in every state")
