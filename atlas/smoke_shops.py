"""SHOP-01 in Chromium: shops, one list with Food's, prices typed and pasted, undo and signing out. Every shop and price is made up."""
import json, sys, tempfile, urllib.request
from datetime import date, timedelta
from browser_case import LISTS, TOKEN, browser, comes, looks, picture, section, server, sideways, sign_in, sign_out

problems = []
def expect(ok,what): problems.append(what) if not ok else None
SMALL = "[...document.querySelectorAll('#shopping :is(button,input,select,textarea,summary,a)')].filter(n=>n.checkVisibility()&&(n.type==='checkbox'?n.parentElement:n).getBoundingClientRect().height<44).map(n=>n.textContent||n.type)"
NAMELESS = "[...document.querySelectorAll('#shopping :is(input,select,textarea)')].filter(n=>!n.labels.length||!n.labels[0].textContent.trim()).length"
CUT = "[...document.querySelectorAll('#shopping *')].filter(n=>n.checkVisibility()&&!n.closest('.buyline')&&n.scrollWidth>n.clientWidth+1&&!['inline','list-item'].includes(getComputedStyle(n).display)&&!['INPUT','SELECT','svg'].includes(n.tagName)).map(n=>n.textContent.slice(0,40))"
SAME = "(()=>{const all=[...document.querySelectorAll('#shopping button')].filter(n=>n.checkVisibility()).map(n=>n.ariaLabel||n.textContent);return all.filter((n,i)=>all.indexOf(n)!==i)})()"
YESTERDAY = date.today()-timedelta(days=1)
SLIP = f"Sample Depot order\n{YESTERDAY:%m/%d/%Y}\nGIZMO CABLE 6FT 7.99\nSPARE BULB WITH A VERY LONG MADE UP PRODUCT NAME 3.00\nSUBTOTAL 10.99\nTOTAL 10.99"

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    def call(path,body=None):
        with urllib.request.urlopen(urllib.request.Request(url+"/v1/"+path,body and json.dumps(body).encode(),{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"}),timeout=10) as a: return json.load(a)
    now = lambda:call("shops?today="+date.today().isoformat())
    context = b.new_context(viewport=dict(width=390,height=844)); page = context.new_page(); errors,asked = [],[]; page.on("pageerror",lambda e:errors.append(str(e))); page.on("request",lambda r:asked.append(r.url))
    app = page.locator("#shopping"); button = lambda name:app.get_by_role("button",name=name,exact=True); view = lambda name:app.locator(".apptabs").get_by_text(name,exact=True).click()
    field = lambda name:app.get_by_label(name,exact=True).locator("visible=true")
    told = lambda:app.locator(".told").inner_text()
    def says(text,what): app.locator(".told").get_by_text(text).wait_for()
    def shot(name):
        for width,theme in looks(page,(320,390,768,1440)):
            expect(not sideways(page),f"{name} {width} {theme} scrolls sideways")
            for what,js in (("under 44 px",SMALL),("without a name",NAMELESS),("cut off",CUT),("lists","("+LISTS+")()")): expect(not (bad := page.evaluate(js)),f"{name} {width} {theme}, {what}: {bad}")
            picture(page,f"shopping-{name}-{width}-{theme}")
        expect(not (twice := page.evaluate(SAME)),f"{name}: buttons with one name: {twice}"); page.set_viewport_size(dict(width=390,height=844))
    sign_in(page,url); page.set_default_timeout(8000); section(page,"Apps","Shopping")
    button("Read again").wait_for(state="hidden"); app.get_by_text("Nothing to buy").wait_for(); shot("empty")
    # SHOP-1: a shop with its search.
    view("Shops"); button("Add a shop").click(); field("Name").fill("Sample Depot"); field("Good for (optional)").fill("Made-up tools and cables")
    field("Link, starting https:// (optional)").fill("https://shop.example.com/"); field("Search link: search the shop for zzz and paste the address (optional)").fill("https://shop.example.com/find?q=zzz"); button("Save shop").click(); says("Saved Sample Depot","the shop is not saved")
    button("Add a shop").click(); field("Name").fill("Example Market"); app.get_by_label("Kind").locator("visible=true").select_option("local"); button("Save shop").click(); says("Saved Example Market","the second shop")
    shot("shops")
    # SHOP-2: one thing of one's own and one food, on one list.
    view("List"); field("What").fill("USB cable"); app.get_by_label("Buy at").locator("visible=true").select_option(label="Sample Depot"); button("Add").click(); button("Got it: USB cable").wait_for()
    field("What").fill("milk"); app.get_by_label("Buy at").locator("visible=true").select_option(label="Example Market"); button("Add").click(); button("Got it: Milk").wait_for()
    expect([f["id"] for f in now()["food"]]==["milk"] and [i["name"] for i in now()["items"]]==["USB cable"],"a food is not on Food's list, once")
    # SHOP-3: the link opens in the browser, names its host, and nothing asks the shop.
    app.get_by_text("Find or change",exact=True).first.wait_for(); app.locator('summary[aria-label="Find or change: USB cable"]').click(); link = app.get_by_role("link",name="Find at Sample Depot (shop.example.com)")
    expect(link.get_attribute("href")=="https://shop.example.com/find?q=USB%20cable" and link.get_attribute("rel")=="noopener noreferrer" and link.get_attribute("target")=="_blank","the search link: "+str(link.get_attribute("href")))
    # SHOP-4: a price typed says where and when.
    button("Add a price: USB cable").click(); field("Price, $").fill("6.50"); button("Save price").click(); says("The price of USB cable is kept","the price")
    view("List"); app.get_by_text("Paid $6.50 at Sample Depot").wait_for(); shot("list")
    # SHOP-5: pasted text gives rows, and only Save keeps them.
    view("Prices"); button("Paste a receipt or order").click(); field("Text of the receipt or confirmation").fill(SLIP); button("Read it").click(); app.get_by_text("2 rows read").wait_for()
    expect(len(now()["things"])==1,"reading kept something"); field("Price of one, row 2").fill("2.50"); shot("paste"); button("Save prices").click(); says("Kept 2 prices","the pasted rows"); expect(len(now()["things"])==3,"the rows are not kept")
    shot("prices")
    # Ticking, and taking it back.
    view("List"); button("Got it: Milk").click(); says("Milk is in the kitchen","a tick says nothing"); expect(not now()["food"],"not ticked in Food")
    app.locator(".buyline button").click(); button("Got it: Milk").wait_for(); expect([f["id"] for f in now()["food"]]==["milk"],"undo does not bring the food back")
    button("Got it: USB cable").click(); says("USB cable is off your list","a tick says nothing"); app.locator(".buyline button").click(); button("Got it: USB cable").wait_for()
    # A lost answer to an undo does not take back a second change, and a change made elsewhere shows.
    gone = []
    def once(r): gone.append(1); (r.fetch(),r.abort()) if len(gone)==1 else r.continue_()
    page.route("**/v1/shops/undo",once); seq = now()["undo"]["seq"]; page.evaluate("tellBuy('')"); app.locator(".buyline button").click(); says("Undone","a lost undo is not settled"); expect(len(gone)==1 and now()["undo"]["seq"]<seq,"a lost undo is not one undo"); page.unroute("**/v1/shops/undo")
    call("shops/items",dict(today=date.today().isoformat(),id="elsewhere",name="Added on another screen",request_id="e")); button("Got it: Added on another screen").wait_for()
    view("Settings"); app.get_by_text("What the figures mean").wait_for()
    # Food leads here, and this app to nothing outside.
    section(page,"Apps","Food"); food = page.locator("#food"); food.get_by_role("button",name="Fill my kitchen").wait_for(); food.locator(".apptabs").get_by_text("Shopping",exact=True).click(); food.get_by_role("button",name="Whole list in Shopping").click(); button("Got it: USB cable").wait_for()
    expect(all(a.startswith((url,"data:")) for a in asked),f"the page asked outside: {[a for a in asked if not a.startswith((url,'data:'))]}")
    # A read that fails says so.
    page.route("**/v1/shops?*",lambda r:r.fulfill(status=500,json=dict(detail="No room"))); view("List"); app.get_by_text("this may be old").wait_for(); page.unroute("**/v1/shops?*")
    page.click("#state-open"); sign_out(page); expect(page.evaluate("!buyBox.children.length&&!buy.data"),"the list stays after signing out")
    expect(not errors,f"page errors: {errors}")
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("Shops, one list with Food's, prices and undo work from 320 to 1440 px")
