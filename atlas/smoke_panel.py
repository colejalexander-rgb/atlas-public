"""The agents beside an open app, and the way back (ORBIT-01, ORB-14 and ORB-15), in a real browser. Everything here is made up."""
import sys, tempfile
from browser_case import TOKEN, browser, comes, looks, picture, section, server, sideways, sign_in, sign_out, open_app
from smoke_today import ask

problems = []
def expect(ok,what): problems.append(what) if not ok else None
SMALL = "[...document.querySelectorAll('#dock button,#dock select,#dock-open')].filter(n=>n.offsetParent&&n.getBoundingClientRect().height<44).map(n=>n.textContent)"
with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    page = b.new_page(viewport=dict(width=1440,height=900)); errors = []; page.on("pageerror",lambda e:errors.append(str(e)))
    ask(url,"crew",id="ledger",name="Ledger",duty="Explains the budget.",part="staff",provider="claude",share_pct=10,topic="finance")
    sign_in(page,url,to=None); dock = page.locator("#dock"); opener = page.locator("#dock-open"); where = lambda:page.evaluate("[tab,tab==='Apps'?appOpen:'',dock.open,find.open]")
    top = lambda:page.evaluate("scrollY"); address = page.url
    # An app with an agent. What is typed, the place and the choice stay, open and closed.
    section(page,"Apps","GigCheck"); page.locator("#gig input").first.wait_for(); field = page.locator("#gig input[type=number]").first; field.fill("14.25"); page.evaluate("scrollTo(0,300)"); page.wait_for_timeout(100)
    spot = lambda:page.evaluate("[...document.querySelectorAll('#gig input[type=number]')][0].getBoundingClientRect().top"); before = spot()
    opener.evaluate("n=>n.focus({preventScroll:true})"); page.keyboard.press("Enter"); dock.get_by_text("Not configured").wait_for()
    expect("No agent works on GigCheck." in dock.inner_text() and opener.get_attribute("aria-expanded")=="true","ORB-14 an app without an agent: "+dock.inner_text())
    expect(field.input_value()=="14.25" and field.is_visible() and page.locator("body.docked").count()==1,"ORB-14 beside the app"); field.focus(); field.fill("15"); expect(field.input_value()=="15" and dock.is_visible(),"ORB-14 the app can be used beside it")
    page.keyboard.press("Escape"); expect(not dock.is_visible() and field.input_value()=="15" and page.evaluate("appOpen")=="GigCheck","ORB-15 Escape closes the panel"); expect(abs(spot()-before)<3,f"ORB-14 the place in the app moved from {before} to {spot()}")
    # Finance has one. The panel follows the app, and Recipes has a place although it is no app.
    page.evaluate("scrollTo(0,0)"); section(page,"Apps","Finance"); opener.click(); card = dock.locator(".agent-card"); card.wait_for(); expect("Ledger" in card.inner_text() and "Now" in card.inner_text() and "Next" in card.inner_text() and "Only the pretend AI has run so far" in dock.inner_text(),"ORB-14 the agent of Finance: "+dock.inner_text())
    expect("Recipes" not in page.locator("#apps").text_content(),"ORB-14 Recipes is offered as an app"); dock.get_by_label("Topic").select_option("recipes"); expect("Not configured" in dock.inner_text() and "No agent works on Recipes." in dock.inner_text(),"ORB-14 Recipes: "+dock.inner_text())
    page.evaluate("checkStatus()"); page.wait_for_timeout(300); expect(dock.get_by_label("Topic").input_value()=="recipes","ORB-14 a check changes the topic")
    open_app(page,"Job Search"); expect(comes(lambda:"No agent works on Job Search." in dock.inner_text(),True) and dock.is_visible(),"ORB-14 the panel does not follow the app: "+dock.inner_text())
    open_app(page,"Finance"); card.wait_for()
    # The search above the panel: Escape takes the search first, then the panel.
    page.keyboard.press("Control+k"); expect(where()==["Apps","Finance",True,True],f"the search over the panel: {where()}"); page.keyboard.press("Escape"); expect(where()==["Apps","Finance",True,False],f"ORB-15 the first Escape: {where()}"); page.keyboard.press("Escape"); expect(where()==["Apps","Finance",False,False],f"ORB-15 the second Escape: {where()}")
    expect(page.evaluate("document.activeElement!==document.body"),"ORB-15 the keyboard is lost after Escape")
    # Back does the same, and then walks through the places. The panel is there again after an agent was opened from it.
    opener.click(); card.wait_for(); page.keyboard.press("Control+k"); page.go_back(); expect(comes(where,["Apps","Finance",True,False])==["Apps","Finance",True,False],f"ORB-15 Back with the search open: {where()}")
    page.wait_for_timeout(550); card.get_by_role("button").click(); comes(where,["Agents","",False,False]); expect(comes(lambda:page.locator(".talk h3").first.inner_text(),"Ledger")=="Ledger","ORB-14 the agent opens in Agents")
    page.go_back(); expect(comes(where,["Apps","Finance",True,False])==["Apps","Finance",True,False],f"ORB-15 Back from the agent: {where()}"); card.wait_for()
    page.go_back(); expect(comes(where,["Apps","Finance",False,False])==["Apps","Finance",False,False],f"ORB-15 Back closes the panel: {where()}")
    # From one section to another and back, at the same height.
    section(page,"Status"); page.set_viewport_size(dict(width=1440,height=500)); page.evaluate("scrollTo(0,200)"); page.wait_for_timeout(100); y = top(); expect(y>0,"the page is too short for this check"); page.keyboard.press("3"); comes(lambda:where()[0],"Development"); page.go_back(); expect(comes(lambda:where()[0],"Status")=="Status" and comes(top,y)==y,f"ORB-15 the height in Status: {y} became {top()}")
    page.go_back(); expect(comes(where,["Apps","Finance",False,False])==["Apps","Finance",False,False],f"ORB-15 two places back: {where()}"); page.go_forward(); expect(comes(lambda:where()[0],"Status")=="Status",f"ORB-15 Forward: {where()}"); page.go_back(); comes(where,["Apps","Finance",False,False]);
    # A panel closed with Escape is not opened again by Back.
    opener.click(); card.wait_for(); page.keyboard.press("Escape"); page.go_back(); page.wait_for_timeout(300); expect(where()[2] is False or where()[1]!="Finance",f"ORB-15 Back opens what was closed: {where()}"); section(page,"Apps","Finance"); page.locator("#dock[open]").count() and page.keyboard.press("Escape")
    expect(page.url==address,"ORB-16 the address changed: "+page.url)
    expect(set(page.evaluate("Object.keys(history.state.atlas)"))<={"s","n","tab","app","layers","by","spare"},"ORB-16 what the browser keeps")
    # From 1150 pixels beside the app, below that over it. The panel stays when the window changes.
    page.set_viewport_size(dict(width=1150,height=800)); opener.click(); card.wait_for(); main = lambda:page.evaluate("document.querySelector('main').getBoundingClientRect().right"); edge = lambda:page.evaluate("dock.getBoundingClientRect().left"); modal = lambda:page.evaluate("dock.matches(':modal')")
    expect(main()<=edge()+1 and not modal(),f"ORB-14 at 1150 the app ends at {main()} and the panel starts at {edge()}"); page.set_viewport_size(dict(width=1149,height=800)); expect(comes(modal,True) and card.is_visible() and main()>edge(),"ORB-14 at 1149 it lies over the app"); page.keyboard.press("Escape"); expect(comes(lambda:page.locator("body.docked").count(),0)==0 and where()[2] is False,"ORB-15 Escape closes the sheet")
    for app in ("Finance","GigCheck","Job Search","Burble","Income experiments"):
        page.set_viewport_size(dict(width=1150,height=800)); section(page,"Apps",app); page.locator("#dock[open]").count() or opener.click(); dock.locator("h2").wait_for()
        for width,theme in looks(page,(1150,1440)): expect(not sideways(page) and page.evaluate("[...document.querySelectorAll('#ws-content *')].filter(n=>n.checkVisibility()&&n.getBoundingClientRect().right>dock.getBoundingClientRect().left+1&&!n.closest('svg,.apptabs')).length")==0 and page.evaluate("dock.getBoundingClientRect().top>=Math.max(...[...document.querySelectorAll('header,.apptabs')].map(n=>n.getBoundingClientRect().bottom))-1"),f"ORB-17 {app} {width} {theme}: the app reaches under the panel")
        page.set_viewport_size(dict(width=1440,height=900)); picture(page,f"panel-{app.replace(' ','')}")
    section(page,"Apps","Finance"); page.keyboard.press("Escape"); comes(lambda:where()[2],False)
    for width in (320,390,768,840,1024):
        for theme in ("light","dark"):
            page.set_viewport_size(dict(width=width,height=844)); page.evaluate("t=>document.body.classList.contains('light')===(t==='light')||does.theme()",theme); opener.click(); card.wait_for(); page.wait_for_timeout(320)
            expect(modal() and not sideways(page) and not page.evaluate(SMALL),f"ORB-17 the sheet at {width} {theme}: {page.evaluate(SMALL)}"); picture(page,f"sheet-{width}-{theme}") if width in (390,768) else None
            dock.get_by_role("button",name="Close").click() if theme=="light" else page.go_back(); expect(comes(lambda:where()[2],False) is False,f"the sheet stays open at {width}"); page.wait_for_timeout(100)
    # On a phone Back closes More before it goes anywhere, and the agent switched off is told at once.
    page.set_viewport_size(dict(width=390,height=844)); page.locator("#tabs .more").click(); page.go_back(); expect(comes(lambda:page.locator("#tabs").get_attribute("class"),"tabs")=="tabs" and where()[:2]==["Apps","Finance"],"ORB-15 Back and More")
    # The height and the keyboard are the ones that were left, also after the panel or the search was open there.
    page.set_viewport_size(dict(width=1440,height=400)); section(page,"Apps","GigCheck"); opener.click(); dock.get_by_text("Not configured").wait_for(); page.keyboard.press("Escape"); field.evaluate("n=>n.focus({preventScroll:true})"); page.evaluate("scrollTo(0,300)"); page.wait_for_timeout(100); y = top(); expect(y>200,f"the page is too short: {y}")
    page.locator("#tabs").get_by_text("Status",exact=True).evaluate("n=>n.click()"); page.go_back(); expect(comes(where,["Apps","GigCheck",False,False])[:2]==["Apps","GigCheck"] and comes(top,y)==y and page.evaluate("document.activeElement.type")=="number",f"ORB-15 the place after the panel: {y} became {top()}, on {page.evaluate('document.activeElement.outerHTML.slice(0,80)')}")
    page.keyboard.press("Control+k"); page.keyboard.press("Escape"); page.evaluate("scrollTo(0,250)"); page.wait_for_timeout(100); page.locator("#tabs").get_by_text("Status",exact=True).evaluate("n=>n.click()"); page.go_back(); expect(comes(top,250)==250,f"ORB-15 the place after the search: 250 became {top()}")
    # An app opened by search is one place, not two.
    page.set_viewport_size(dict(width=1440,height=900)); section(page,"Status"); page.keyboard.press("Control+k"); page.keyboard.type("finance"); page.locator(".hit",has_text="app").first.click(); comes(where,["Apps","Finance",False,False]); page.wait_for_timeout(550); page.go_back(); expect(comes(lambda:where()[0],"Status")=="Status",f"ORB-15 Back after the search opened an app: {where()}"); section(page,"Apps","Finance")
    # A slow answer holds nothing up: the places after it are kept, with their own height.
    held = []; section(page,"Status"); page.route("**/v1/gig*",lambda r:held.append(r)); page.evaluate("goApp('GigCheck')"); comes(lambda:where()[1],"GigCheck"); section(page,"Work"); section(page,"Status"); page.evaluate("goApp('Finance')")
    page.go_back(); expect(comes(lambda:where()[0],"Status")=="Status",f"ORB-15 Back before the app is there: {where()}"); page.evaluate("goApp('Finance')"); section(page,"Work"); section(page,"Records")
    page.go_back(); expect(comes(lambda:where()[0],"Work")=="Work" and page.evaluate("trail.app===null&&trail.quiet===0"),f"ORB-15 Back while an app still loads: {where()}"); page.unroute("**/v1/gig*"); section(page,"Apps","Finance")
    # Narrower with the search over the panel: the search stays on top and keeps what is typed.
    opener.click(); card.wait_for(); page.keyboard.press("Control+k"); page.keyboard.type("st"); page.set_viewport_size(dict(width=1000,height=800)); comes(modal,True); page.keyboard.type("a"); expect(page.locator("#find-text").input_value()=="sta","ORB-15 the search under the sheet"); page.keyboard.press("Escape"); expect(comes(where,["Apps","Finance",True,False])==["Apps","Finance",True,False],f"ORB-15 Escape after the resize: {where()}")
    # Atlas stops answering: no old state stands as a current one, and the keyboard stays in the sheet.
    page.route("**/v1/**",lambda r:r.abort()); page.evaluate("checkStatus()"); dock.get_by_text("The agents are unavailable.",exact=False).wait_for(); expect(not card.count(),"ORB-14 an old state stays when Atlas is away"); page.unroute("**/v1/**"); again = dock.get_by_role("button",name="Try again"); again.focus(); page.keyboard.press("Enter"); card.wait_for(); expect(page.evaluate("dock.contains(document.activeElement)"),"the keyboard after Try again"); page.evaluate("checkStatus()"); page.wait_for_timeout(300)
    # The Agents section goes away while the panel is open.
    def fewer(r): a = r.fetch(); o = a.json(); o["sections"] = [x for x in o["sections"] if x!="Agents"]; r.fulfill(response=a,json=o)
    page.route("**/v1/overview*",fewer); page.evaluate("checkStatus()"); expect(comes(lambda:where()[2] or opener.is_visible(),False) is False,"the panel stays without the Agents section"); page.unroute("**/v1/overview*"); page.evaluate("checkStatus()"); expect(comes(opener.is_visible,True),"the button does not come back")
    # A read that fails is said, and another try mends it.
    page.set_viewport_size(dict(width=1440,height=900)); page.route("**/crew/map*",lambda r:r.abort()); opener.click(); page.evaluate("side.data=null;loadDock()"); dock.get_by_text("The agents are unavailable.",exact=False).wait_for(); page.unroute("**/crew/map*"); dock.get_by_role("button",name="Try again").click(); card.wait_for()
    # Signing out takes it all away, and Back brings nothing of it.
    sign_out(page); expect(not dock.is_visible() and page.evaluate("dock.children.length+dockList.children.length+trail.left.size")==0 and page.evaluate("side.data")is None and "Ledger" not in page.content(),"ORB-16 the panel after signing out")
    page.go_back(); page.wait_for_timeout(300); expect(page.url==address and page.locator("#signin").is_visible() and "Ledger" not in page.locator("body").inner_text(),"ORB-16 Back after signing out")
    # Signed in again on the same page: Back passes what belongs to the earlier sign-in and ends.
    sign_in_again = lambda:(page.fill("#token",TOKEN),page.click("#connect"),page.get_by_text("Signed in to Atlas").wait_for())
    page.goto(url); sign_in_again(); [section(page,n) for n in ("Status","Work","Agents")]; sign_out(page); sign_in_again(); section(page,"Status"); page.evaluate("window.pops=0;addEventListener('popstate',()=>pops++)")
    page.go_back(); expect(comes(lambda:where()[0],"Today")=="Today","ORB-15 Back after signing in again"); page.evaluate("setTimeout(()=>history.back())"); page.wait_for_timeout(1500); expect((page.evaluate("window.pops") or 0)<12,f"ORB-15 Back goes round: {page.evaluate('window.pops')}")
    expect(not errors,str(errors))
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("The agents open beside the app and Back returns, at 7 widths in 2 themes")
