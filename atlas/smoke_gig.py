"""GIG-03 in Chromium: check an offer, log a shift, see the week, change the costs, and lose the connection in between. Every record is made up."""
import json, re, sys, tempfile, urllib.request
from datetime import date, timedelta
from browser_case import TOKEN, browser, comes, looks, picture, section, server, sideways, sign_in

problems = []
def expect(ok,what): problems.append(what) if not ok else None
SMALL = """[...document.querySelectorAll('#gig button,#gig input:not([type=checkbox]),#gig select,#gig summary,#gig .tick')].filter(n=>n.offsetParent&&n.getBoundingClientRect().height<44).map(n=>n.textContent||n.said||n.type)"""
NAMELESS = "[...document.querySelectorAll('#gig input,#gig select')].filter(n=>n.offsetParent&&!n.labels.length).length"

def call(url,path,token=TOKEN,**body):
    r = urllib.request.Request(url+"/v1/"+path,json.dumps(body).encode() if body else None,{"Authorization":"Bearer "+token,"Content-Type":"application/json"})
    with urllib.request.urlopen(r,timeout=10) as a: return json.load(a)

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    page = b.new_page(viewport=dict(width=430,height=932)); errors = []; page.on("pageerror",lambda e:errors.append(str(e))); sign_in(page,url)
    gig = page.locator("#gig"); text = lambda:gig.inner_text(); show = lambda name:gig.locator(".tabs").get_by_text(name,exact=True).click()
    fill = lambda **f:[gig.get_by_label(k.replace("_"," "),exact=False).fill(v) for k,v in f.items()]
    said = lambda t:gig.get_by_text(t,exact=False).first.wait_for()
    saved = lambda:gig.get_by_text(re.compile(r"^Saved\.")).first.wait_for()      # saved() also finds "by when they were saved.", which is there before the save
    tag = lambda:page.locator("header .tag").inner_text()
    def every(name):
        for width,theme in looks(page,(320,390,430,768,1440)):
            expect(not sideways(page),f"SCREEN-6 {name} {width} {theme} scrolls sideways"); expect(not page.evaluate(SMALL),f"SCREEN-6 {name} {width}: too small {page.evaluate(SMALL)}"); picture(page,f"gig-{name}-{width}-{theme}")
        expect(not page.evaluate(NAMELESS),f"SCREEN-6 {name}: a field without a label"); page.set_viewport_size(dict(width=430,height=932))
    # Nothing logged yet.
    section(page,"Apps","GigCheck"); said("$500.00 to go this week")
    expect("no shifts this week" in text() and "25.0 h" in text() and "Per hour this week" not in text(),"SCREEN-3 an empty week: "+text()); expect(tag()=="Sandbox · Sample data","SCREEN-5 nothing of the owner's is here yet: "+tag())
    every("empty"); show("Plan"); said("No shifts logged up to today"); show("Shifts"); said("No shifts logged yet"); show("Offer")
    # SCREEN-1, by hand: 6 miles at $0.25 is $1.50, so $10.50 is left, and at $20 an hour that is 31 whole minutes.
    fill(Pay_offered="12",Miles_to_drop_off="6"); gig.get_by_text("Work it out").click(); said("31 minutes"); expect("Left after costs\n$10.50" in text() and "Per hour in" not in text(),"SCREEN-1 the time budget: "+text())
    gig.get_by_label("Pay offered").fill("13"); expect("31 minutes" not in text(),"SCREEN-1 an old answer stays after a change")
    gig.get_by_label("Pay offered").fill(""); gig.get_by_text("Work it out").click(); said("Pay offered: enter a number above zero"); expect(page.evaluate("document.activeElement.said")=="Pay offered","SCREEN-1 the wrong field is not in focus")
    gig.get_by_text("Count a Spark bonus").click(); fill(Pay_offered="12",Bonus="36",Trips_done="5",Trips_needed="6",Chance_if_taken="100",Chance_if_skipped="60"); gig.get_by_label("Total minutes").fill("30"); page.keyboard.press("Enter")
    said("1 trip to go before this one"); expect("$14.40 in bonus. That makes 74 minutes, or $49.80 an hour." in text(),"SCREEN-1 the bonus: "+text()); every("offer"); gig.get_by_text("Count a Spark bonus").click()
    # SCREEN-4.
    show("Settings"); fill(Hourly_goal="25",Miles_back_when="0"); gig.get_by_label("Driving cost per mile").fill("0.35"); gig.get_by_text("Save settings").click(); said("Settings saved."); expect(tag().endswith("except GigCheck"),"SCREEN-5 the header calls the owner's settings sample data: "+tag())
    fill(Hourly_goal="0.50"); gig.get_by_text("Save settings").click(); said("from 1 to 500"); fill(Hourly_goal="25"); gig.get_by_text("Save settings").click(); said("Settings saved.")
    show("Offer"); fill(Pay_offered="12.50",Miles_to_drop_off="6.4",Miles_back="6.4",Tolls="1.25"); gig.get_by_label("Total minutes").fill("38"); gig.get_by_text("Work it out").click(); said("Below your goal")
    expect("$10.69" in text() and "$21.57" in text() and "$6.77" in text(),"SCREEN-1 the way back and a toll: "+text())
    fill(Pay_offered="21.57"); gig.get_by_text("Work it out").click(); said("Meets your goal")
    show("Settings"); gig.get_by_text("Work the driving cost out").click(); fill(Gas_per_gallon="3",Miles_per_gallon="30",Upkeep="0.07",Loss_of_value="0.08"); said("Comes to $0.25 a mile."); every("settings")
    call(url,"gig/settings",request_id="elsewhere",revision=3,hourly_cents=3000,cost_cents=30,extra100=0,goal_cents=60000)
    gig.get_by_text("Save settings").click(); said("changed somewhere else"); expect(gig.get_by_label("Hourly goal").input_value()=="30.00" and call(url,"gig/shifts")["settings"]["revision"]==4,"SCREEN-4 a change made elsewhere is lost")
    gig.get_by_text("Work the driving cost out").click(); fill(Gas_per_gallon="3",Miles_per_gallon="30",Upkeep="0.07",Loss_of_value="0.08",Hourly_goal="20",Weekly_goal="200"); gig.get_by_text("Save settings").click(); said("Settings saved."); expect(call(url,"gig/shifts")["settings"]["cost_cents"]==25,"SCREEN-4 the vehicle's rate")
    # SCREEN-2. The answer to the first try is lost after Atlas saved it.
    show("Shifts"); lost = []
    def drop(r): r.fetch(); lost.append(1); r.abort()
    fill(Total_pay="100",All_miles="60",Minutes_online="240"); gig.get_by_label("Start time").fill("17:30"); page.route("**/v1/gig/shifts",drop); gig.get_by_text("Save shift").click(); said("cannot count twice"); page.unroute("**/v1/gig/shifts")
    expect(gig.get_by_label("Total pay").input_value()=="100","SCREEN-2 a lost answer empties the form"); gig.get_by_text("Save shift").click(); saved(); held = call(url,"gig/shifts")["shifts"]
    expect(lost==[1] and [(s["net_cents"],s["rate_cents"],s["start"]) for s in held]==[(8500,25,"17:30")],f"SCREEN-2 a retry saved {held}"); expect("$21.25/h" in text() and "$115.00 to go this week" in text() and "short of" not in text(),"SCREEN-3 after a shift: "+text())
    # Sent again after a lost answer with other figures: the first one is shown, not overwritten.
    fill(Total_pay="20",All_miles="10",Minutes_online="60"); page.route("**/v1/gig/shifts",drop); gig.get_by_text("Save shift").click(); said("cannot count twice"); page.unroute("**/v1/gig/shifts"); fill(Total_pay="21"); gig.get_by_text("Save shift").click(); said("An earlier try was saved")
    expect([s["gross_cents"] for s in call(url,"gig/shifts")["shifts"]]==[10000,2000] and "$2.50 short of $20.00 an hour" in text(),"SCREEN-2 a changed retry: "+text())
    fill(Minutes_online="0"); gig.get_by_text("Save shift").click(); said("Minutes online with waiting: enter a whole number above zero"); expect(gig.get_by_label("Total pay").input_value()=="21","SCREEN-2 a refusal empties the form")
    row = gig.locator(".item",has_text="$17.50/h"); row.get_by_text("How it adds up").click(); expect("$20.00 paid, less $2.50 for 10 miles at $0.25 a mile, leaves $17.50" in row.inner_text(),row.inner_text())
    row.get_by_role("button",name="Remove").click(); said("You can put it back"); expect("1 shift, newest" in text() and page.evaluate("document.activeElement!==document.body"),"SCREEN-2 removing: "+text())
    gig.get_by_text("Removed shifts (1)").click(); gig.get_by_role("button",name="Put back").click(); said("Put back the Spark shift"); expect("2 shifts, newest" in text(),"SCREEN-2 putting back")
    now = date.today()
    for n in range(9): call(url,"gig/shifts",request_id=f"m{n}",id=f"m{n}",day=str(now-timedelta(days=3*n+1)),start=("06:15","12:00","19:45",None)[n%4],platform=("DoorDash","Uber","Uber Package")[n%3],gross_cents=4000+731*n,miles100=2500+310*n,minutes=95+17*n)
    show("Plan"); gig.get_by_text("By platform").wait_for(); page.evaluate("loadGig()"); gig.get_by_text("Uber Package").wait_for(); every("plan"); show("Shifts"); gig.locator(".item").nth(5).wait_for(); every("shifts")
    # SCREEN-5. The connection drops while something is typed, then comes back.
    fill(Total_pay="55"); page.route("**/v1/**",lambda r:r.abort()); page.evaluate("loadGig()"); said("Not updated, so this may be old."); expect(gig.get_by_label("Total pay").input_value()=="55","SCREEN-5 a lost connection empties the form"); picture(page,"gig-old"); page.unroute("**/v1/**"); page.evaluate("loadGig()"); said("Your own records, kept in Atlas"); expect(gig.get_by_label("Total pay").input_value()=="55","SCREEN-5 coming back empties the form")
    fill(Total_pay="")
    # What the independent review found. The made-up sums never return under the owner's records.
    section(page,"Status"); expect(not page.get_by_text("Check sample workflows").is_visible(),"SCREEN-5 the sample button is on Status"); section(page,"Apps"); said("Your own records, kept in Atlas"); expect(not page.get_by_text("Check sample workflows").is_visible(),"SCREEN-5 sample sums come back under the owner's records")
    # Nothing typed during a save is lost, because nothing can be typed.
    held = []; page.route("**/v1/gig/shifts",lambda r:held.append(r)); fill(Total_pay="10",All_miles=".5",Minutes_online="20"); gig.get_by_text("Save shift").click(); said("Working…"); gig.get_by_label("Total pay").evaluate("n=>n.focus()"); page.keyboard.type("99")
    expect(gig.get_by_label("Total pay").input_value()=="10","SCREEN-2 typing during a save"); expect(gig.is_visible(),"typing during a save goes to another section"); held[0].continue_(); page.unroute("**/v1/gig/shifts"); saved(); expect(call(url,"gig/shifts")["shifts"][-1]["miles100"]==50,"a leading decimal point")
    gig.get_by_label("Day",exact=True).fill("2031-01-01"); fill(Total_pay="1",All_miles="1",Minutes_online="1"); gig.get_by_text("Save shift").click(); said("that day has not come yet"); [fill(**{k:""}) for k in ("Total_pay","All_miles","Minutes_online")]
    # An offer check that hangs is given up, and an edit lets go of it.
    show("Offer"); page.route("**/v1/gig/offer",lambda r:held.append(r)); fill(Pay_offered="12",Miles_to_drop_off="6"); gig.get_by_text("Work it out").click(); said("Working…"); fill(Pay_offered="13"); expect(gig.get_by_text("Work it out").get_attribute("aria-disabled")!="true" and "Working" not in text(),"SCREEN-5 an edit does not free the form")
    page.evaluate("AbortSignal.timeout=()=>{const c=new AbortController();setTimeout(()=>c.abort(),200);return c.signal}"); gig.get_by_text("Work it out").click(); said("Atlas did not answer within 10 seconds"); expect("count twice" not in text(),"an offer is not a record"); page.unroute("**/v1/gig/offer")
    page.evaluate("window.changes=0;new MutationObserver(()=>changes++).observe(document.querySelector('#gig [aria-live]'),{childList:true})"); gig.get_by_label("Pay offered").press_sequentially("456"); expect(page.evaluate("changes")==0,"SCREEN-6 every key is announced")
    # A lost answer to the owner's own save is not someone else's change.
    show("Settings"); fill(Weekly_goal="650"); page.route("**/v1/gig/settings",drop); gig.get_by_text("Save settings").click(); said("cannot count twice"); page.unroute("**/v1/gig/settings"); fill(Hourly_goal="27")
    page.route("**/v1/gig/settings",drop); gig.get_by_text("Save settings").click(); page.wait_for_timeout(500); page.unroute("**/v1/gig/settings"); fill(Hourly_goal="28"); gig.get_by_text("Save settings").click(); said("Settings saved.")
    # A digit typed while the vehicle box has the focus must not go to another section.
    held.clear(); page.route("**/v1/gig/settings",lambda r:held.append(r)); fill(Weekly_goal="651"); gig.get_by_label("Work the driving cost out").focus(); page.keyboard.press("Enter"); said("Working…"); ticked = gig.get_by_label("Work the driving cost out").is_checked(); page.keyboard.press("2"); page.keyboard.press("Space"); gig.get_by_text("Save settings").focus(); page.keyboard.press("2")
    expect(gig.is_visible() and gig.get_by_label("Work the driving cost out").is_checked()==ticked,"a key during a save changes the form or the section"); held[0].continue_(); page.unroute("**/v1/gig/settings"); said("Settings saved."); fill(Weekly_goal="650"); gig.get_by_text("Save settings").click(); comes(lambda:call(url,"gig/shifts")["settings"]["goal_cents"],65000)
    kept = call(url,"gig/shifts")["settings"]; expect((kept["goal_cents"],kept["hourly_cents"])==(65000,2800),f"SCREEN-4 after a lost answer: {kept}")
    # Ticking the vehicle box and unticking it gives back the cost per mile.
    tick, cost = gig.get_by_label("Work the driving cost out"), gig.get_by_label("Driving cost per mile"); was = tick.is_checked()
    if was: tick.click()
    cost.fill("0.41"); tick.click(); tick.click(); expect(cost.input_value()=="0.41","unticking the vehicle box loses the cost per mile")
    # Left open from Sunday evening to Monday morning. Long before the shifts above, which count back from the real day, so that the new week is empty on any day.
    late = b.new_page(); late.clock.set_fixed_time("2026-11-01T23:00:00"); sign_in(late,url); section(late,"Apps","GigCheck"); late.locator("#gig .tabs").get_by_text("Shifts",exact=True).click(); field = late.locator("#gig").get_by_label("Day",exact=True); expect(field.input_value()=="2026-11-01","Sunday")
    late.clock.set_fixed_time("2026-11-02T07:00:00"); late.evaluate("newDay()"); comes(lambda:late.evaluate("gig.data.today"),"2026-11-02"); expect(field.input_value()=="2026-11-02" and "$0.00 of" in late.locator("#gig").inner_text(),"SCREEN-3 the new week")
    late.locator("#gig").get_by_label("Total pay").fill("50"); late.clock.set_fixed_time("2026-11-03T00:10:00"); late.evaluate("newDay()"); comes(lambda:late.evaluate("gig.data.today"),"2026-11-03"); late.locator("#gig").get_by_text("Save shift").click(); late.get_by_text("it is past midnight").wait_for(); expect(field.input_value()=="2026-11-02","the day moved under a half filled form")
    late.locator("#gig").get_by_label("Total pay").fill(""); late.clock.set_fixed_time("2026-11-04T09:00:00"); late.evaluate("newDay()"); comes(lambda:late.evaluate("gig.data.today"),"2026-11-04"); expect(field.input_value()=="2026-11-04","an emptied form stays on an old day")
    pay = late.locator("#gig").get_by_label("Total pay"); pay.fill("9"); late.clock.set_fixed_time("2026-11-05T01:00:00"); late.locator("#gig").get_by_text("Save shift").click(); late.get_by_text("it is past midnight").wait_for(); pay.fill(""); expect(field.input_value()=="2026-11-05","a form emptied after the question stays on the old day")
    late.close()
    show("Shifts")
    # By keyboard alone: from the section to a saved shift.
    gig.locator(".tabs button").nth(1).focus(); reached = []
    for _ in range(16): page.keyboard.press("Tab"); reached.append(page.evaluate("document.activeElement.said||document.activeElement.textContent.slice(0,20)"))
    expect(all(w in reached for w in ("Day","Total pay","All miles driven")),f"SCREEN-6 the keyboard reaches {reached}")
    page.click("#disconnect"); expect("$" not in page.locator("#workspace").inner_text() and page.evaluate("gig.data===null&&!gigBox.children.length") and tag()=="Sandbox · Sample data","SCREEN-5 signing out leaves records on the page")
    token = call(url,"identities",request_id="p",name="phone",scopes=["read"])["token"]; sign_in(page,url,token); section(page,"Apps","GigCheck"); page.get_by_text("Only the owner’s sign-in shows the real records.",exact=False).wait_for()
    expect("$92.71" in page.locator("#ws-content").inner_text() and not gig.count(),"SCREEN-5 another sign-in does not see the made-up page")
    expect(not errors,str(errors))
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("GigCheck checks offers, logs shifts, shows the week and keeps the costs, at 5 widths in 2 themes")
