"""INCOME-06 in Chromium: write, start, record, change and end an experiment, and read the surplus auctions. Everything is made up, and no auction service is asked."""
import json, sqlite3, sys, tempfile, time, urllib.request
from contextlib import closing
from datetime import date, timedelta
from browser_case import TOKEN, browser, caught, comes, looks, picture, section, server, sideways, sign_in

problems = []
def expect(ok,what): problems.append(what) if not ok else None
SMALL = """[...document.querySelectorAll('#income button,#income input:not([type=checkbox]),#income select,#income textarea,#income summary,#income .look')].filter(n=>n.offsetParent&&n.getBoundingClientRect().height<44).map(n=>n.textContent||n.said)"""
NAMELESS = "[...document.querySelectorAll('#income input,#income select,#income textarea')].filter(n=>n.offsetParent&&!n.labels.length).length"
CUT = "[...document.querySelectorAll('#income *')].filter(n=>n.offsetParent&&n.getBoundingClientRect().right>innerWidth+1).map(n=>n.textContent.slice(0,40))"
TODAY = date.today(); on = lambda days:(TODAY+timedelta(days=days)).isoformat()
KEY = "MadeUpKey"+"0"*31
LONG = "Made-up forecasts of a thing with a very long name that somebody typed on a phone without any thought for the line"

def call(url,path,**body):
    r = urllib.request.Request(url+"/v1/"+path,json.dumps(body).encode() if body else None,{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    with urllib.request.urlopen(r,timeout=10) as a: return json.load(a)
def held(url): return {p["name"]:p for p in call(url,f"income?today={on(0)}")["experiments"]}

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    context = b.new_context(viewport=dict(width=390,height=844)); errors,asked = [],[]
    page = context.new_page(); page.on("pageerror",lambda e:errors.append(str(e))); page.on("request",lambda r:asked.append(r.url)); sign_in(page,url)
    box = page.locator("#income"); text = lambda:box.inner_text(); said = lambda t:box.get_by_text(t,exact=False).locator("visible=true").first.wait_for()
    field = lambda name:box.get_by_label(name,exact=False).locator("visible=true").first
    def fill(**f):
        for k,v in f.items(): field(k.replace("_"," ")).fill(v)
    press = lambda name:box.get_by_role("button",name=name,exact=True).click()
    view = lambda name:page.locator("#income>.tabs").get_by_text(name,exact=True).click()
    card = lambda name:box.locator(".plan",has_text=name).first
    word = lambda name:card(name).locator(".standing").inner_text()
    def opened(name):
        if card(name).get_attribute("open") is None: card(name).locator("summary").click()
    def every(name):
        size = page.viewport_size
        for width,theme in looks(page,(320,390,768,1440)):
            expect(not sideways(page) and not page.evaluate(CUT),f"EXP-8 {name} {width} {theme} is cut off: {page.evaluate(CUT)}"); expect(not page.evaluate(SMALL),f"EXP-8 {name} {width}: too small {page.evaluate(SMALL)}")
            if width in (390,1440): picture(page,f"income-{name}-{width}-{theme}")
        expect(not page.evaluate(NAMELESS),f"EXP-8 {name}: a field without a label"); page.set_viewport_size(size)

    # EXP-1 and EXP-2. One list, with retail arbitrage first, and the way into it.
    section(page,"Apps","Income experiments"); said("Retail arbitrage, on paper")
    expect(box.locator(".plan b").first.inner_text()=="Retail arbitrage, on paper" and word("Retail arbitrage")=="Awaiting evidence" and "0 of 20 records" in text(),"EXP-2 the first one: "+text())
    first = box.locator(".plan.tested"); seen = first.inner_text()
    expect("0 of 20 records" in seen and "ends " in seen and not first.get_by_text("Promising if").is_visible() and box.locator(".plan").first.get_attribute("class").endswith("tested"),"the tested one first: "+seen)
    press("Check an item: Retail arbitrage, on paper"); page.locator("#resale").get_by_label("Price in the shop, $").wait_for(); comes(lambda:page.evaluate("document.activeElement.parentElement.textContent"),"Item"); page.locator("#resale").get_by_role("button",name="Clear and close").click(); view("Experiments")
    expect("except" not in page.locator("header .tag").inner_text(),"nothing of the owner's is here yet"); opened("Retail arbitrage"); every("empty")
    press("Open the test: Retail arbitrage, on paper"); page.locator("#resale").get_by_text("No items yet",exact=False).wait_for(); expect(page.evaluate("document.activeElement.textContent")=="Retail arbitrage","the keyboard is not at the open view"); view("Experiments")

    # EXP-3. Saved unfinished, with what is missing. Then finished and started.
    press("New experiment"); expect(page.evaluate("document.activeElement.said")=="Name","the first field is not in focus"); press("Save experiment"); said("type a name first")
    fill(Name=LONG,Records_to_finish="x"); press("Save experiment"); said("enter a whole number"); fill(Records_to_finish="3"); press("Save experiment"); said("Missing before it can start")
    expect(word(LONG)=="Idea" and not card(LONG).get_by_role("button",name="Start").count() and "missing before it can start" in card(LONG).inner_text(),"EXP-3 an unfinished one: "+card(LONG).inner_text()); every("idea")
    press("Change: "+LONG); fill(Question="Are the made-up guesses right often enough?",Promising_if="2 of 3 are right.",Stop_if="2 are wrong.",Passes_needed="2",Your_minutes="60",End_date=on(20)); field("Your time").select_option("no"); every("form")
    # EXP-6. A save that does not arrive keeps the form, and a second try adds nothing twice. Another form does not replace it.
    page.route("**/v1/income/**",lambda r:r.abort()); press("Save experiment"); said("it cannot be added twice"); page.unroute("**/v1/income/**")
    press("End: "+LONG); said("Save this or close it first."); expect(field("Passes needed").input_value()=="2","EXP-6 another form took what was typed")
    def lose(r): r.fetch(); r.abort()
    page.route("**/v1/income/**",lose); press("Try again"); said("it cannot be added twice"); page.wait_for_timeout(200); page.unroute("**/v1/income/**"); press("Try again"); said("ready to start")
    expect(len([p for p in held(url).values() if p["own"]])==1 and held(url)[LONG]["revision"]==2,f"EXP-6 a second try counted twice: {held(url)[LONG]['revision']}")
    press("Park: "+LONG); said("is parked"); expect(word(LONG)=="Parked","EXP-3 parked"); press("Back to ideas: "+LONG); said("is an idea again")
    press("Start: "+LONG); said("has started"); comes(lambda:word(LONG),"Keep going"); expect("0 of 3 records · 0 passed · 0 of 60 minutes" in card(LONG).inner_text(),"EXP-2 the count: "+card(LONG).inner_text())
    expect(page.locator("header .tag").inner_text().endswith("except Income experiments"),"the header: "+page.locator("header .tag").inner_text())

    # EXP-4. Records, what each did, and a correction.
    press("Add a record: "+LONG); press("Save record"); said("fill this in first"); field("Result").select_option("yes"); fill(Source="Made-up source",Your_minutes="5",Note="A made-up note"); every("record"); press("Save record"); said("Keep going: 2 more to finish")
    said("A made-up note"); expect("1 of 3 records" in card(LONG).inner_text(),"EXP-4 the list: "+card(LONG).inner_text())
    press(f"Correct the record of {page.evaluate('d=>dayText(d)',on(0))}, Made-up source"); fill(Your_minutes="7"); press("Save record"); said("7 of 60 minutes"); expect(not box.get_by_role("button",name="Save record").is_visible(),"the form stays open")
    # EXP-6. Changed elsewhere in between: told, and saving again is the owner's choice.
    press("Change: "+LONG); now = held(url)[LONG]; call(url,f"income/{now['id']}?today={on(0)}",request_id="else",revision=now["revision"],needs_owner=False,**{k:now[k] for k in ("name","question","continue_if","stop_if")},next_step="Typed elsewhere",**now["limits"])
    fill(Next_step="Look again"); press("Save experiment"); said("changed since the form was opened"); expect(field("Next step").input_value()=="Look again","EXP-6 what was typed is gone"); press("Save experiment"); said("Saved."); comes(lambda:held(url)[LONG]["next_step"],"Look again")
    expect(held(url)[LONG]["next_step"]=="Look again","EXP-6 the second save did not replace it")
    # EXP-3. A rule with records needs a new round. The old records stay and do not count.
    press("Change: "+LONG); fill(Records_to_finish="4"); press("Save experiment"); said("Start a new round to do that"); field("Start a new round").check(); press("Save experiment"); said("0 of 4 records")
    said("From an earlier round, so it does not count."); press(f"Correct the record of {page.evaluate('d=>dayText(d)',on(0))}, Made-up source"); expect(field("Really paid").is_visible() and not box.locator("form").get_by_label("Source").locator("visible=true").count(),"EXP-4 only what was paid can be corrected"); press("Clear and close")
    # A verdict, and the end with its sentence.
    for n in range(3): call(url,f"income/{now['id']}/records?today={on(0)}",request_id=f"r{n}",id=f"r{n}",day=on(0),source="Made-up source",passed=False,minutes=1)
    page.evaluate("loadPlans()"); comes(lambda:word(LONG),"Stop"); expect(word(LONG)=="Stop" and "can no longer be reached" in card(LONG).inner_text() and not card(LONG).get_by_role("button",name="Add a record").count(),"EXP-2 the verdict: "+card(LONG).inner_text()); every("stop")
    press("End: "+LONG); press("End experiment"); said("Say in a sentence"); fill(What_came_of_it="The made-up guesses were wrong."); press("End experiment"); said("Ended. It is kept")
    expect(LONG in box.locator(".plan").last.inner_text() and word(LONG)=="Ended" and "The made-up guesses were wrong." in card(LONG).inner_text() and not card(LONG).get_by_role("button").count(),"EXP-3 the end: "+card(LONG).inner_text())
    # A read that fails says so, and what is shown is called old.
    page.route("**/v1/income?**",lambda r:r.abort()); page.evaluate("loadPlans()"); said("this may be old"); expect(LONG in text(),"EXP-6 a failed read empties the list"); page.unroute("**/v1/income?**"); press("Read again"); comes(lambda:"may be old" in text(),False)

    # The order, with several at different stages. What has ended still shows its count.
    TWO = "Second made-up one"; two = call(url,"income",request_id="two",id="two",name=TWO,question="Is it so?",continue_if="Yes.",stop_if="No.",next_step="",needs_owner=False,records=10,passes=1,minutes=90,hourly_dollars=5,end_date=on(9))
    call(url,"income",request_id="tri",id="tri",name="Third made-up one",question="",continue_if="",stop_if="",next_step="",needs_owner=True,records=None,passes=None,minutes=None,hourly_dollars=None,end_date=None)
    call(url,f"income/two/stage?today={on(0)}",request_id="go",revision=1,stage="paper"); page.evaluate("loadPlans()"); box.locator(".plan",has_text=TWO).wait_for()
    expect([n.split(" ")[0] for n in box.locator(".plan .standing").all_inner_texts()]==["Awaiting","Keep","Idea","Waiting","Parked","Ended"],"EXP-2 the order: "+str(box.locator(".plan .standing").all_inner_texts()))
    expect("3 of 4 records · 0 passed · 3 of 60 minutes" in card(LONG).inner_text() and "Stop: 2 passes can no longer be reached" in card(LONG).inner_text(),"EXP-2 the ended one: "+card(LONG).inner_text())
    # EXP-6. While a save is on its way nothing can be typed. While the list is read again the form can be opened anew, and keeps the keyboard.
    opened(TWO); focused = lambda:page.evaluate("document.activeElement.said||document.activeElement.ariaLabel||document.activeElement.textContent"); held_back = []
    press("Add a record: "+TWO); field("Result").select_option("yes"); fill(Source="A made-up shop",Left_after="12.50",Your_minutes="30",Note="one")
    page.route("**/v1/income/two/records?**",lambda r:held_back.append(r)); field("Note").press("End"); box.get_by_role("button",name="Save record",exact=True).evaluate("b=>b.click()"); caught(page,held_back,1); page.keyboard.type(" two"); expect(field("Note").input_value()=="one","EXP-6 typed into a form that is being saved")
    page.route("**/v1/income/two/records",lambda r:held_back.append(r)); held_back.pop().continue_(); caught(page,held_back,1)
    press("Add a record: "+TWO); field("Note").fill("next"); [r.continue_() for r in held_back]; held_back.clear(); page.unroute("**/v1/income/two/records"); page.unroute("**/v1/income/two/records?**"); said("1 passed"); page.wait_for_timeout(200)
    expect(focused()=="Note" and field("Note").is_editable(),"EXP-6 a form opened during the read lost the keyboard or is locked: "+focused()); expect("so far $25.00" in card(TWO).inner_text(),"EXP-4 the money: "+card(TWO).inner_text())
    # A save whose list cannot be read again names no verdict.
    field("Result").select_option("yes"); fill(Source="A made-up shop",Left_after="0",Your_minutes="5"); page.route("**/v1/income?**",lambda r:r.abort()); press("Save record"); said("Saved. The list could not be read again yet."); page.unroute("**/v1/income?**"); press("Read again"); said("2 of 10 records")
    # EXP-8. By keyboard: a correction opened and closed leaves the keyboard on its own button, though two are named alike.
    again = box.get_by_role("button",name="Correct the record of").nth(1); again.focus(); page.keyboard.press("Enter"); expect(focused()=="Source","EXP-8 the correction: "+focused()); box.get_by_role("button",name="Clear and close",exact=True).focus(); page.keyboard.press("Enter"); page.wait_for_timeout(400)
    expect(page.evaluate("[...document.querySelectorAll('#plans .item button')].indexOf(document.activeElement)")==1,"EXP-8 the keyboard's place is lost: "+focused())
    # A correction made elsewhere in between, then what was paid.
    again.click(); fill(Note="mine"); row = [x for x in call(url,"income/two/records")["records"]][1]; call(url,f"income/two/records/{row['id']}?today={on(0)}",request_id="other",revision=row["revision"],note="theirs",**{k:row[k] for k in ("day","source","passed","left","minutes","later","spent")})
    press("Save record"); said("changed since the form was opened"); press("Save record"); said("mine"); expect("mine" in card(TWO).inner_text() and "theirs" not in card(TWO).inner_text(),"EXP-6 a record changed elsewhere")
    press("Change: "+TWO); fill(Records_to_finish="11"); field("Start a new round").check(); press("Save experiment"); said("0 of 11 records"); again.click(); fill(Really_paid="3.25"); press("Save record"); said("$3.25 paid"); expect(sorted(x["spent"] for x in call(url,"income/two/records")["records"])==[0,325],"EXP-4 what was paid")

    # EXP-5. The auctions. The key and each read stop at this check, so nothing outside is asked.
    sent,state = [],dict(on=False)
    def key(r): sent.append(r.request.post_data_json); state.update(on=True); r.fulfill(json=dict(on=True))
    def show(r): a = r.fetch(); r.fulfill(json=dict(a.json(),on=state["on"]))
    page.route("**/v1/auctions/key",key); page.route("**/v1/auctions?**",show); page.route("**/v1/auctions/read",lambda r:r.fulfill(status=429,json=dict(detail="Atlas read the auctions a short time ago. Try again later")))
    view("Surplus auctions"); said("Choose at least one state first, under Settings."); expect(not box.get_by_role("button",name="Read now").count(),"EXP-5 it can read without a key"); every("auctions-off")
    expect(field("Key from").get_attribute("type")=="password" and box.get_by_text("api.data.gov",exact=True).get_attribute("href")=="https://api.data.gov/signup/","EXP-5 the key field")
    view("Settings"); fill(States="zz, yyy"); press("Save choices"); said("use two letters for each"); fill(States="zz, yy",Highest_bid="200",Skip_lots="boat, trailer"); press("Save choices"); said("Saved."); said("Looking in YY, ZZ, up to $200"); every("settings"); view("Surplus auctions")
    # The key arrives and the answer is lost: the page empties the field and says what it knows. Forgetting it brings the empty field back.
    def drop(r): state.update(on=True); r.abort()
    page.unroute("**/v1/auctions/key",key); page.route("**/v1/auctions/key",drop); fill(Key_from=KEY); press("Save key"); said("Atlas holds a key"); expect(not page.evaluate("[...document.querySelectorAll('input')].some(n=>n.value.includes('MadeUpKey'))||[...pendingWrites.values()].some(v=>v.includes('MadeUpKey'))"),"EXP-5 a lost answer leaves the key in the page")
    def forget(r): state.update(on=False); r.fulfill(json=dict(on=False))
    page.route("**/v1/auctions/forget",forget); press("Forget the key"); said("The key is forgotten"); expect(field("Key from").input_value()=="","EXP-5 the key came back"); page.unroute("**/v1/auctions/key",drop); page.route("**/v1/auctions/key",key)
    fill(Key_from=KEY); press("Save key"); said("The key is kept"); expect([s["key"] for s in sent]==[KEY] and KEY not in page.content() and not page.evaluate("[...document.querySelectorAll('input')].some(n=>n.value.includes('MadeUpKey'))") and not page.evaluate("[...pendingWrites.values()].some(v=>v.includes('MadeUpKey'))"),"EXP-5 the page keeps the key")
    lot = lambda n,**c:{**dict(id=f"S-{n}",name=f"Made-up bench {n}",city="SAMPLETON",state="ZZ",status="open",starts=None,ends=on(n),bid=n*1000,bidders=n,reserve=None,step=None,url=f"https://gsaauctions.gov/{n}",first_seen=time.time(),last_seen=time.time(),listed=1,aside=0),**c}
    rows = [lot(1),lot(2,name="<img src=x onerror=boom()> "+"Verylongwordwithoutanyspace"*4),lot(3,bid=None,url=None),lot(4,bid=99900),lot(5,name="Old boat"),lot(6,ends=on(-2)),lot(7,listed=0)]
    with closing(sqlite3.connect(d+"/test.db")) as c, c:
        c.executemany(f"INSERT INTO income_lots({','.join(rows[0])}) VALUES({','.join('?'*len(rows[0]))})",[tuple(r.values()) for r in rows])
        c.execute("INSERT OR REPLACE INTO income_lot_reads VALUES(1,?)",(json.dumps(dict(good=dict(at=time.time(),listed=60,kept=7,added=7,unread=2,by_state=dict(XX=40,ZZ=5)),last=dict(at=time.time(),ok=True,why=None))),))
    page.evaluate("loadLots()"); said("45 open lots in the country, 3 on your shortlist. 2 lots could not be read."); said("1 lot above your highest bid, 1 lot with a skipped word")
    expect(box.locator("img").count()==0 and "onerror=boom()" in text(),"EXP-5 a listing's text is not shown as text"); expect(box.get_by_role("link",name="Open the listing").count()==2 and "final price" not in text(),"EXP-5 the links")
    links = page.evaluate("[...document.querySelectorAll('#lots a')].map(a=>[new URL(a.href).protocol,a.rel,a.referrerPolicy])"); expect(all(x[0]=="https:" and "noopener" in x[1] for x in links),f"EXP-5 {links}")
    box.locator("summary",has_text="Over: 2").click(); said("Last bid seen $60.00"); said("The final price is not known."); said("No longer listed."); every("auctions")
    box.locator("summary",has_text="Open lots by state").click(); box.get_by_role("link",name="Open the listing: Made-up bench 1").focus(); page.evaluate("loadLots()"); page.wait_for_timeout(200)
    expect(focused()=="Open the listing: Made-up bench 1" and box.locator("details",has_text="Open lots by state").first.get_attribute("open") is not None,"EXP-8 a new read moves the keyboard or closes a fold: "+focused())
    press("Set aside: Made-up bench 1"); said("Set aside: 1"); expect(comes(lambda:"2 on your shortlist" in text(),True),"EXP-5 set aside: "+text()); box.locator("summary",has_text="Set aside: 1").click(); press("Put back: Made-up bench 1"); comes(lambda:"3 on your shortlist" in text(),True); expect("3 on your shortlist" in text(),"EXP-5 put back")
    press("Read now"); said("Try again later"); view("Experiments"); view("Surplus auctions"); said("Shortlist, soonest end first")

    # EXP-7. Signing out while a save is on its way.
    view("Experiments"); press("New experiment"); fill(Name="Fourth made-up one"); page.route("**/v1/income",lambda r:held_back.append(r)); press("Save experiment"); caught(page,held_back,1)
    # EXP-7. Signing out clears it, and another sign-in is offered nothing.
    page.click("#disconnect"); held_back.pop().continue_(); page.unroute("**/v1/income"); page.wait_for_timeout(300); expect(page.evaluate("[plans.data,lots.data,incomeBox.children.length]")==[None,None,0] and "Made-up" not in page.evaluate("document.querySelector('main').textContent"),"EXP-7 signing out leaves records")
    phone = call(url,"identities",request_id="p",name="phone",scopes=["read"])["token"]; asked.clear(); sign_in(page,url,phone); section(page,"Apps"); page.locator("#apps").wait_for(state="attached")
    expect("Income" not in page.locator("#apps").text_content() and not any("/v1/income" in u or "/v1/auctions" in u for u in asked),"EXP-7 another sign-in is offered it")
    expect(not errors,str(errors)); expect(not any("gsa" in u or "data.gov" in u or "ebay" in u for u in asked),"something outside was asked")
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("Income experiments passed at 4 widths and 2 themes: written, started, recorded, changed, stopped and ended, with the auctions off, on and listed")
