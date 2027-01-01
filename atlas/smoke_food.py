"""FOOD-01 in Chromium: a kitchen of yes or no filled by tapping, a receipt read and saved, recipes from it, a price checked, the list, undo, a lost answer and signing out. All foods, shops and prices are made up."""
import json, os, sys, tempfile, urllib.request
from datetime import date, timedelta
from browser_case import LISTS, TOKEN, browser, caught, comes, looks, picture, section, server, sideways, sign_in, sign_out

problems = []
def expect(ok,what): problems.append(what) if not ok else None
SMALL = "[...document.querySelectorAll('#food :is(button,input,select,textarea,summary)')].filter(n=>n.checkVisibility()&&(n.type==='checkbox'?n.parentElement:n).getBoundingClientRect().height<44).map(n=>n.textContent||n.type)"
NAMELESS = "[...document.querySelectorAll('#food :is(input,select,textarea)')].filter(n=>!n.labels.length||!n.labels[0].textContent.trim()).length"
CUT = "[...document.querySelectorAll('#food *')].filter(n=>n.checkVisibility()&&!n.closest('.eatline')&&n.scrollWidth>n.clientWidth+1&&!['inline','list-item'].includes(getComputedStyle(n).display)&&!['INPUT','SELECT','svg'].includes(n.tagName)).map(n=>n.textContent.slice(0,40))"
SAME = "(()=>{const all=[...document.querySelectorAll('#food button')].filter(n=>n.checkVisibility()).map(n=>n.ariaLabel||n.textContent);return all.filter((n,i)=>all.indexOf(n)!==i)})()"
DAY = (date.today()-timedelta(days=1)).isoformat(); Y,M,D = DAY.split("-")
SLIP = f"EXAMPLE MARKET\n12 Sample Street\n{M}/{D}/{Y} 17:04\nLARGE EGGS 12CT 2.79\nGRND BEEF 80/20 1LB 5.49\nWHOLE MILK GAL 3.29\nBNLS WIDGETS 4.00\nSUBTOTAL 15.57\nTAX 0.00\nTOTAL 15.57\nVISA 15.57"
HAVE = ["Rice","Pasta","Bread","Butter","Cheddar or other block cheese","Black beans, canned","Tomato or pasta sauce"]

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    def call(path,token=TOKEN,**body):
        r = urllib.request.Request(url+"/v1/"+path,json.dumps(body).encode() if body else None,{"Authorization":"Bearer "+token,"Content-Type":"application/json"})
        with urllib.request.urlopen(r,timeout=10) as a: return json.load(a)
    now = lambda:call("food?today="+date.today().isoformat()); have = lambda name:next(f["have"] for f in now()["foods"] if f["name"]==name)
    context = b.new_context(viewport=dict(width=390,height=844),permissions=["clipboard-read","clipboard-write"]); page = context.new_page(); errors = []; page.on("pageerror",lambda e:errors.append(str(e)))
    food = page.locator("#food"); button = lambda name:food.get_by_role("button",name=name,exact=True); view = lambda name:food.locator(".apptabs").get_by_text(name,exact=True).click()
    told = lambda:food.locator(".told").inner_text(); says = lambda t,what:expect(t in (comes(told,t) if t==told() else (food.locator(".told").get_by_text(t).wait_for(),told())[1]),what+": "+told())
    def shot(name):
        for width,theme in looks(page,(320,390,768,1440)):
            expect(not sideways(page),f"{name} {width} {theme} scrolls sideways")
            for what,js in (("under 44 px",SMALL),("without a name",NAMELESS),("cut off",CUT),("lists","("+LISTS+")()")): expect(not (bad := page.evaluate(js)),f"{name} {width} {theme}, {what}: {bad}")
            picture(page,f"food-{name}-{width}-{theme}")
        expect(not (twice := page.evaluate(SAME)),f"{name}: buttons with one name: {twice}"); page.set_viewport_size(dict(width=390,height=844))
    sign_in(page,url); page.set_default_timeout(8000); section(page,"Apps","Food")
    # FOOD-1: the empty kitchen says what to do, and a tap puts a food in.
    button("Fill my kitchen").wait_for(); shot("empty"); button("Fill my kitchen").click()
    for name in HAVE: button("I have: "+name).click() if button("I have: "+name).is_visible() else (food.get_by_label("Find a food").fill(name),button("I have: "+name).click(),food.get_by_label("Find a food").fill(""))
    expect(comes(lambda:all(have(n) for n in HAVE),True),"foods tapped one after another are not all in the kitchen")
    food.get_by_label("Find a food").fill("Zorn"); button("Add “Zorn”").click(); food.get_by_label("Usual package").fill("2 lb"); button("Save food").click(); button("I have: Zorn").wait_for(); expect(comes(lambda:have("Zorn"),True),"a food of one's own is not there"); food.get_by_label("Find a food").fill("")
    # Quick taps while Atlas is slow: each stays as tapped, and a failure stays said while the ones behind it go through.
    held = []
    def slow(r): held.append(r)
    page.route("**/v1/food/have",slow); oats,tea = button("I have: Oats"),button("I have: Onions"); place = lambda:button("I have: Butter").evaluate("n=>[n.offsetLeft,n.offsetTop,n.offsetWidth]"); before = place()
    oats.click(); tea.click(); expect(place()==before,"a press moves the other foods"); caught(page,held,1); held[0].continue_(); page.wait_for_timeout(400); expect(tea.get_attribute("aria-pressed")=="true","an answer takes back a tap that still waits")
    caught(page,held,2); tea.click(); held[1].continue_(); caught(page,held,3); held[2].continue_(); expect(comes(lambda:have("Oats") and not have("Onions"),True),"quick taps are not what was tapped last")
    held.clear(); oats.click(); tea.click(); caught(page,held,1); held[0].fulfill(status=500,json=dict(detail="No room")); caught(page,held,2); held[1].continue_(); comes(lambda:have("Onions"),True); page.wait_for_timeout(300); expect("Oats was not saved" in told(),"a failure is hidden by the next press: "+told()); page.unroute("**/v1/food/have")
    # One press takes a food away and one brings it back, and the keyboard stays on it.
    rice = button("I have: Rice"); rice.focus(); page.keyboard.press("Enter"); says("Rice is gone","a press says nothing"); expect(not have("Rice"),"the press did nothing")
    expect(page.evaluate("document.activeElement.ariaLabel")=="I have: Rice","the keyboard lost its place after a press"); expect(button("I have: Rice").get_attribute("aria-pressed")=="false","the no does not show")
    # FOOD-9: the last change can be taken back. An answer that gets lost does not take back another one.
    gone = []
    def once(r): gone.append(r.request.post_data); (r.fetch(),r.abort()) if len(gone)==1 else r.continue_()
    page.route("**/v1/food/undo",once); seq = now()["undo"]["seq"]; page.evaluate("tellFood('')"); food.locator(".eatline button").click(); says("Undone: marked","a lost undo is not settled"); expect(have("Rice") and now()["undo"]["seq"]<seq and len(gone)==1,"a lost undo is not one undo"); page.unroute("**/v1/food/undo")
    shot("kitchen")
    # FOOD-3: a receipt as text. What is not known is asked, and the answer is kept. A lost answer does not save it twice.
    view("Shopping"); button("Add a receipt").click(); food.get_by_label("Text of the receipt").fill(SLIP); button("Read it").click(); rows = food.locator(".bought"); slip = food.locator("form",has=page.locator("h3",has_text="Add a receipt")); rows.nth(3).wait_for()
    expect(rows.count()==4,f"{rows.count()} rows were read, not 4"); expect("add up to the receipt" in slip.inner_text(),"whether the rows add up is not said"); expect(slip.get_by_label("Store (optional)").input_value().lower()=="example market","the store was not read"); expect(food.get_by_label("Day",exact=True).input_value()==DAY,"the day was not read")
    rows.nth(3).get_by_label("What it is").fill("Widgets"); button("Read it").click(); food.get_by_text("4 rows read").wait_for(); page.wait_for_timeout(200); expect(rows.nth(3).get_by_label("What it is").input_value()=="Widgets","reading again loses what was typed"); rows.nth(3).get_by_label("What it is").fill("")
    shot("receipt"); button("Save receipt").click(); food.get_by_text("type what it is, or tick Not food").wait_for(); expect(not now()["trips"],"an unnamed row was saved")
    rows.nth(3).get_by_label("Not food").check(); lost = []
    page.route("**/v1/food/trips",lambda r:(lost.append(r.request.post_data),r.fetch(),r.abort()) if not lost else (lost.append(r.request.post_data),r.continue_()))
    button("Save receipt").click(); slip.get_by_text("Atlas did not answer").wait_for(); button("Save receipt").click()
    says("3 foods came in","the receipt says nothing"); page.unroute("**/v1/food/trips"); expect(len(now()["trips"])==1,f"{len(now()['trips'])} receipts after a lost answer"); expect(len(set(lost))==1,"the second try was another receipt")
    # What is not food counts in the total of a receipt too, with the price as it was typed.
    button("Add a receipt").click(); button("Add a row").click(); rows.nth(0).get_by_label("What it is").fill("Eggs"); rows.nth(0).get_by_label("Price, $").fill("2.00"); button("Add a row").click(); rows.nth(1).get_by_label("Price, $").fill("1.50"); rows.nth(1).get_by_label("Not food").check()
    button("Save receipt").click(); says("1 food came in","a receipt by hand says nothing"); expect(now()["trips"][0]["cents"]==350,f"a receipt of 3.50 is kept as {now()['trips'][0]['cents']} cents"); food.locator(".eatline button").click(); says("Undone: added a receipt","undo of a receipt")
    # FOOD-4, 5 and 6: recipes from it, with the cost, and cooking one.
    view("Cook"); ready = food.locator(".host").filter(has=page.locator("h3",has_text="Ready to cook")); ready.locator(".dish").first.wait_for(); count = ready.locator(".dish").count(); expect(count>=2,f"only {count} recipes are ready")
    button("15 minutes or less").click(); button("No chopping").click(); expect(all("no chopping" in t and int(t.split(" min")[0].split("\n")[-1])<=15 for t in ready.locator(".dish").all_inner_texts()),"the choices let others through"); button("15 minutes or less").click(); button("No chopping").click()
    first = ready.locator(".dish").first; name = first.locator("summary b").inner_text(); first.locator("summary").click(); shot("cook"); expect(not button("Made this: "+name).count(),"cooking still asks for upkeep")
    other = next(r for r in now()["recipes"] if len(r["missing"])==1); line = food.locator(".dish").filter(has=page.locator("summary b",has_text=other["name"])).first; line.locator("summary").click(); button("Put what is missing on the list: "+other["name"]).click(); says("On your list","missing things say nothing"); expect(other["missing"][0] in now()["shopping"],"what is missing is not on the list")
    button("Hide: "+other["name"]).click(); says("is hidden","hiding says nothing")
    button("Add my own recipe").click()
    for label,text in (("Name","Zorn on toast"),("Minutes","5"),("Servings","1"),("Ingredients, one on a line, such as 1 lb ground beef","2 slices bread\n1 lb zorn"),("Steps, one on a line","Toast.\nTop.")): food.get_by_label(label,exact=True).fill(text)
    button("Save recipe").click(); says("Saved Zorn on toast","a recipe of one's own"); expect(any(r["name"]=="Zorn on toast" and r["own"] for r in now()["recipes"]),"the recipe is not kept")
    button("Copy my kitchen for an AI chat").click(); says("Copied","copying says nothing"); copied = page.evaluate("navigator.clipboard.readText()"); expect("Pasta" in copied and "$" not in copied and "Market" not in copied,"the copied text is wrong: "+copied)
    # FOOD-7 and 8: the list, a staple and a price.
    view("Shopping"); food.locator("summary",has_text="Staples").click(); button("Staple: Milk").click(); says("is a staple","a staple says nothing"); view("Kitchen"); button("I have: Milk").click(); comes(lambda:have("Milk"),False); view("Shopping"); button("Got it: Milk").wait_for(); expect("Cheapest at" in food.inner_text(),"the cheapest store is not said")
    price = food.locator("form",has=page.locator("h3",has_text="Check a price"))
    for cents in ("3.19","3.39","2.49"):
        button("Check a price in the shop").click(); price.get_by_label("Food",exact=True).fill("Milk"); price.get_by_label("Price, $",exact=True).fill(cents); price.get_by_label("Size, such as 16 oz").fill("1 gal"); price.get_by_label("Store (optional)").fill("Sample Foods"); button("Check").click(); food.get_by_text("Milk, $"+cents).wait_for()
    expect("Lowest price so far" in food.inner_text(),"a low price is not called that"); shot("shopping"); button("Got it: Milk").click(); says("in the kitchen","got it says nothing"); expect(comes(lambda:have("Milk"),True),"got it did nothing")
    food.locator("summary",has_text="Receipts (1)").click()
    view("Kitchen"); button("I have: Milk").wait_for(); shot("filled")
    view("Settings"); button("Show again: "+other["name"]).wait_for(); shot("settings"); button("Show again: "+other["name"]).click(); says("is back","showing again says nothing")
    # FOOD-10 and 11: an outage keeps what was read, and nothing stays after signing out. Another sign-in has no such app.
    page.route("**/v1/food?*",lambda r:r.abort()); view("Kitchen"); food.get_by_text("Not updated, so this may be old").wait_for(); expect(button("I have: Pasta").is_visible(),"an outage empties the kitchen"); page.unroute("**/v1/food?*"); button("Read again").click(); food.get_by_text("Not updated").wait_for(state="hidden")
    sign_out(page); expect("Zorn" not in page.content() and page.evaluate("foodBox.textContent+(eat.data||'')")=="","something of the kitchen stays after signing out")
    phone = call("identities",request_id="phone",name="phone",scopes=["read"])["token"]; sign_in(page,url,phone); section(page,"Apps"); expect(page.locator("#apps").get_by_text("Food",exact=True).count()==0,"another sign-in sees Food")
    problems += errors
for p in problems: print("PROBLEM",p)
sys.exit(1 if problems else print("Food: all good"))
