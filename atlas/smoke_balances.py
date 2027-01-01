"""Typed balances and the cash with another income on the Finance page (FIN-16), in a real browser. Everything here is made up."""
import contextlib, io, json, os, sys, tempfile, urllib.request
from pathlib import Path
from browser_case import TOKEN, browser, comes, looks, section, server, sideways, sign_in, sign_out
import ledger_settings

problems = []
def expect(ok,what): problems.append(what) if not ok else None
SMALL = "[...document.querySelectorAll('#fin button,#fin summary,#fin input:not([type=checkbox])')].filter(n=>n.offsetParent&&n.getBoundingClientRect().height<44).map(n=>n.textContent||n.ariaLabel)"
ODD = "Old savings <b>x</b>"
def made_up():
    account = lambda id,name,ledger,**more:{id:dict(dict(id=id,name=name,institution="Example Bank",type="depository",subtype="checking",currency="USD",ledger=ledger,balanceDate="2026-12-30",source="simplefin"),**more)}
    row = lambda id,day,amount,text:{id:dict(id=id,accountId="a",date=day,amount=amount,description=text,counterparty=text,category="uncategorized",status="posted")}
    rows = row("shop","2026-12-29","18.05","Paper shop")
    for month in ("09","10","11","12"): rows |= row("room"+month,f"2026-{month}-05","100.00","Paper room")
    room = dict(id="r",name="Room",amount=100,kind="housing",everyMonths=1,dueDay=5,decision="keep",match="paper room")
    return {"finance-data":dict(accounts=account("a","Everyday","700.00")|account("s",ODD,"150.00",subtype="savings",source="statements",balanceDate="2026-08-31")|
            account("c","Old card","-40.00",type="credit",subtype="credit_card",source="statements",balanceDate="2026-08-31")|account("z","Closed credit","0.50",type="credit",subtype="credit_card",source="statements",balanceDate="2026-08-31",closed=True)|account("y","Shut","0.50",source="statements",closed=True),transactions=rows,lastSync="2026-12-30T12:00:00.000Z"),
        "analysis-settings":dict(runway=dict(monthlyIncome=0,everydayMonthly=0,items=[room])),"budget-settings":dict()}

def call(url,path,**body):
    ask = urllib.request.Request(url+"/v1/"+path,json.dumps(body).encode() if body else None,{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    with urllib.request.urlopen(ask,timeout=10) as r: return json.load(r)

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    call(url,"ledger/import",request_id="start",records=json.dumps(made_up())); os.environ["ATLAS_OWNER_TOKEN"] = TOKEN
    with contextlib.redirect_stdout(io.StringIO()): assert ledger_settings.main([str(Path(__file__).resolve().parent.parent/"apps/finance/owner.sample.json"),"--url",url])==0
    held = lambda:json.loads(call(url,"ledger/records")["records"])
    page = b.new_page(viewport=dict(width=1440,height=900)); errors,asked = [],[]; page.on("pageerror",lambda e:errors.append(str(e))); page.on("request",lambda r:asked.append(r.url+" "+(r.post_data or "")))
    page.clock.set_fixed_time("2026-12-30T17:00:00"); sign_in(page,url); section(page,"Apps","Finance"); fin = page.locator("#fin")
    card = lambda title:fin.locator(".host",has=page.get_by_role("heading",name=title,exact=True)).first
    cash,worth = card("How long the cash lasts"),card("Net worth"); cash.wait_for(); told = fin.locator(".told"); form = fin.locator("form.edit")
    def has(at,*wants): [expect(comes(lambda:w in at.inner_text(),True),f"missing {w!r}: "+at.inner_text()) for w in wants]
    def saved(said): told.get_by_text(said,exact=False).wait_for()
    def sizes(name,at):
        for width,theme in looks(page,(320,390,768,1440)):
            expect(not sideways(page),f"BALANCE-6 {name} {width} {theme} scrolls sideways"); expect(not page.evaluate(SMALL),f"BALANCE-6 {name} {width}: too small {page.evaluate(SMALL)}")
            if folder := os.getenv("ATLAS_SHOTS"): at.screenshot(path=f"{folder}/{name}-{width}-{theme}.png")
        page.set_viewport_size(dict(width=1440,height=900))
    # Another income: 810.00 pays the room eight times, and 50.00 a month more lasts longer.
    has(cash,"Sep 5, 2027"); more = cash.get_by_label("If this came in each month, $"); asked.clear()
    for given,wants in (("50",["With $50.00 a month instead of $0.00, from today on:","longer"]),("5,000",["More than 24 months","instead of Sep 5, 2027"]),("0",["no change"]),("12x",["Enter an amount such as 2500.00, or 0."]),("",["Type a monthly income"]),("62.5",["With $62.50 a month"])):
        more.fill(given); has(cash,*wants)
    expect(not asked and "62.5" not in page.evaluate("JSON.stringify([location.href,{...localStorage},{...sessionStorage},document.cookie])"),f"BALANCE-5 the income leaves the page: {asked}"); sizes("income",cash)
    # An account that statements filled, by keyboard. One that the bank feeds has no such button.
    accounts = card("Accounts and cards"); expect(accounts.get_by_role("button",name="Change the balance of",exact=False).count()==4,"BALANCE-1 the buttons")
    opener = accounts.get_by_role("button",name="Change the balance of "+ODD,exact=True); opener.focus(); page.keyboard.press("Enter"); amount,day = form.get_by_label("Balance, $"),form.get_by_label("Day of this balance")
    expect((amount.input_value(),day.input_value())==("150.00","2026-08-31"),"BALANCE-1 what is held does not show"); amount.fill("1,150.00"); expect(day.input_value()=="2026-12-30","BALANCE-1 a new balance keeps its old day")
    day.fill("2027-01-02"); form.get_by_role("button",name="Save").click(); has(form,"a day that is not in the future"); 
    for bad,said in (("lots","enter an amount"),("$","enter an amount"),("-","enter an amount"),("99,999,999","at most 10,000,000")): amount.fill(bad); form.get_by_role("button",name="Save").click(); has(form,said)
    expect(held()["finance-data"]["accounts"]["s"]["ledger"]=="150.00","BALANCE-1 no amount is stored as 0"); day.fill("2026-12-28"); amount.fill("1,150.00"); sizes("balance-form",form)
    amount.press("Enter"); saved("was changed."); has(worth,"$1,810.00"); has(accounts,"balance of Dec 28, 2026"); has(cash,"$1,810.00"); expect(more.input_value()=="62.5","BALANCE-5 a change clears what was typed")
    expect((held()["finance-data"]["accounts"]["s"]["ledger"],page.evaluate("document.activeElement.ariaLabel"))==(1150,"Change the balance of "+ODD),"BALANCE-1 stored, and where the focus goes")
    opener.click(); amount.fill("-20"); amount.press("Enter"); saved("was changed."); has(worth,"$640.00"); fin.get_by_role("button",name="Undo the last change, to a balance").click(); saved("Undone."); has(worth,"$1,810.00")
    accounts.get_by_role("button",name="Change the balance of Old card").click(); owed = form.get_by_label("Owed, $"); expect(owed.input_value()=="40.00","BALANCE-1 what is owed"); owed.fill("-5"); owed.press("Enter"); has(form,"enter an amount"); owed.fill("60"); owed.press("Enter"); saved("was changed."); has(worth,"$1,790.00"); expect(held()["finance-data"]["accounts"]["c"]["ledger"]==-60,"BALANCE-1 a debt is stored as the bank gives it")
    accounts.get_by_role("button",name="Change the balance of Closed credit").click(); expect(owed.input_value()=="","BALANCE-1 a credit shows as owed"); has(form,"holds a credit of $0.50"); form.get_by_role("button",name="Cancel").click()
    # Retirement, where there may be a balance from the private settings already.
    name = worth.get_by_role("button",name="retirement balance",exact=False); name.click(); pot = form.get_by_label("Retirement balance, $"); pot.fill("10000"); expect(day.input_value()=="2026-12-30","BALANCE-2 the day"); sizes("retirement-form",worth)
    pot.press("Enter"); saved("The retirement balance was"); has(worth,"Retirement, estimated","$10,000.00","$11,790.00"); profile = held()["analysis-settings"]["profile"]; expect((profile["retirementBalance"],profile["retirementAsOf"])==(10000,"2026-12-30"),str(profile))
    fin.get_by_role("button",name="Undo the last change, to the retirement balance").click(); saved("Undone."); expect("profile" not in held()["analysis-settings"],"BALANCE-4 undo leaves a profile"); expect(not fin.locator("b",has_text="x").count(),"a name is read as markup")
    sign_out(page); expect(page.evaluate("fin.income===''&&!finBox.children.length"),"BALANCE-5 signing out leaves what was typed"); expect(not errors,str(errors))
# At 21:30 in New York it is the next day in UTC already. The balance that just came is from today.
with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    late = dict(id="a",name="Everyday",institution="Example Bank",type="depository",subtype="checking",currency="USD",ledger="100.00",balanceDate="2026-12-31",balanceAt="2027-01-01T02:00:00.000Z",source="simplefin")
    made = {"finance-data":dict(accounts=dict(a=late),transactions={},lastSync="2027-01-01T02:05:00.000Z")}
    urllib.request.urlopen(urllib.request.Request(url+"/v1/ledger/import",json.dumps(dict(request_id="late",records=json.dumps(made))).encode(),{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"}),timeout=10).close()
    page = b.new_context(timezone_id="America/New_York").new_page(); page.clock.set_fixed_time("2027-01-01T02:30:00Z"); sign_in(page,url); section(page,"Apps","Finance")
    page.locator("#fin").get_by_text("$100.00").first.wait_for(); said = page.locator("#fin").inner_text()
    expect("From balances of Dec 31, 2026." in said and "balance of Dec 31, 2026, today" in said and "in the future" not in said,"FINVIEW-1 a balance of this evening: "+said[:600])
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("Finance takes a typed balance and shows the cash with another income, at 4 widths in 2 themes")
