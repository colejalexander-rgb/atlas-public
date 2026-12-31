"""INCOME-02 in Chromium: set the usual costs, check an item, look it up, lose the connection, and read the verdict. Every item is made up."""
import json, os, re, sys, tempfile, urllib.request
from contextlib import contextmanager
from playwright.sync_api import sync_playwright
from browser_case import TOKEN, caught, comes, looks, picture, section, server, sideways, sign_in

def test_page(page): section(page,"Apps","Income experiments"); page.locator("#income>.tabs").get_by_text("Retail arbitrage",exact=True).click()

problems = []
def expect(ok,what): problems.append(what) if not ok else None
SMALL = """[...document.querySelectorAll('#apps button,#resale button,#resale input,#resale select,#resale summary,#resale a')].filter(n=>n.offsetParent&&n.getBoundingClientRect().height<44).map(n=>n.textContent||n.said)"""
NAMELESS = "[...document.querySelectorAll('#resale input,#resale select')].filter(n=>n.offsetParent&&!n.labels.length).length"
USUAL = dict(Sales_tax="7",Shipping="8.00",Packaging="1.00",Travel="0.70",Return_allowance="2.00",Handling="20")
SOLD_AT = "https://www.ebay.com/**"
LONG = "Made-up board game with a very long name that a shop might print on its shelf label, anniversary edition"

def call(url,path,token=TOKEN,**body):
    r = urllib.request.Request(url+"/v1/"+path,json.dumps(body).encode() if body else None,{"Authorization":"Bearer "+token,"Content-Type":"application/json"})
    with urllib.request.urlopen(r,timeout=10) as a: return json.load(a)
def held(url): return call(url,"resale?today=2026-12-30")
@contextmanager
def browser():
    """As browser_case's, and no name of eBay leads anywhere: a browser may connect ahead of a press, past any route."""
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH","/usr/bin/chromium"),args=["--no-sandbox","--no-proxy-server","--host-resolver-rules=MAP *.ebay.com 127.0.0.1:9"])
        try: yield b
        finally: b.close()

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    context = b.new_context(viewport=dict(width=390,height=844)); errors,asked = [],[]
    context.route(SOLD_AT,lambda r:r.fulfill(status=200,content_type="text/html",body="<!doctype html><link rel=icon href=data:,><title>Sold items</title>"))
    page = context.new_page(); page.on("pageerror",lambda e:errors.append(str(e))); page.on("request",lambda r:asked.append(r.url)); page.clock.install(); sign_in(page,url)
    box = page.locator("#resale"); text = lambda:box.inner_text(); said = lambda t:box.get_by_text(t,exact=False).first.wait_for()
    field = lambda name:box.get_by_label(name,exact=False).locator("visible=true").first
    answered = lambda t:box.locator(".answer").get_by_text(t,exact=False).first.wait_for()      # rows below say the same words
    fill = lambda **f:[field(k.replace("_"," ")).fill(v) for k,v in f.items()]
    press = lambda name:box.get_by_role("button",name=name,exact=True).click()
    tag = lambda:page.locator("header .tag").inner_text()
    def every(name):
        size = page.viewport_size
        for width,theme in looks(page,(320,390,768,1440)):
            expect(not sideways(page),f"RESALE-8 {name} {width} {theme} scrolls sideways"); expect(not page.evaluate(SMALL),f"RESALE-8 {name} {width}: too small {page.evaluate(SMALL)}")
            if width in (390,1440): picture(page,f"resale-{name}-{width}-{theme}")
        expect(not page.evaluate(NAMELESS),f"RESALE-8 {name}: a field without a label"); page.set_viewport_size(size)

    # Nothing yet, and no usual cost is assumed.
    test_page(page); said("No items yet")
    expect("0 of 20 items, 0 passed, 0 of 300 minutes" in text() and "Keep going" in text(),"RESALE-6 an empty test: "+text())
    expect(tag()=="Sandbox · Sample data","nothing of the owner's is here yet: "+tag()); every("empty")
    # The usual costs stand with this app's other choices, under Settings.
    view = lambda name:page.locator("#income>.tabs").get_by_text(name,exact=True).click(); view("Settings"); here = page.locator("#income"); costs = lambda name:here.get_by_label(name.replace("_"," "),exact=False).locator("visible=true").first
    here.get_by_text("Usual costs: 6 not set yet",exact=True).wait_for()
    [costs(k).fill(v) for k,v in USUAL.items()]; here.get_by_role("button",name="Save usual costs",exact=True).click(); here.get_by_text("Usual costs saved.").wait_for(); every("settings"); view("Retail arbitrage"); expect(page.evaluate("RESALE_COSTS.every(([k])=>resale.data.usual[k])"),"RESALE-2 the usual costs stay unset")

    # RESALE-3. The button opens the sold items for the typed words, and only the owner's press does.
    press("Check an item"); look = box.locator(".look")
    expect(page.evaluate("document.activeElement.said")=="Item" and look.get_attribute("href") is None,"a new form: the name is not in focus, or there is a link without words")
    look.click(); said("Type the item first.")
    fill(Item="Made-up game & more"); field("Item").press("Enter"); expect(page.evaluate("document.activeElement.tagName")=="SELECT" and not held(url)["items"],"the return key saves a half filled item")
    field("Condition").select_option("New"); fill(Shop="Sample shop",Price_in_the_shop="20.00")
    expect(look.get_attribute("href")=="https://www.ebay.com/sch/i.html?_nkw=Made-up%20game%20%26%20more&LH_Sold=1&LH_Complete=1","RESALE-3 the link: "+str(look.get_attribute("href")))
    expect(not any("ebay" in u for u in asked) and len(context.pages)==1,"RESALE-3 something was asked before the press")
    sent = []; context.on("request",lambda r:sent.append(r) if "ebay" in r.url else None)
    def pressed():
        with context.expect_page() as opened: look.click()
        opened.value.wait_for_load_state(); return opened.value
    tab = pressed(); expect(sent and "referer" not in sent[0].headers and tab.evaluate("window.opener")is None,"RESALE-3 the new tab learns where it came from"); tab.close()
    # RESALE-7. The press also keeps the item, so a reload of Atlas while the lookup is open loses nothing.
    said("Close, keep in the list"); comes(lambda:len(held(url)["items"]),1); kept = held(url)["items"]; expect([(i["name"],i["price"],i["finished"]) for i in kept]==[("Made-up game & more","20.00",False)],f"RESALE-7 the press did not keep the item: {kept}")
    # RESALE-5. The minutes run while the form is open.
    page.clock.fast_forward("03:30"); expect(comes(lambda:field("Lookup minutes").input_value(),"4")=="4","RESALE-5 the clock: "+field("Lookup minutes").input_value())
    fill(Low_sold_price="55.00",Sold_in_14_days="3"); expect(box.locator("form").first.get_by_label("Shipping, $",exact=True).input_value()=="8.00","RESALE-2 the usual cost is not filled in")
    press("Save item"); said("Worth it: $13.42 left")
    expect("If it sells for 15% less\n$6.38 left" in text() and "Counts as item 1 of 20." in text() and "1 of 20 items, 1 passed, 4 of 300 minutes" in text(),"RESALE-4 the answer: "+text())
    expect(page.evaluate("document.activeElement.classList.contains('answer')"),"RESALE-4 the answer is not in focus"); expect(tag().endswith("except Income experiments"),"the header calls the owner's items sample data: "+tag())
    every("worth")

    # A cost that differs for this one, and a no with its reasons.
    press("Check an item"); fill(Item=LONG,Price_in_the_shop="29.00"); field("Condition").select_option("Open box"); fill(Shop="Sample shop",Low_sold_price="55.00",Sold_in_14_days="3")
    box.locator("summary",has_text="Costs for this item").click(); expect(field("Travel").input_value()=="0.70","RESALE-2 a new item does not start with the usual costs"); fill(Lookup_minutes="2"); page.clock.fast_forward("05:00")
    expect(field("Lookup minutes").input_value()=="2","RESALE-5 corrected minutes are overwritten"); every("form"); press("Save item"); said("No: only $3.79 left")
    expect("At least $10.00 has to be left." in text() and "you lose $3.25." in text(),"RESALE-4 the reasons: "+text()); every("no")
    press("Check an item"); fill(Item="Made-up lamp",Price_in_the_shop="10"); press("Save item"); said("Not finished")
    expect("Low sold price is empty" in text() and "Condition is empty." in text() and "2 of 20 items" in text(),"RESALE-4 what is missing: "+text()); every("unfinished")

    # RESALE-7. A save that does not arrive keeps what was typed. Another app and back keeps it too.
    press("Check an item"); fill(Item="Made-up toaster",Shop="Sample shop",Price_in_the_shop="12.00",Low_sold_price="45.00",Sold_in_14_days="5"); field("Condition").select_option("Used")
    minutes,bodies = field("Lookup minutes").input_value(),[]
    page.route("**/v1/resale/items?*",lambda r:(bodies.append(r.request.post_data_json),r.abort())); press("Save item"); said("Try again: it cannot be added twice")
    page.clock.fast_forward("04:00"); press("Try again"); caught(page,bodies,2); page.unroute("**/v1/resale/items?*")
    expect([x["lookup"] for x in bodies]==[minutes,minutes],f"RESALE-7 a second try sends other minutes: {minutes} {[x['lookup'] for x in bodies]}")
    hung = []; page.route("**/v1/resale/items?*",lambda r:hung.append(r)); said("Try again: it cannot be added twice"); press("Try again"); said("Working"); page.clock.fast_forward("00:21"); said("Try again: it cannot be added twice")
    expect(not field("Item").evaluate("n=>n.readOnly"),"a save that hangs blocks the form"); [r.abort() for r in hung]; page.unroute("**/v1/resale/items?*")
    box.get_by_role("button",name="Change Made-up lamp").click(); said("Save this item or close it first.")
    section(page,"Apps","Finance"); test_page(page); expect(field("Low sold price").input_value()=="45.00" and field("Item").input_value()=="Made-up toaster","RESALE-7 what was typed is gone")
    # This time it arrives and the answer is lost. Then a figure is corrected before trying again.
    def lose(r): r.fetch(); r.abort()
    page.route("**/v1/resale/items?*",lose); press("Try again"); said("cannot be added twice"); page.wait_for_timeout(200); page.unroute("**/v1/resale/items?*")
    fill(Sold_in_14_days="6"); press("Try again"); answered("Worth it: $13.45 left")
    toasters = [i for i in held(url)["items"] if i["name"]=="Made-up toaster"]; expect([i["sold"] for i in toasters]==["6"],f"RESALE-7 sent again: {toasters}")

    # RESALE-4. The save's own answer is all it needs: no second read has to get through.
    page.route("**/v1/resale?*",lambda r:r.abort()); press("Check an item"); fill(Item="Made-up kettle",Price_in_the_shop=".70",Low_sold_price="45.",Sold_in_14_days="3"); field("Condition").select_option("New"); fill(Shop="Sample shop"); press("Save item"); answered("Worth it:")
    kettle = next(i for i in held(url)["items"] if i["name"]=="Made-up kettle"); expect((kettle["price"],kettle["sold_price"])==("0.70","45"),f"a figure typed as .70 or 45.: {kettle}"); page.unroute("**/v1/resale?*")

    # RESALE-5. Taken out, it still counts. A change puts a typing mistake right.
    box.get_by_role("button",name="Take out Made-up game & more").click(); said("It still counts in the test.")
    expect("Taken out. It still counts as item 1 of 20." in text(),"RESALE-5 taken out: "+text()); box.get_by_role("button",name="Put back Made-up game & more").click(); said("Put back Made-up game")
    box.get_by_role("button",name="Change Made-up lamp").click(); expect(field("Price in the shop").input_value()=="10" and "Change Made-up lamp" in text(),"the change form")
    field("Condition").select_option("New"); fill(Shop="Sample shop",Low_sold_price="45",Sold_in_14_days="4"); press("Save change"); answered("Worth it: $15.59 left")
    # Changed somewhere else in between: nothing is lost, and saving again is the owner's choice.
    box.get_by_role("button",name="Change Made-up lamp").click(); lamp = next(i for i in held(url)["items"] if i["name"]=="Made-up lamp")
    keys = ("name","condition","place","price","sold_price","sold","tax","shipping","packaging","travel","returns","handling","lookup")
    call(url,"resale/items/"+lamp["id"],request_id="elsewhere",revision=lamp["revision"],**dict({k:lamp[k] for k in keys},price="11"))
    fill(Sold_in_14_days="9"); press("Save change"); said("has changed since it was opened"); expect(field("Sold in 14 days").input_value()=="9","a refused change loses what was typed")
    press("Save change"); answered("Worth it:"); comes(lambda:box.get_by_role("button",name="Save change").is_visible(),False); expect(next((i["price"],i["sold"]) for i in held(url)["items"] if i["name"]=="Made-up lamp")==("10","9"),"the second save did not replace it")
    press("Check an item"); fill(Item="Never saved"); page.clock.fast_forward("45:00"); press("Save item"); said("The clock counted 4"); expect("Never saved" not in [i["name"] for i in held(url)["items"]],"an hour on the clock is saved without a word")
    press("Clear and close"); expect("Never saved" not in text() and not box.get_by_role("button",name="Save item").is_visible(),"closing keeps the form")

    # RESALE-6. Twenty items, and who decides.
    good = dict(condition="New",place="Sample shop",price="20.00",sold_price="55.00",sold="3",tax="7",shipping="8",packaging="1",travel="0.7",returns="2",handling="20",lookup="1")
    for n in range(15): call(url,"resale/items",request_id=f"m{n}",id=f"m{n}",day="2026-12-30",name=f"Made-up item {n}",**dict(good,sold="3" if n<1 else "0"))
    page.evaluate("loadResale()"); said("20 of 20 items"); expect("Promising: every rule is met. Only you decide to buy anything." in text(),"RESALE-6 the verdict: "+text())
    expect(not box.get_by_role("button",name=re.compile("buy",re.I)).count(),"there is a button to buy"); every("verdict")
    box.locator("summary",has_text="Figures").first.click(); every("figures")

    # A read that fails says so, and what is shown is called old.
    page.route("**/v1/resale?**",lambda r:r.abort()); page.evaluate("loadResale()"); said("this may be old"); page.unroute("**/v1/resale?**")
    # Signing out clears it, and no other sign-in is offered it or asks for it.
    page.click("#disconnect"); expect(page.evaluate("[resale.data,resaleBox.children.length]")==[None,0] and "Made-up" not in page.evaluate("document.querySelector('main').textContent"),"signing out leaves records")
    phone = call(url,"identities",request_id="p",name="phone",scopes=["read"])["token"]
    asked.clear(); sign_in(page,url,phone); section(page,"Apps"); page.locator("#apps").wait_for(state="attached")
    expect("Income experiments" not in page.locator("#apps").text_content() and not any("/v1/resale" in u for u in asked),"another sign-in is offered the experiments")
    expect(not errors,str(errors))

# RESALE-7. An iPhone may reload Atlas while the lookup is open. The press on the link keeps the item.
with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    context = b.new_context(viewport=dict(width=390,height=844)); errors = []
    context.route(SOLD_AT,lambda r:r.fulfill(status=200,content_type="text/html",body="<!doctype html><link rel=icon href=data:,><title>Sold items</title>"))
    page = context.new_page(); page.on("pageerror",lambda e:errors.append(str(e))); page.clock.install(); sign_in(page,url)
    box = page.locator("#resale"); said = lambda t:box.get_by_text(t,exact=False).first.wait_for()
    form = box.locator("form").first; field = lambda name:form.get_by_label(name,exact=False)
    test_page(page); box.get_by_role("button",name="Check an item").click()
    field("Item").fill("Made-up clock"); field("Condition").select_option("Used"); form.get_by_label("Shop",exact=True).fill("Sample shop"); field("Price in the shop").fill("15.00")
    with context.expect_page() as opened: box.locator(".look").click()
    opened.value.close(); said("Close, keep in the list"); comes(lambda:len(held(url)["items"]),1)
    page.clock.fast_forward("06:00")
    page.reload(); sign_in(page,url); test_page(page); said("Not finished")
    kept = held(url)["items"]; expect([(i["name"],i["price"],i["place"],i["finished"]) for i in kept]==[("Made-up clock","15.00","Sample shop",False)],f"RESALE-7 the press did not keep the item: {kept}")
    box.get_by_role("button",name="Change Made-up clock").click(); expect(field("Price in the shop").input_value()=="15.00","RESALE-7 the kept item lost its price")
    # RESALE-5. The minutes go on from when the lookup began, through the reload.
    expect(comes(lambda:field("Lookup minutes").input_value() in ("7","8"),True),"RESALE-5 the reload lost the lookup minutes: "+field("Lookup minutes").input_value())
    page.clock.fast_forward("02:00"); expect(comes(lambda:field("Lookup minutes").input_value() in ("9","10"),True),"RESALE-5 the clock stands still on Change: "+field("Lookup minutes").input_value())
    box.get_by_role("button",name="Clear and close").click()
    # Closing after the press says that the item stays in the list.
    box.get_by_role("button",name="Check an item").click(); field("Item").fill("Made-up fan")
    with context.expect_page() as opened: box.locator(".look").click()
    opened.value.close(); comes(lambda:len(held(url)["items"]),2); box.get_by_role("button",name="Close, keep in the list").click(); said("Made-up fan is kept in the list as not finished.")
    # Empty minutes are never turned into a number by opening the item again.
    box.get_by_role("button",name="Check an item").click(); field("Item").fill("Made-up rug"); field("Lookup minutes").fill(""); box.get_by_role("button",name="Save item").click(); said("Lookup minutes is empty")
    box.get_by_role("button",name="Change Made-up rug").click(); page.clock.fast_forward("03:00"); expect(field("Lookup minutes").input_value()=="","empty minutes became "+field("Lookup minutes").input_value())
    box.get_by_role("button",name="Clear and close").click()
    # Hours on an open form are not sent with the press on the link.
    box.get_by_role("button",name="Check an item").click(); field("Item").fill("Made-up tent"); page.clock.fast_forward("06:00:00")
    with context.expect_page() as opened: box.locator(".look").click()
    opened.value.close(); comes(lambda:len(held(url)["items"]),4)
    expect(next(i["lookup"] for i in held(url)["items"] if i["name"]=="Made-up tent")=="" and held(url)["verdict"]["lookup"]<60,f"hours were stored by the press: {held(url)['verdict']}")
    # A press that is not answered promises nothing, and one answered after closing still reaches the list.
    box.get_by_role("button",name="Close, keep in the list").click()
    context.route("**/v1/resale/items?*",lambda r:r.abort()); box.get_by_role("button",name="Check an item").click(); field("Item").fill("Made-up oar")
    with context.expect_page() as opened: box.locator(".look").click()
    opened.value.close(); box.get_by_role("button",name="Clear and close").click(); page.wait_for_timeout(500)
    expect("may take a moment" not in box.inner_text(),"a press that failed is said to be on its way"); context.unroute("**/v1/resale/items?*")
    late = []; context.route("**/v1/resale/items?*",lambda r:late.append(r)); box.get_by_role("button",name="Check an item").click(); field("Item").fill("Made-up kite")
    with context.expect_page() as opened: box.locator(".look").click()
    opened.value.close(); caught(page,late,1); box.get_by_role("button",name="Close, keep in the list").click(); said("Keeping it")
    expect(field("Item").input_value()=="Made-up kite","RESALE-7 closing did not wait for the press")
    late[0].continue_(); context.unroute("**/v1/resale/items?*"); said("Made-up kite is kept in the list as not finished.")
    # A press that fails after Close was pressed loses nothing that was typed, and says that it is not kept.
    late = []; context.route("**/v1/resale/items?*",lambda r:late.append(r)); box.get_by_role("button",name="Check an item").click(); field("Item").fill("Made-up drum"); field("Price in the shop").fill("3.00")
    with context.expect_page() as opened: box.locator(".look").click()
    opened.value.close(); caught(page,late,1); box.get_by_role("button",name="Close, keep in the list").click(); said("Keeping it")
    late[0].abort(); context.unroute("**/v1/resale/items?*"); said("may not be in the list")
    expect((field("Item").input_value(),field("Price in the shop").input_value())==("Made-up drum","3.00"),"RESALE-7 a failed press lost what was typed")
    box.get_by_role("button",name="Clear and close").click(); expect(comes(lambda:form.is_visible(),False) is False,"the second press does not close the form")
    expect(not errors,str(errors))
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("The retail arbitrage test passed at 4 widths, 2 themes, empty, worth it, no, not finished and with a verdict")
