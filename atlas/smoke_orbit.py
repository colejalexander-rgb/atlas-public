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
    # A phone: the bar below, and the name above leads back from an app.
    page.set_viewport_size(dict(width=390,height=844)); section(page,"Apps","Finance"); expect("Finance" in crumb() and page.locator("#crumb").is_visible(),"the phone does not name the app"); picture(page,"orbit-app-390")
    page.click("#home"); expect(comes(lambda:page.evaluate("tab"),first)==first,"the phone's name does not lead back")
    # ORB-3 and ORB-16: nothing of the frame that names a place stays after signing out.
    section(page,"Apps","Finance"); page.click("#disconnect"); expect(not page.locator("#tabs button").count() and crumb()=="" and page.evaluate("!document.body.classList.contains('inapp')"),"the frame stays after signing out")
    expect(not errors,f"page errors: {errors}")
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("The frame folds in an app, keeps its names and leads back")
