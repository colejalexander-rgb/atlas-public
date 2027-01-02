"""An open app has the window: one bar, what is one press behind it, and the settings of Atlas and of each app. FRAME-01. Everything here is made up."""
import json, sys, tempfile, urllib.request
from browser_case import TOKEN, browser, comes, looks, open_app, picture, section, server, sideways, sign_in, sign_out

problems = []
def expect(ok,what): problems.append(what) if not ok else None
def call(url,path,**body):
    r = urllib.request.Request(url+"/v1/"+path,json.dumps(dict(request_id=path.replace("/","-"))|body).encode(),{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    with urllib.request.urlopen(r,timeout=10) as a: return json.load(a)
APPS = {"Job Search":"#jobday,#ws-content","Finance":"#fin","GigCheck":"#gig","Burble":"#bur","Food":"#food","Shopping":"#shopping","Income experiments":"#income"}
SMALL = "[...document.querySelectorAll('header button,.apptabs button,#apps button,#controls button,#settings button,.set-link button')].filter(n=>n.checkVisibility()).filter(n=>{const b=n.getBoundingClientRect();return b.height<44||b.width<44}).map(n=>n.textContent||n.id)"
NAMELESS = "[...document.querySelectorAll('header button,#controls button')].filter(n=>n.checkVisibility()&&!(n.textContent.trim()||n.ariaLabel)).map(n=>n.id)"
# Whether two things to press in the bar stand on one another.
CROWDED = "(()=>{const n=[...document.querySelectorAll('header button,#controls button,.apptabs')].filter(n=>n.checkVisibility()).map(n=>[n.id||n.textContent||n.className,n.getBoundingClientRect()]).filter(([,b])=>b.top<60&&b.width);return n.flatMap(([a,p],i)=>n.slice(i+1).filter(([,q])=>Math.min(p.right,q.right)-Math.max(p.left,q.left)>1&&Math.min(p.bottom,q.bottom)-Math.max(p.top,q.top)>1).map(([b])=>a+' on '+b))})()"

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    page = b.new_page(viewport=dict(width=1440,height=900),reduced_motion="reduce"); errors = []; page.on("pageerror",lambda e:errors.append(str(e)))
    call(url,"gig/shifts",id="made-up",day="2026-12-20",platform="Spark",gross_cents=10000,miles100=6000,minutes=240)
    sign_in(page,url); held = lambda:page.evaluate("flap"); at = lambda:page.evaluate("[tab,tab==='Apps'?appOpen:'']"); current = lambda:page.evaluate("[...document.querySelectorAll('.apptabs [aria-current=true]')].filter(n=>n.checkVisibility()).map(n=>n.textContent).join()")

    # FRAME-1. The app starts right below the bar, and has the width.
    for name in APPS:
        section(page,"Apps",name); expect(comes(lambda:page.locator("#app-now").text_content(),name)==name,f"FRAME-1 the bar does not name {name}")
        for width,theme in looks(page,(320,390,700,844,1100,1440,1920)):
            box = page.locator("#ws-content").bounding_box(); most = min(1880,width-48) if width>=700 else width-40
            expect(box["y"]<=72 and box["width"]>=most-1,f"FRAME-1 {name} {width}: the app starts at {box['y']:.0f} and is {box['width']:.0f} wide"); expect(not sideways(page),f"FRAME-1 {name} {width} {theme} scrolls sideways")
            for what,why in ((SMALL,"too small"),(NAMELESS,"without a name"),(CROWDED,"on one another")): got = comes(lambda:page.evaluate(what),[],2); expect(not got,f"FRAME-7 {name} {width}: {why}: {got}")
            if width in (390,1440): picture(page,f"frame-{name.split()[0]}-{width}-{theme}")
    page.set_viewport_size(dict(width=1440,height=900)); section(page,"Apps","Finance")

    # The letters of another computer can be wider.
    wide = page.add_style_tag(content="header *,#controls *{letter-spacing:.08em!important}")
    for width,theme in looks(page,(320,700,1440)): got = comes(lambda:page.evaluate(CROWDED),[],2); expect(not got and not sideways(page),f"FRAME-7 {width}, wider letters: {got}")
    wide.evaluate("n=>n.remove()"); page.set_viewport_size(dict(width=1440,height=900))

    # FRAME-2 and FRAME-3. Each part of Atlas is one press away over the app, one at a time, and four things put it away.
    for button,part,what in (("#menu","#tabs","side"),("#apps-open","#apps","apps"),("#state-open","#status","state")):
        for close in (lambda:page.click(button),lambda:page.keyboard.press("Escape"),lambda:page.go_back(),lambda:page.mouse.click(1000,700)):
            page.locator(button).focus(); page.keyboard.press("Enter"); expect(comes(held,what)==what and page.locator(part).bounding_box()["width"]>100 and page.get_attribute(button,"aria-expanded")=="true",f"FRAME-2 {button} opens nothing")
            wide = page.locator("#ws-content").bounding_box()["width"]; expect(wide>1390,f"FRAME-2 {what} moves the app: {wide}"); close(); expect(comes(held,"")=="" and page.get_attribute(button,"aria-expanded")=="false" and at()==["Apps","Finance"],f"FRAME-3 {what} stays, or the app is left: {held()} {at()}")
    page.click("#menu"); page.click("#apps-open"); expect(held()=="apps" and not page.locator("#tabs").is_visible(),"FRAME-3 two at a time")
    page.keyboard.press("Escape"); expect(page.evaluate("document.activeElement.id")=="apps-open","FRAME-3 Escape loses the keyboard: "+page.evaluate("document.activeElement.outerHTML.slice(0,80)"))
    page.click("#menu"); picture(page,"frame-menu-1440"); page.locator("#tabs").get_by_text("Work",exact=True).click(); expect(at()[0]=="Work" and held()=="" and page.locator("#tabs").bounding_box()["width"]>150,"FRAME-2 a section from the menu, and the side beside it again")
    section(page,"Apps"); page.click("#menu"); page.reload(); sign_in(page,url); expect(page.locator("#tabs").bounding_box()["width"]>150,"FRAME-2 the menu over an app changes the side of the sections")
    section(page,"Apps","Finance"); page.click("#home"); expect(at()[0]!="Apps","FRAME-2 the star leads nowhere"); section(page,"Apps","Finance")

    # FRAME-4. The state has a shape and words, and the lines behind it.
    page.evaluate("showStatus({overall:'attention',sources:[],alerts:[{level:'problem',text:'backup-box: disk is 97% full'}]},null,null)")
    expect("Needs attention" in page.locator("#state-open").inner_text() and page.locator("#state-open.attention").count()==1,"FRAME-4 trouble is not said in the bar"); page.click("#state-open"); said = page.locator("#status").inner_text()
    expect("disk is 97% full" in said and page.locator("#status").get_attribute("data-tag")==page.locator(".tag").text_content(),"FRAME-4 the lines behind the state: "+said); picture(page,"frame-state-1440"); page.keyboard.press("Escape")

    # FRAME-5. Stop is in the bar. With something to explain it takes a line of its own, and the app moves down for it.
    stop = page.locator("#controls button",has_text="Stop all work"); box = stop.bounding_box(); expect(box["y"]<52 and box["height"]>=44,f"FRAME-5 the stop switch is not in the bar: {box}")
    stop.click(); page.locator("#controls",has_text="Resume work").wait_for()
    for width,theme in looks(page,(320,390,700,1440)):
        row,app = page.locator("#controls").bounding_box(),page.locator("#ws-content").bounding_box(); expect(row["y"]>=50 and app["y"]>=row["y"]+row["height"]-1 and not sideways(page),f"FRAME-5 stopped, {width}: {row} above {app}"); picture(page,f"frame-stopped-{width}-{theme}") if width in (390,1440) else None
    page.set_viewport_size(dict(width=1440,height=400)); page.evaluate("ws.style.minHeight='2000px';scrollTo(0,600)"); page.wait_for_timeout(200)
    expect(page.locator("#controls").bounding_box()["y"]>=50 and page.get_by_text("Resume work",exact=True).bounding_box()["y"]<200,"FRAME-5 the way to resume scrolls away")
    page.set_viewport_size(dict(width=1440,height=900)); page.locator("#controls").get_by_text("Resume work",exact=False).first.click(); stop.wait_for()
    # A request that waits takes the line, and Stop stays in the bar, also far down the page.
    asker = call(url,"identities",name="asker",scopes=["read","home"],request_id="asker")["token"];
    r = urllib.request.Request(url+"/v1/approvals",json.dumps(dict(request_id="ask",action="restart",revision=page.evaluate("overview.device.revision"))).encode(),{"Authorization":"Bearer "+asker,"Content-Type":"application/json"}); urllib.request.urlopen(r,timeout=10).close()
    page.evaluate("checkStatus()"); page.get_by_text("Waiting for approval",exact=False).wait_for()
    for width in (320,390,700,1440):
        page.set_viewport_size(dict(width=width,height=600)); page.evaluate("scrollTo(0,0)"); page.wait_for_timeout(150); bar = stop.bounding_box(); expect(bar["y"]<52 and not comes(lambda:page.evaluate(CROWDED),[],2) and not sideways(page),f"FRAME-5 with a request, {width}: {bar} {page.evaluate(CROWDED)}")
        if width>=700: page.evaluate("scrollTo(0,600)"); page.wait_for_timeout(150); low = page.get_by_text("Deny",exact=True).bounding_box(); expect(stop.bounding_box()["y"]<52 and 50<=low["y"]<300,f"FRAME-5 with a request, far down, {width}: {stop.bounding_box()} {low}")
    # With the agents and the menu open too, Stop can still be pressed. And the keyboard never rests on something under the line.
    page.evaluate("scrollTo(0,0)"); page.click("#dock-open"); page.locator("#dock").wait_for(); page.click("#menu"); expect(stop.evaluate("n=>{const b=n.getBoundingClientRect();return n.contains(document.elementFromPoint(b.x+b.width/2,b.y+b.height/2))}"),"FRAME-5 the agents and the menu cover Stop"); page.keyboard.press("Escape"); page.click("#dock-open")
    row = page.locator("#controls").bounding_box(); expect(page.evaluate("parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop)")>=row["y"]+row["height"]-13,"FRAME-5 the keyboard can rest under the line")
    picture(page,"frame-request-1440"); page.get_by_text("Deny",exact=True).click(); expect(comes(lambda:page.locator("#controls p").count(),0)==0,"FRAME-5 the line stays after the answer"); page.set_viewport_size(dict(width=1440,height=900)); page.evaluate("ws.style.minHeight='';scrollTo(0,0)")
    # The keyboard goes through the menu in the order that is seen.
    page.click("#menu"); seen = []
    for _ in range(20): page.keyboard.press("Tab"); seen.append(page.evaluate("document.activeElement.id"))
    expect({"theme","connect","disconnect"}<=set(seen),f"FRAME-2 the keyboard does not reach all of the menu: {seen}"); page.keyboard.press("Escape")
    page.click("#menu"); page.set_viewport_size(dict(width=390,height=844)); expect(comes(held,"")=="","FRAME-3 the menu stays open when the window gets narrow"); page.set_viewport_size(dict(width=1440,height=900))
    page.click("#menu"); page.mouse.click(100,820); expect(held()=="side","FRAME-3 a press between the menu's buttons closes it"); page.keyboard.press("Escape")
    # FRAME-6. An answer to a press is seen, and goes.
    page.wait_for_timeout(800); page.evaluate("wm.textContent='Saved for the check'"); expect(comes(lambda:page.locator("#ws-message.fresh").count(),1)==1 and page.locator("#ws-message").bounding_box()["width"]>100,"FRAME-6 an answer is not seen")

    # SET-1 to SET-3. Atlas's settings lead to each app's, and each app's lead back.
    for name in ("Job Search","Finance","GigCheck","Food","Shopping","Income experiments"):
        section(page,"Settings"); page.get_by_role("button",name="Open the settings of "+name,exact=True).click(); expect(comes(lambda:(at(),current()),(["Apps",name],"Settings"))==(["Apps",name],"Settings"),f"SET-2 {name}: {at()} {current()}")
        link = page.locator(".set-link button").locator("visible=true"); link.click(); expect(comes(lambda:at()[0],"Settings")=="Settings" and page.locator("#settings").is_visible(),f"SET-2 {name} does not lead back"); page.go_back(); expect(comes(at,["Apps",name])==["Apps",name],f"SET-2 Back from Atlas's settings: {at()}")
    page.keyboard.press("Control+k"); page.fill("#find-text","finance settings"); page.keyboard.press("Enter"); expect(comes(lambda:(at(),current()),(["Apps","Finance"],"Settings"))==(["Apps","Finance"],"Settings"),"SET-3 search does not lead to an app's settings")
    page.wait_for_timeout(550); page.evaluate("goApp('Finance')"); expect(comes(current,"Overview")=="Overview","SET-2 an app keeps opening on its settings"); page.wait_for_timeout(50)      # a click right after search closes is ignored on purpose
    section(page,"Settings"); page.get_by_label("Colors").select_option("light"); expect(page.evaluate("document.body.classList.contains('light')"),"SET-1 the colors"); page.get_by_label("Colors").select_option(""); expect(page.evaluate("localStorage.length===0||!Object.values({...localStorage}).includes('light')"),"SET-1 like the system is not kept")
    for width,theme in looks(page,(320,390,768,1440)): expect(not sideways(page) and not page.evaluate(SMALL),f"SET-1 {width} {theme}: {page.evaluate(SMALL)}"); picture(page,f"settings-{width}-{theme}") if width in (390,1440) else None

    # A revoked sign-in stops looking active at once, and one revoked elsewhere at the next refresh.
    for name in ("bob","eve"): call(url,"identities",name=name,scopes=["read"],request_id=name)
    people = lambda: page.locator("#settings").inner_text(); page.get_by_role("button",name="List identities").click(); page.get_by_role("button",name="Revoke bob").click(); expect(comes(lambda:"bob · read · revoked" in people(),True),"SET-1 a revoked sign-in looks active")
    call(url,"identities/eve/revoke"); page.evaluate("again(document.createElement('button'))"); expect(comes(lambda:"eve · read · revoked" in people() and not page.get_by_role("button",name="Revoke eve").count(),True),"SET-1 a refresh leaves the list of sign-ins old")

    # Signing out clears all of it, and another sign-in has no Settings.
    page.set_viewport_size(dict(width=1440,height=900)); section(page,"Apps","Finance"); page.click("#state-open"); sign_out(page); expect(page.evaluate("!flap&&!setForms.children.length&&!document.body.classList.contains('inapp')&&!settingsBox.children.length&&!$('#app-now').textContent&&!statusBox.textContent.includes('97%')") and not page.locator("#apps-open").is_visible(),"the frame stays after signing out")
    guest = call(url,"identities",name="guest",scopes=["read"],request_id="g")["token"]; sign_in(page,url,guest); expect("Settings" not in page.locator("#tabs").inner_text(),"SET-4 a limited sign-in is offered Settings"); section(page,"Apps"); page.locator("#apps-open").wait_for(); expect(not page.locator(".set-link").count(),"SET-4 a limited sign-in is led to Atlas's settings")
    expect(not errors,f"page errors: {errors}")
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("An app has the window at 7 widths in 2 themes, Atlas is one press away, and the settings lead both ways")
