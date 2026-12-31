"""The Orbit frame: the sections at the side, folded in an app, the phone's bar, and the way back. ORBIT-01."""
import sys, tempfile
from browser_case import browser, comes, picture, section, server, sideways, sign_in, tab

problems = []
def expect(ok,what): problems.append(what) if not ok else None

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    page = b.new_page(viewport=dict(width=1440,height=900),color_scheme="dark",reduced_motion="reduce"); errors = []; page.on("pageerror",lambda e:errors.append(str(e))); page.on("console",lambda m:errors.append(m.text) if m.type=="error" else None)
    sign_in(page,url)
    side = lambda:page.locator("#tabs").bounding_box()["width"]
    crumb = lambda:page.locator("#crumb").inner_text().replace("\n"," ").strip()
    first = page.evaluate("tabs[0]")
    # ORB-2: wide in a section, folded in an app, and back again. The names stay as labels.
    expect(side()>150,f"the sections are folded outside an app: {side()}")
    section(page,"Apps","Finance"); expect(side()<60,f"an app does not fold the sections: {side()}"); expect(crumb()=="Atlas / Finance",f"the line above says {crumb()}")
    for name in (first,"Development"): expect(page.get_by_role("button",name=name,exact=True).first.is_visible(),f"{name} has no name in the rail")
    expect(page.locator("#search").is_visible() and page.locator("#apps button").count()>=4,"search or another app is not one press away"); picture(page,"orbit-app-1440")
    page.locator("#apps").get_by_text("Job Search",exact=True).click(); expect(comes(crumb,"Atlas / Job Search")=="Atlas / Job Search",f"another app: {crumb()}")
    page.click("#menu"); expect(side()>150,"the menu does not unfold in an app"); page.click("#menu"); expect(side()<60,"the menu does not fold again")
    page.click("#home"); expect(comes(lambda:page.evaluate("tab"),first)==first and side()>150,f"the name does not lead back: {page.evaluate('tab')}")
    # The choice in an app does not change the choice for the sections.
    section(page,"Apps"); page.click("#menu"); page.click("#home"); page.reload(); sign_in(page,url); expect(side()>150,"folding in an app was kept for the sections")
    for width in (700,840,1024,1099):
        page.set_viewport_size(dict(width=width,height=800)); expect(comes(lambda:side()<60,True),f"{width}: the sections are not folded"); expect(not sideways(page),f"{width} scrolls sideways")
        bad = page.evaluate("[...document.querySelectorAll('#tabs button:not(.more)')].filter(n=>!n.querySelector('svg')||!n.title).map(n=>n.textContent)"); expect(not bad,f"{width}: no symbol or label on {bad}")
    # A short window, as a phone on its side: most of the side is for the sections, and the one in use is in view.
    for width,height in ((844,390),(720,422),(844,340),(1280,360)):
        page.set_viewport_size(dict(width=width,height=height)); tab(page,"Records").click(); box = page.locator("#tabs").bounding_box(); on = page.locator("#tabs [aria-current=true]").bounding_box()
        expect(box["height"]>height*.7 and box["y"]+box["height"]<=height,f"{width}x{height}: the sections get {box['height']:.0f} px"); expect(on["y"]>=box["y"] and on["y"]+on["height"]<=box["y"]+box["height"]+1,f"{width}x{height}: the section in use is out of view")
        expect(page.locator("#search").is_visible() and page.locator("#theme").is_visible() and not sideways(page),f"{width}x{height}: search, theme or width")
    # A refresh leaves the list of sections where it was moved to, and a long line above takes no room from the buttons.
    page.set_viewport_size(dict(width=720,height=340)); page.evaluate("()=>{document.querySelector('#tabs').scrollTop=0;document.querySelector('.tag').textContent='Live readings · Controls simulated · Your own Finance and pull requests · Chat is real'}")
    small = page.evaluate("['#search','#theme'].map(s=>document.querySelector(s).getBoundingClientRect().width).filter(w=>w<44)"); expect(not small,f"search and theme shrink to {small}")
    page.evaluate("()=>refresh()"); expect(page.evaluate("document.querySelector('#tabs').scrollTop")==0,"a refresh moves the list of sections")
    # Nothing to press stands under the notch or the home line of a phone on its side.
    page.set_viewport_size(dict(width=844,height=390)); device = page.context.new_cdp_session(page); device.send("Emulation.setSafeAreaInsetsOverride",dict(insets=dict(left=47,right=47,bottom=21))); picture(page,"orbit-notch-844")
    under = page.evaluate("[...document.querySelectorAll('button')].map(n=>[n.textContent,n.getBoundingClientRect(),getComputedStyle(n).position]).filter(([,b])=>b.width&&(b.left<47||b.right>innerWidth-47)).map(x=>x[0])"); expect(not under,f"under the notch: {under}")
    low = page.evaluate("document.querySelector('#tabs').getBoundingClientRect().bottom"); expect(low<=390-21,f"the sections reach under the home line: {low}")
    device.send("Emulation.setSafeAreaInsetsOverride",dict(insets={}))
    # What is wrong and what is unknown are both told in words, in every section.
    page.set_viewport_size(dict(width=1440,height=900)); tab(page,"Work").click()
    page.evaluate("showStatus({overall:'attention',sources:[],alerts:[{level:'problem',text:'backup-box: disk is 97% full'},{level:'unknown',text:'No current reading from sample-pc'}]},null,null)")
    said = page.locator("#status").inner_text(); expect("Alert: backup-box: disk is 97% full" in said and "Unknown: No current reading from sample-pc" in said and page.locator("#status p").last.is_visible(),f"Work says only: {said}")
    # Search offers the menu's command, whichever way the menu stands.
    for word in ("Fold menu","Unfold menu"):
        page.keyboard.press("Control+k"); page.fill("#find-text","fold menu"); expect(page.locator("#found").get_by_text(word,exact=True).count()==1,f"search does not offer {word}"); page.keyboard.press("Enter")
    comes(lambda:page.evaluate("performance.now()-shutAt>500"),True)      # a click right after search closes is ignored on purpose
    # A phone: the bar below, and the name above leads back from an app.
    page.set_viewport_size(dict(width=390,height=844)); section(page,"Apps","Finance"); expect("Finance" in crumb() and page.locator("#crumb").is_visible(),"the phone does not name the app"); picture(page,"orbit-app-390")
    # The line that says what is real is never drawn over the name.
    for width in (320,390):
        page.set_viewport_size(dict(width=width,height=844)); page.evaluate("()=>{document.querySelector('.tag').textContent='Live readings · Controls simulated · Chat is real · and more, on three lines at least'}"); high = page.evaluate("[document.querySelector('.tag').getBoundingClientRect().top,(r=>{r.selectNodeContents(document.querySelector('#home'));return Math.max(...[...r.getClientRects()].map(b=>b.bottom))})(document.createRange())]")
        expect(high[0]>=high[1]-1,f"{width}: the header's line starts at {high[0]:.0f}, the name ends at {high[1]:.0f}"); picture(page,f"orbit-tag-{width}")
    page.click("#home"); expect(comes(lambda:page.evaluate("tab"),first)==first,"the phone's name does not lead back")
    # ORB-3 and ORB-16: nothing of the frame that names a place stays after signing out.
    section(page,"Apps","Finance"); page.click("#disconnect"); expect(not page.locator("#tabs button").count() and crumb()=="" and page.evaluate("!document.body.classList.contains('inapp')"),"the frame stays after signing out")
    expect(not errors,f"page errors: {errors}")
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("The frame folds in an app, keeps its names and leads back")
