"""Cash what-ifs on the Finance page (FIN-19), in a real browser. Everything here is made up."""
import contextlib, io, json, os, sys, tempfile, urllib.request
from pathlib import Path
from browser_case import TOKEN, browser, comes, looks, picture, section, server, sideways, sign_in, sign_out
import ledger_settings

OWNER = Path(__file__).resolve().parent.parent/"apps/finance/owner.sample.json"
problems = []
def expect(ok,what): problems.append(what) if not ok else None
SMALL = "[...document.querySelectorAll('#fin button,#fin summary,#fin select,#fin input:not([type=checkbox]),#fin label.tick')].filter(n=>n.offsetParent&&n.getBoundingClientRect().height<44).map(n=>n.textContent||n.type)"
NAMELESS = "[...document.querySelectorAll('#fin input,#fin select')].filter(n=>!n.labels.length).length"

def made_up():
    """1,000 of cash on 1 January, with one bill of 800 on the 5th and one of 400 on the 12th."""
    row = lambda id,day,amount,text:{id:dict(id=id,accountId="a",date=day,amount=amount,description=text,counterparty=text,category="uncategorized",status="posted")}
    bill = lambda id,name,amount,day:dict(id=id,name=name,amount=amount,kind="bill",everyMonths=24,dueDay=day,nextDate=f"2027-01-{day:02}",decision="keep",match=name.lower())
    return {"finance-data":dict(accounts=dict(a=dict(id="a",name="Everyday",institution="Example Bank",type="depository",subtype="checking",currency="USD",ledger="1000.00",balanceDate="2027-01-01",source="simplefin")),
            transactions=row("s","2026-12-31","1.00","Paper shop")|row("t","2026-10-02","1.00","Paper shop"),lastSync="2027-01-01T12:00:00.000Z"),
        "analysis-settings":dict(runway=dict(monthlyIncome=0,everydayMonthly=0,checkedOn="2026-12-30",items=[bill("r","Paper room",800,5),bill("p","Paper power",400,12)])),"budget-settings":dict()}

def call(url,path,**body):
    ask = urllib.request.Request(url+"/v1/"+path,json.dumps(body).encode() if body else None,{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    with urllib.request.urlopen(ask,timeout=10) as r: return json.load(r)

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    call(url,"ledger/import",request_id="start",records=json.dumps(made_up())); os.environ["ATLAS_OWNER_TOKEN"] = TOKEN
    def settings(data):
        path = Path(d)/"settings.json"; path.write_text(json.dumps(data))
        with contextlib.redirect_stdout(io.StringIO()): assert ledger_settings.main([str(path),"--url",url])==0
    everything = json.loads(OWNER.read_text(encoding="utf8")); settings(everything)
    call(url,"job-search/record",request_id="job",revision=call(url,"job-search/record")["revision"],entries=json.dumps(dict(entries=[dict(kind="work",title="Lamp tester",place="Paper Works",dates="2020 - 2026",lines=[])])))
    career = lambda:call(url,"job-search/record")["entries"]
    held = lambda:call(url,"ledger/records")["records"]
    before,worked = held(),career(); expect(worked,"WHATIF-6 no made-up experience to keep")
    page = b.new_page(viewport=dict(width=390,height=844)); errors,asked = [],[]; page.on("pageerror",lambda e:errors.append(str(e))); page.on("request",lambda r:asked.append(r.url+" "+(r.post_data or "")))
    page.clock.set_fixed_time("2027-01-01T18:00:00"); sign_in(page,url); section(page,"Apps","Finance"); fin = page.locator("#fin")
    card = lambda title:fin.locator(".host",has=page.get_by_role("heading",name=title,exact=True)).first
    what = card("What if"); what.wait_for(); out = what.locator("[role=status]")
    def has(*wants,at=out): [expect(comes(lambda:w in at.inner_text(),True),f"missing {w!r}: "+at.inner_text()) for w in wants]
    def pick(label,value): what.get_by_label(label).select_option(value)
    def put(label,value): what.get_by_label(label).fill(value)
    what.get_by_text("Try a what-if").focus(); page.keyboard.press("Enter"); pick("Look ahead","3"); asked.clear()
    has("What-if · not your records","Short from Jan 12, 2027","Nothing yet. Both columns are what is saved.")
    # WHATIF-1, the made-up case of issue 233.
    pick("Income","none"); has("Short from Jan 12, 2027","-$200.00","Other cash needed once: $200.00","No income.")
    pick("Income","pay"); put("Take-home each payday","1200"); pick("How often","once"); has("Pay: enter the day")
    put("First payday","2027-01-15"); has("Short from Jan 12, 2027","$1,000.00")
    put("First payday","2027-01-10"); has("Not short in 3 months","$1,000.00")
    pick("Income","none"); put("Temporary earnings after costs","250"); put("Earnings first arrive","2027-01-09"); has("Not short in 3 months","$50.00","Temporary earnings of $250.00")
    pick("Earnings come","week"); has("enter the last day"); put("Earnings end","2027-01-16"); has("$300.00"); pick("Earnings come","once")
    put("Spend less each month","x"); has("Spend less: enter an amount"); put("Spend less each month","")
    put("Buffer to keep","100"); put("Share of pay kept","80"); has("Has to come in","only if you keep 80%","It is not a tax estimate.")
    page.evaluate("for(const n of document.querySelectorAll('#fin details'))n.open=true")
    for width,theme in looks(page,(320,390,768,1440)):
        expect(not sideways(page),f"WHATIF-7 {width} {theme} scrolls sideways"); expect(not page.evaluate(SMALL),f"WHATIF-7 {width}: too small {page.evaluate(SMALL)}")
        if folder := os.getenv("ATLAS_SHOTS"): what.screenshot(path=f"{folder}/whatif-{width}-{theme}.png")
    page.set_viewport_size(dict(width=390,height=844)); expect(not page.evaluate(NAMELESS),"WHATIF-7 a field without a label")
    # WHATIF-2. Nothing was sent or kept, and the records are as they were. A redraw keeps what was chosen.
    expect(not asked,f"WHATIF-2 a preview asks for something: {asked}"); expect(held()==before,"WHATIF-2 the records changed")
    page.evaluate("drawFin()"); has("Not short in 3 months"); what.get_by_role("button",name="Reset the what-if").click(); has("Nothing yet. Both columns are what is saved.")
    # WHATIF-6. A saved income of 0 holds after a reload and on Today, and the experience stays.
    told = fin.locator(".told"); page.evaluate("for(const n of document.querySelectorAll('#fin details'))n.open=true"); fin.get_by_role("button",name="Change income").click(); form = fin.locator("form.edit"); form.get_by_label("Monthly income, $").fill("500"); form.get_by_role("button",name="Save").click(); told.get_by_text("The monthly income was changed.",exact=False).wait_for()
    fin.get_by_role("button",name="Change income").click(); form.get_by_label("Monthly income, $").fill("0"); form.get_by_role("button",name="Save").click(); comes(lambda:json.loads(held())["analysis-settings"]["runway"]["monthlyIncome"],0)
    page.set_viewport_size(dict(width=1440,height=900)); page.reload(); sign_in(page,url); section(page,"Apps","Finance"); has("$0.00 comes in.",at=card("How long the cash lasts")); page.evaluate("for(const n of document.querySelectorAll('#fin details'))n.open=true"); fin.get_by_role("button",name="Income and commitments are right").click(); told.get_by_text("Today counts on them",exact=False).wait_for(); page.click("#home"); has("Jan 12, 2027",at=page.locator("#today")); expect(career()==worked,"WHATIF-6 the experience changed")
    # WHATIF-3. Without one of the two answers the runway is not known, and so is the what-if.
    short = json.loads(json.dumps(everything)); del short["plan"]["neverBills"]; settings(short); section(page,"Apps","Finance"); page.evaluate("loadFin()")
    fin.get_by_text("Try a what-if").wait_for(); comes(lambda:"that is not known" in card("What if").inner_text() or fin.get_by_text("Try a what-if").click() or False,True)
    has("that is not known","Atlas needs your answer to a question on the card How long the cash lasts.",at=card("What if")); expect("$" not in card("What if").inner_text(),"WHATIF-3 a figure without the runway: "+card("What if").inner_text())
    sign_out(page); expect(page.evaluate("fin.whatif===null&&!finBox.children.length"),"WHATIF-2 signing out leaves what was typed"); expect(not errors,str(errors))
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("Finance shows cash what-ifs without changing a record, at 4 widths in 2 themes")
