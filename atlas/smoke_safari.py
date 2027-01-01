"""Every section and app in WebKit, the engine of Safari, at iPhone size in both themes, with made-up records. SAFARI-01.

WebKit on Linux is not an iPhone. It shows how Safari lays out and draws the page. It cannot show the phone's own
keyboard, pickers, notch, toolbars or fonts, or Atlas opened from the Home Screen.
"""
import json, sys, tempfile
from browser_case import CHECK, LISTS, browser, comes, picture, section, server, sign_in, tab, unfold
from smoke_today import ask, fill, post

# Each section with words that are there once it is drawn and its folds are open.
SECTIONS = {"Today":"Needs attention","Development":"What blocks completion","Agents":"Which agent","Status":"Add or change a service","Work":"Tasks","Usage":"Assistant used","Home":"Desktop power","Network":"Domain","Records":"View recent events","Settings":"Create sign-in"}
APPS = {"Job Search":"Seed Packer","GigCheck":"Shifts","Finance":"Paper shop","Burble":"Settings","Food":"What can you cook?","Income experiments":"New experiment"}
LEDGER = {"finance-data":dict(accounts={"a":dict(id="a",name="Everyday",institution="Example Bank",type="depository",subtype="checking",currency="USD",ledger="1200.50",balanceDate="2026-12-20")},
    transactions={"t":dict(id="t",accountId="a",amount="42.10",date="2026-12-20",description="Paper shop",status="posted")})}
# An iPhone zooms in when a field with letters under 16 pixels is tapped.
SMALL = """()=>[...document.querySelectorAll('input:not([type=checkbox],[type=radio]),select,textarea')].filter(n=>n.checkVisibility()&&parseFloat(getComputedStyle(n).fontSize)<16).map(n=>n.tagName+' '+(n.ariaLabel||n.id)+' makes the phone zoom in')"""
UNFOLD = "([name,words])=>{const n=document.querySelector('#ws-content');n.querySelectorAll('details').forEach(d=>{d.open=true});return tab===name&&n.innerText.includes(words)}"
# Every button of the bottom bar can be pressed: nothing lies over it.
COVERED = """()=>{const bar=[...document.querySelectorAll('#tabs button')].filter(n=>n.offsetParent);return [...bar.filter(n=>{const b=n.getBoundingClientRect();return !n.contains(document.elementFromPoint(b.x+b.width/2,b.y+b.height/2))}).map(n=>n.textContent+' is covered'),...(bar.length<5?['the bar has only '+bar.length+' buttons']:[])]}"""

problems = []
def note(where,found): problems.extend(f"{where}: {x}" for x in found)

with tempfile.TemporaryDirectory() as d, server(d,settings={"ATLAS_LIVE_STATUS":"on"}) as url, browser(safari=True) as b:
    fill(url); post(url,"services/sample"); ask(url,"ledger/import",records=json.dumps(LEDGER)); ask(url,"gig/shifts",id="s",day="2026-12-20",platform="Spark",gross_cents=10000,miles100=6000,minutes=240)
    errors = []; seen = 0
    def fresh(**size):
        page = b.new_page(color_scheme="dark",reduced_motion="reduce",**size); page.on("pageerror",lambda e:errors.append(str(e)))
        page.on("console",lambda m:errors.append(m.text) if m.type=="error" and "Failed to load" not in m.text else None); return page
    phone = fresh(viewport=dict(width=393,height=659),is_mobile=True,has_touch=True); phone.goto(url); checks = lambda:phone.evaluate(CHECK,True)+phone.evaluate(LISTS)+phone.evaluate(SMALL)
    note("signed out",checks()); sign_in(phone,url,to=None)
    def look(where):
        global seen; seen += 1; note(where,checks()+phone.evaluate(COVERED)); picture(phone,"safari-"+where.replace(" ","-"))
    for theme in ("dark","light"):
        if (phone.locator("body.light").count()==1)!=(theme=="light"): phone.evaluate("does.theme()")
        for name,words in SECTIONS.items():
            tab(phone,name).click()
            if not comes(lambda:phone.evaluate(UNFOLD,[name,words]),True): problems.append(f"{name} {theme}: never shows {words}")
            look(f"{name} {theme}")
        for app,words in APPS.items():
            section(phone,"Apps",app)
            if app=="Job Search": unfold(phone)      # its next steps are behind one button on a phone (JOB-32)
            phone.locator("#ws-content").get_by_text(words).locator("visible=true").first.wait_for(); phone.evaluate("document.querySelectorAll('#ws-content details').forEach(d=>{d.open=true})"); look(f"{app} {theme}")
        for view,words in (("Retail arbitrage","Check an item"),("Surplus auctions","Shortlist"),("Settings","What to look for"),("Experiments","New experiment")):
            phone.locator("#income>.tabs").get_by_text(view,exact=True).click(); phone.locator("#income").get_by_text(words).locator("visible=true").first.wait_for(); look(f"{view} {theme}")
        phone.get_by_role("button",name="New experiment").click(); look(f"New experiment {theme}"); phone.get_by_role("button",name="Clear and close").locator("visible=true").click()
        # The agents beside an app, and the search, are dialogs. Safari has its own rules for those.
        phone.locator("#dock-open").click(); phone.locator("#dock[open]").wait_for(); note(f"agents' panel {theme}",checks()); picture(phone,f"safari-panel-{theme}"); phone.locator("#dock").get_by_text("Close",exact=True).click()
        phone.click("#search"); phone.fill("#find-text","finance"); phone.locator(".hit").first.wait_for(); note(f"search {theme}",checks()); picture(phone,f"safari-search-{theme}"); phone.click("#find-close"); phone.wait_for_timeout(600)
    # A message about something saved stays under the bottom bar when both are in one place.
    section(phone,"Apps","Finance"); phone.locator("#fin").wait_for()
    phone.evaluate("()=>{const n=document.createElement('div');n.className='told';n.textContent='Saved.';n.style.cssText='height:300px;margin-top:-150px';document.querySelector('#ws-content').prepend(n);scrollTo(0,0);n.style.marginTop=(innerHeight-150-n.getBoundingClientRect().top-150)+'px'}")
    if not phone.evaluate("()=>{const n=document.querySelector('#ws-content .told').getBoundingClientRect(),b=document.querySelector('#tabs').getBoundingClientRect();return n.top<b.top&&n.bottom>b.bottom}"): problems.append("the message is not where the bar is, so this shows nothing")
    note("a message over the bar",phone.evaluate(COVERED)); picture(phone,"safari-message"); phone.close()
    # Safari puts the cursor at the start of a box that was hidden for a moment.
    wide = fresh(viewport=dict(width=1440,height=900)); sign_in(wide,url); section(wide,"Apps","Finance"); wide.locator("#dock-open").click(); wide.keyboard.press("Control+k"); wide.keyboard.type("st")
    over = lambda:wide.evaluate("document.querySelector('#dock').matches(':modal')")
    if over(): problems.append("the panel lies over the app before the window shrinks")
    wide.set_viewport_size(dict(width=1000,height=800))
    if not comes(over,True): problems.append("the panel never came over the app, so typing shows nothing")
    wide.keyboard.type("a")
    if (typed := wide.locator("#find-text").input_value())!="sta": problems.append(f"the search turned round what was typed: {typed}")
    note("page errors",errors)
if problems: print("\n".join(problems[:60])); sys.exit(f"{len(problems)} problems in Safari's engine")
print(f"{seen} screens at iPhone size hold in WebKit on Linux. That is not a real iPhone")
