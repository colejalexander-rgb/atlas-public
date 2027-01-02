"""FIN-07 in Chromium: the owner changes a transaction, the budget, commitments, bills and accounts where each is shown, and undoes it. Every record is made up."""
import contextlib, io, json, os, re, sys, tempfile, urllib.request
from pathlib import Path
import ledger_settings
from browser_case import TOKEN, browser, comes, looks, picture, section, server, sideways, sign_in

problems = []
def expect(ok,what): problems.append(what) if not ok else None
SMALL = "[...document.querySelectorAll('#fin button,#fin input:not([type=checkbox]),#fin select,#fin summary,#fin label.tick')].filter(n=>n.offsetParent&&n.getBoundingClientRect().height<44).map(n=>n.textContent||n.type)"
NAMELESS = "[...document.querySelectorAll('#fin input,#fin select')].filter(n=>!n.labels.length).length"

def made_up():
    account = lambda id,name,ledger,**more:{id:dict(dict(id=id,name=name,institution="Example Bank",type="depository",subtype="checking",currency="USD",ledger=ledger,available=ledger,balanceDate="2026-12-30",source="feed"),**more)}
    row = lambda id,day,amount,text:{id:dict(id=id,accountId="a",date=day,amount=amount,description=text,counterparty=text,category="uncategorized",status="posted")}
    rows = {}
    for month in ("09","10","11","12"):
        rows |= row("room"+month,f"2026-{month}-05","300.00","Paper room")|row("club"+month,f"2026-{month}-12","25.00","Kite club with a rather long name in the Harbour Arcade")
    rows |= row("long","2026-09-01","1.00","Kite "*40)
    rows |= row("shop","2026-12-29","18.05","Paper shop")|row("shop2","2026-12-28","9.00","Paper shop")
    rows |= row("hotel","2026-12-27","90.00","Harbour Hotel")|row("air","2026-11-20","40.00","Made Up Airlines")|row("back","2026-11-24","-12.00","Harbour Hotel")
    return {"finance-data":dict(accounts=account("a","Everyday","3120.55")|account("old","Old statement account","950.00"),transactions=rows,lastSync="2026-12-30T12:00:00.000Z",
            unsupportedAccounts=dict(u=dict(id="u",name="Lantern fund",institution="Example Bank"))),
        "analysis-settings":dict(runway=dict(monthlyIncome=0,items=[]),transferPairs=[dict(outId="long",inId="shop2",decision="confirmed")]),"budget-settings":dict()}

def call(url,path,**body):
    ask = urllib.request.Request(url+"/v1/"+path,json.dumps(body).encode() if body else None,{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    with urllib.request.urlopen(ask,timeout=10) as r: return json.load(r)

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    call(url,"ledger/import",request_id="start",records=json.dumps(made_up()))
    os.environ["ATLAS_OWNER_TOKEN"] = TOKEN
    with contextlib.redirect_stdout(io.StringIO()): assert ledger_settings.main([str(Path(__file__).resolve().parent.parent/"apps/finance/owner.sample.json"),"--url",url])==0
    held = lambda name:json.loads(call(url,"ledger/records")["records"]).get(name,{})
    page = b.new_page(viewport=dict(width=390,height=844)); errors,logged = [],[]; page.on("pageerror",lambda e:errors.append(str(e))); page.on("console",lambda m:logged.append(m.text))
    page.clock.set_fixed_time("2026-12-30T17:00:00"); sign_in(page,url); section(page,"Apps","Finance"); fin = page.locator("#fin"); fin.get_by_text("Everyday").first.wait_for()
    form = fin.locator("form.edit"); told = fin.locator("[role=status]").first
    def says(words): expect(comes(lambda:words in fin.inner_text(),True),f"not said: {words}: "+fin.inner_text()[:600])
    def press(name): fin.get_by_role("button",name=name,exact=True).first.click()
    def fill(label,value): form.get_by_label(label,exact=True).fill(value)
    def pick(label,value): form.get_by_label(label,exact=True).select_option(label=value)
    def save(): form.get_by_role("button",name="Save",exact=True).click()
    def shot(name):
        for width,theme in looks(page,(320,390,768,1440)):
            expect(not sideways(page),f"{name} {width} {theme} scrolls sideways"); expect(not page.evaluate(SMALL),f"{name} {width}: too small {page.evaluate(SMALL)}")
            picture(page,f"{name}-{width}-{theme}")
        page.set_viewport_size(dict(width=390,height=844)); expect(not page.evaluate(NAMELESS),f"{name}: a field without a label")
    def near(name,locator):
        for width in (390,1440):
            page.set_viewport_size(dict(width=width,height=844)); locator.scroll_into_view_if_needed(); picture_of = f"{name}-{width}"
            if folder := os.getenv("ATLAS_SHOTS"): page.screenshot(path=f"{folder}/{picture_of}.png")
        page.set_viewport_size(dict(width=390,height=844))
    # A transaction, by keyboard. Focus comes back to the row's button and the place is kept.
    opener = fin.get_by_role("button",name="Change Paper shop, Dec 29, 2026",exact=True); opener.focus(); page.keyboard.press("Enter")
    expect(page.evaluate("document.activeElement.tagName")=="SELECT","the form takes the focus")
    pick("Category","Dining"); pick("Counts as","Ignore it"); near("row-form",form); shot("row-form"); form.get_by_label("Counts as").press("Enter")
    if not comes(lambda:form.count(),0,1)==0: save()
    says("was changed."); expect(comes(lambda:held("analysis-settings").get("overrides"),dict(shop="ignore"))==dict(shop="ignore"),"the classification: "+str(held("analysis-settings")))
    expect(comes(lambda:page.evaluate("document.activeElement.ariaLabel"),"Change Paper shop, Dec 29, 2026")=="Change Paper shop, Dec 29, 2026","focus after saving: "+str(page.evaluate("document.activeElement.outerHTML.slice(0,120)")))
    near("row-saved",fin.get_by_role("button",name="Undo the last change, to a transaction",exact=True))
    press("Undo the last change, to a transaction"); says("Undone."); expect(not held("analysis-settings").get("overrides"),"undo")
    # A rule for every row with a text, and its removal.
    opener.click(); pick("Category","Dining"); form.get_by_label("Also every row with this text").check(); says("2 rows hold this text"); save(); says("Saved as a rule")
    fin.locator("summary",has_text="Your rules").click(); says("Paper shop"); press("Remove the rule for Paper shop, Dining"); says("was removed.")
    expect(held("analysis-settings")["expenseCategoryRules"]==[],"the rule")
    # A row in a confirmed transfer pair, and a text longer than a rule may be.
    fin.get_by_role("button",name="Change Paper shop, Dec 28, 2026",exact=True).click(); pick("Counts as","Spending"); save(); says("so it stays a transfer"); expect(not held("analysis-settings").get("overrides"),"saved for a paired row"); press("Cancel")
    fin.get_by_role("button",name="Change "+"Kite "*40+", Sep 1, 2026",exact=True).click(); form.get_by_label("Also every row with this text").check()
    expect(0<len(form.get_by_label("Text to match",exact=True).input_value())<=120,"the rule text is too long"); press("Cancel")
    # Hotels and flights, by keyboard: out of spending as the older app has it, then in it, and back. The owner's own mark on a trip stays (FIN-14).
    spent = lambda:fin.locator(".host",has=page.get_by_role("heading",name="Spending",exact=True)).inner_text(); says("In these records that is 2 payments, $130.00 in all."); says("1 refund, $12.00, would not come off spending by itself then"); expect("$130" not in spent().split("Card and loan")[0],"travel is in spending at first")
    count = fin.get_by_role("button",name="Count hotels and flights as spending",exact=True); near("travel-before",count); count.focus(); page.keyboard.press("Enter"); says("Hotels and flights count as spending now, in past months too.")
    expect(held("analysis-settings")["profile"]==dict(autoWorkTravel=False),"the setting: "+str(held("analysis-settings").get("profile"))); leave = "Leave hotels and flights out as work travel"
    expect(comes(lambda:page.evaluate("document.activeElement.textContent"),leave)==leave,"focus after the travel switch"); says("If one was for work, press Change beside it"); says("1 refund, $12.00, is not taken off spending"); near("travel-after",fin.get_by_role("button",name=leave,exact=True))
    press("Change Harbour Hotel, Dec 27, 2026"); pick("Counts as","Work expense, not spending"); save(); says("was changed."); press("Undo the last change, to a transaction"); says("Undone.")
    press("Change Harbour Hotel, Nov 24, 2026"); pick("Counts as","Spending"); save(); says("was changed."); expect(comes(lambda:"is not taken off spending" in fin.inner_text(),False)==False,"a refund that is marked is still named"); press("Undo the last change, to a transaction"); says("Undone.")
    press("Undo the last change, to how hotels and flights count"); says("In these records that is 2 payments"); press("Count hotels and flights as spending"); press(leave); says("count as work travel now"); expect(held("analysis-settings")["profile"]==dict(autoWorkTravel=True),"back on")
    # The budget.
    press("Set the limits"); fill("Monthly limit, $","1,500"); fill("Dining, $","12.345"); save(); says("enter an amount such as 12.50"); fill("Dining, $","80.50"); shot("budget-form"); save(); says("The limits were changed.")
    expect(held("budget-settings")==dict(monthlySpendLimit=1500,categoryBudgets=dict(dining=80.5)),"the budget: "+str(held("budget-settings")))
    # Commitments and income.
    fin.locator("summary",has_text="Monthly income and commitments").click(); press("Change income"); fill("Monthly income, $","2400"); save(); says("monthly income was changed")
    press("Add a commitment"); fill("Name","Room"); fill("Amount, $","300"); fill("Due day of the month","5"); fill("Text on the bank charge","paper room"); pick("Type","Housing")
    expect(not form.get_by_label("Cancelled on",exact=True).is_visible(),"a cancellation date without a cancellation"); pick("Cancellation","Cancelled"); expect(form.get_by_label("Cancelled on",exact=True).is_visible(),"the cancellation date"); pick("Cancellation","None")
    near("commitment-form",form); shot("commitment-form"); save(); says("“Room” was added.")
    item = held("analysis-settings")["runway"]["items"][0]; expect((item["amount"],item["dueDay"],item["kind"],item["match"])==(300,5,"housing","paper room"),"the commitment: "+str(item))
    press("Change Room"); pick("Cancellation","Planned"); save(); says("“Room” was changed."); expect(held("analysis-settings")["runway"]["items"][0]["decision"]=="cancel","planned")
    press("Change Room"); form.get_by_role("button",name="Remove").click(); says("commitment was removed"); expect(held("analysis-settings")["runway"]["items"]==[],"removed")
    press("Undo the last change, to a commitment"); says("Undone."); expect(len(held("analysis-settings")["runway"]["items"])==1,"the removal undone")
    # A real zero survives saving and reopening. Clearing the input is a validation error.
    press("Change income"); fill("Monthly income, $","0"); save(); says("monthly income was changed")
    income_row = fin.locator("details",has=page.locator("summary",has_text="Monthly income and commitments"))
    expect("$0.00" in income_row.inner_text(),"commitments should show an explicit zero")
    press("Change income")
    field = form.get_by_label("Monthly income, $",exact=True)
    expect(field.input_value()=="0.00","reopening an explicit zero should show 0.00")
    writes = []
    page.on("request",lambda r:writes.append(r.url) if r.url.endswith("/ledger/edit/change") else None)
    field.fill(" "); save(); comes(lambda:page.evaluate("!fin.busy"),True)
    expect(form.count()==1 and "Enter 0 for no income" in form.inner_text(),"blank income was accepted")
    expect(not writes,"blank income reached the server")
    if form.count():
        expect(field.evaluate("n => n === document.activeElement"),"invalid income was not focused")
        press("Cancel")
    expect(held("analysis-settings")["runway"]["monthlyIncome"]==0,"cancelling changed income")
    # Bills.
    press("Add a bill"); fill("Name","Parcel box"); fill("Amount, $","12.50"); fill("Due day of the month","31"); save(); says("“Parcel box” was added.")
    fin.locator("summary",has_text="All bills").click(); says("entered by you"); name = "Not a bill: Kite club with a rather long name in the Harbour Arcade"
    near("bills",fin.get_by_role("button",name=name,exact=True)); press(name); says("is not listed as a bill now"); expect(held("analysis-settings")["dismissedBills"],"dismissed")
    fin.get_by_role("button",name="Bring back",exact=False).first.click(); says("can be listed as a bill again")
    # Accounts.
    press("Change the account Old statement account"); pick("Account type","Leave it out of cash and cards"); expect("new transactions are not brought in" in form.inner_text(),"the form does not say what stops"); near("account-form",form); save(); says("is left out of cash and cards")
    expect(held("finance-data")["accounts"]["old"]["subtype"]=="" and "Not counted" in fin.inner_text(),"left out")
    press("Change the account Lantern fund"); expect("Leave it out" not in form.get_by_label("Account type",exact=True).inner_text(),"a waiting account can be left out"); pick("Account type","Savings"); save(); says("It shows after the next sync."); expect(held("analysis-settings")["accountTypeOverrides"]["u"]=="savings","a type for one that waits")
    shot("finance")
    # Another tab changes something while a form is open. Nothing is lost and nothing is saved over it.
    press("Set the limits"); fill("Monthly limit, $","999")
    call(url,"ledger/edit/change",request_id="other",version=call(url,"ledger/screen")["edit"]["version"],change=json.dumps(dict(op="income",cents=100)))
    save(); says("have changed since this page read them"); expect(form.get_by_label("Monthly limit, $",exact=True).input_value()=="999","what was typed"); expect(held("budget-settings")["monthlySpendLimit"]==1500,"saved over the other")
    save(); says("The limits were changed."); expect(held("budget-settings")["monthlySpendLimit"]==999,"the second press")
    # A redraw keeps the open form.
    press("Add a bill"); fill("Name","Half typed"); page.evaluate("fin.data.records='';loadFin()"); page.wait_for_timeout(500); expect(form.get_by_label("Name",exact=True).input_value()=="Half typed","a redraw lost the form")
    form.get_by_label("Name",exact=True).press("Escape"); expect(form.count()==0,"Escape")
    # An answer that is lost does not count twice.
    once = {"done":False}
    def lose(route):
        if once["done"]: return route.continue_()
        once["done"] = True; route.fetch(); route.abort()
    page.route("**/v1/ledger/edit/change",lose); press("Add a bill"); fill("Name","Once only"); fill("Amount, $","1"); save(); comes(lambda:once["done"],True); page.wait_for_timeout(500)
    if form.count(): save()
    says("“Once only” was added."); expect([b["name"] for b in held("analysis-settings")["manualBills"]].count("Once only")==1,"sent twice, counted twice: "+str(held("analysis-settings")["manualBills"])); page.unroute("**/v1/ledger/edit/change")
    # Nothing is kept in the browser, and signing out removes it.
    press("Add a bill"); fill("Name","Secretbird")
    kept = page.evaluate("JSON.stringify([location.href,{...localStorage},{...sessionStorage},document.cookie])"); expect(not any(w in kept for w in ("Secretbird","Parcel","Everyday")),"kept in the browser: "+kept)
    page.click("#disconnect"); expect(page.evaluate("fin.data===null&&fin.form===null&&fin.said===''&&!finBox.children.length&&!fin.openers.size") and "Secretbird" not in page.content().split("<script>")[0],"signing out leaves it on the page")
    expect(not any(w in m for m in logged for w in ("Everyday","Parcel","Paper")),f"the console: {logged}"); expect(not errors,str(errors))
# FIN-18: the two questions on How long the cash lasts, answered, taken back and changed, on records of their own.
def asked():
    base = made_up(); data = base["finance-data"]
    card = lambda id,name,bank:{id:dict(id=id,name=name,institution=bank,type="credit",subtype="credit_card",currency="USD",ledger="-40.00",available="-40.00",balanceDate="2026-12-30",source="feed")}
    data["accounts"] |= card("b","Blue card","Imaginary Union")|card("r","Red card","Imaginary Union")|card("x","Short card","Zz")
    # A second merchant whose name holds the first one's.
    for month in ("09","10","11","12"): data["transactions"]["plus"+month] = dict(id="plus"+month,accountId="a",date=f"2026-{month}-20",amount="9.00",description="Lantern tv",counterparty="Lantern tv",category="uncategorized",status="posted"); data["transactions"]["lan"+month] = dict(data["transactions"]["plus"+month],id="lan"+month,date=f"2026-{month}-02",amount="25.00",description="Lantern",counterparty="Lantern")
    base["analysis-settings"] = dict(runway=dict(monthlyIncome=1000,items=[dict(id="c",name="Room",amount=300,kind="bill",everyMonths=1,dueDay=5,match="paper room",decision="keep")]))
    return base
with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    call(url,"ledger/import",request_id="start",records=json.dumps(asked()))
    os.environ["ATLAS_OWNER_TOKEN"] = TOKEN
    own = json.loads((Path(__file__).resolve().parent.parent/"apps/finance/owner.sample.json").read_text(encoding="utf8")); own.pop("plan")
    file = Path(d)/"own.json"; file.write_text(json.dumps(own))
    with contextlib.redirect_stdout(io.StringIO()): assert ledger_settings.main([str(file),"--url",url])==0
    stored = lambda:json.loads(call(url,"ledger/settings")["settings"])
    page = b.new_page(viewport=dict(width=390,height=844)); errors = []; page.on("pageerror",lambda e:errors.append(str(e)))
    page.clock.set_fixed_time("2026-12-30T17:00:00"); sign_in(page,url); section(page,"Apps","Finance"); fin = page.locator("#fin")
    cash = fin.locator("#finance-runway"); words = lambda:cash.inner_text()
    def has(*wanted): expect(comes(lambda:all(w in words() for w in wanted),True),f"ASK not said {wanted}: "+words())
    def press(name): cash.get_by_role("button",name=name,exact=True).first.click()
    has("Not known","Atlas needs your answer to two questions on this card","Do any of your cards leave purchases out of the transaction list?","Is any of these not a bill?","Imaginary Union · Blue card, Red card","two cards of one bank","because that name is too short or too general","Kite club","$25.00 on Dec 12, 2026")
    expect("plan." not in words() and "Paper room" not in words().split("Is any of these not a bill?")[1].split("From records")[0],"ASK-1 a commitment is asked about, or a setting is named: "+words())
    expect(not page.evaluate(SMALL) and not page.evaluate(NAMELESS),f"ASK-1 small or nameless: {page.evaluate(SMALL)}")
    for width,theme in looks(page,(320,390,768,1440)): expect(not sideways(page),f"ASK-1 {width} {theme} scrolls sideways"); cash.scroll_into_view_if_needed(); picture(page,f"finance-asks-{width}-{theme}")
    page.set_viewport_size(dict(width=390,height=844))
    # One press on each "none" answer gives a date, and Undo brings the question back.
    press("None of them"); has("Cards that leave purchases out: None.","Atlas needs your answer to a question")
    press("All of these are bills"); has("Repeating charges that are not bills: All are bills.","months")
    expect("Not known" not in words() and stored()["plan"]==dict(unlistedCards=[],neverBills=[]),"ASK-1 no date: "+words())
    press("Undo the last answer"); has("Not known","Is any of these not a bill?"); expect(stored()["plan"]==dict(unlistedCards=[]),"ASK-1 undo: "+str(stored()["plan"]))
    # A tick stays through a redraw, and Save stores what is ticked and nothing else.
    cash.get_by_label("Kite club",exact=False).check(); page.evaluate("fin.data.records='';loadFin()"); page.wait_for_timeout(500)
    expect(cash.get_by_label("Kite club",exact=False).is_checked(),"ASK-2 a redraw lost a tick"); press("Save ticked: Is any of these not a bill?"); has("Repeating charges that are not bills: kite club")
    plan = stored()["plan"]; expect(len(plan["neverBills"])==1 and plan["neverBills"][0].startswith("kite club") and {k:v for k,v in stored().items() if k!="plan"}==own,"ASK-2 the charge: "+str(plan))
    # A word also fits longer names that hold it. The box it covers is ticked with it, and says so, before anything is saved.
    press("Change: Repeating charges that are not bills"); wide = cash.get_by_label(re.compile("^Lantern ·")); other = cash.get_by_label(re.compile("^Lantern tv"))
    expect("a tick also covers Lantern tv" in words() and not other.is_checked(),"ASK-2 covering is not said: "+words()); wide.check(); expect(other.is_checked() and other.is_disabled(),"ASK-2 the covered box")
    wide.uncheck(); expect(not other.is_checked() and other.is_enabled(),"ASK-2 the covered box goes back")
    # Opened again after a save, the covered box is still not a choice of its own.
    wide.check(); press("Save"); comes(lambda:"lantern" in stored()["plan"]["neverBills"],True); expect("lantern tv" not in stored()["plan"]["neverBills"],"ASK-2 stored: "+str(stored()["plan"]))
    press("Change: Repeating charges that are not bills"); wide.uncheck(); expect(not other.is_checked(),"ASK-2 a covered box stays ticked after a save"); press("Cancel")
    # Settings says what holds and opens the change beside the figure.
    fin.page.get_by_role("group",name="Finance").get_by_role("button",name="Settings").click()
    page.get_by_role("button",name="Change: Cards that leave purchases out",exact=True).click()
    box = cash.get_by_label("Imaginary Union",exact=False); expect(not box.is_checked(),"ASK-2 a card is ticked that was not chosen"); box.check(); press("Save"); has("Cards that leave purchases out: imaginary union.")
    expect(stored()["plan"]["unlistedCards"]==["imaginary union"],"ASK-2 the card: "+str(stored()["plan"]))
    press("Change: Cards that leave purchases out"); expect(cash.get_by_label("Imaginary Union",exact=False).is_checked(),"ASK-2 the stored card is not ticked"); press("None of them"); has("Cards that leave purchases out: None.")
    expect(not errors,str(errors))
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("The owner changes finance records and undoes it, at 4 widths in 2 themes")
