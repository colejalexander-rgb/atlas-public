"""Comparing ways to earn, and the way from a role to its cash (INCOME-08), in a real browser. Everything here is made up."""
import contextlib, io, json, os, sys, tempfile, urllib.request
from datetime import date, timedelta
from pathlib import Path
import ledger_settings, test_job_search as kept
from browser_case import all_jobs, TOKEN, browser, comes, looks, picture, section, server, sideways, sign_in, sign_out

problems = []
def expect(ok,what): problems.append(what) if not ok else None
SMALL = "[...document.querySelectorAll('#compare button,#compare summary,#compare select,#compare textarea,#compare input:not([type=checkbox]),#compare label.tick')].filter(n=>n.checkVisibility()&&n.getBoundingClientRect().height<44).map(n=>n.textContent||n.said)"
NAMELESS = "[...document.querySelectorAll('#compare input,#compare select,#compare textarea')].filter(n=>n.checkVisibility()&&!n.labels.length).length"

TODAY = date.today(); day = lambda n:(TODAY+timedelta(days=n)).isoformat()
def made_up():
    """1,000 of cash today, with one bill of 800 in 4 days and one of 400 in 11."""
    row = lambda id,when,amount,text:{id:dict(id=id,accountId="a",date=when,amount=amount,description=text,counterparty=text,category="uncategorized",status="posted")}
    bill = lambda id,name,amount,n:dict(id=id,name=name,amount=amount,kind="bill",everyMonths=24,dueDay=int(day(n)[8:]),nextDate=day(n),decision="keep",match=name.lower())
    return {"finance-data":dict(accounts=dict(a=dict(id="a",name="Everyday",institution="Example Bank",type="depository",subtype="checking",currency="USD",ledger="1000.00",balanceDate=day(0),source="simplefin")),
            transactions=row("s",day(-1),"1.00","Paper shop")|row("t",day(-91),"1.00","Paper shop"),lastSync=day(0)+"T12:00:00.000Z"),
        "analysis-settings":dict(runway=dict(monthlyIncome=0,everydayMonthly=0,checkedOn=day(-2),items=[bill("r","Paper room",800,4),bill("p","Paper power",400,11)])),"budget-settings":dict()}

def call(url,path,**body):
    ask = urllib.request.Request(url+"/v1/"+path,json.dumps(body).encode() if body else None,{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    with urllib.request.urlopen(ask,timeout=10) as r: return json.load(r)

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    call(url,"ledger/import",request_id="start",records=json.dumps(made_up()))
    os.environ["ATLAS_OWNER_TOKEN"] = TOKEN; (Path(d)/"settings.json").write_text((Path(__file__).resolve().parent.parent/"apps/finance/owner.sample.json").read_text("utf8"))
    with contextlib.redirect_stdout(io.StringIO()): assert ledger_settings.main([str(Path(d)/"settings.json"),"--url",url])==0
    call(url,"job-search/settings",request_id="set",revision=0,settings=json.dumps(kept.own()))
    call(url,"job-search/add",request_id="job",job=json.dumps(dict(title="Lamp tester",company="Paper Works",pay="$20 an hour",text="Test made-up lamps.")))
    held = lambda:call(url,"ledger/records")["records"]; before = held()
    page = b.new_page(viewport=dict(width=390,height=844)); errors = []; page.on("pageerror",lambda e:errors.append(str(e)))
    sign_in(page,url); shown = lambda n:page.evaluate("d=>dayText(d)",day(n))
    box = page.locator("#compare"); fin = page.locator("#fin")
    def has(at,*wants): [expect(comes(lambda:w in at.inner_text(),True),f"missing {w!r}: "+at.inner_text()[:900]) for w in wants]
    def press(at,name): at.get_by_role("button",name=name,exact=True).first.click()
    what = fin.locator(".host",has=page.get_by_role("heading",name="What if",exact=True)).first
    out = what.locator("[role=status]")
    card = lambda title:box.locator(".host.plan",has=page.get_by_role("heading",name=title,exact=True))
    def every(name,at,css):
        for width,theme in looks(page,(320,390,768,1440)):
            expect(not sideways(page),f"COMPARE-6 {name} {width} {theme} scrolls sideways")
            if css: expect(not page.evaluate(css),f"COMPARE-6 {name} {width}: too small {page.evaluate(css)}")
            picture(page,f"compare-{name}-{width}-{theme}")
        page.set_viewport_size(dict(width=390,height=844))

    # COMPARE-6. From the role to a delayed pay.
    section(page,"Apps","Job Search"); all_jobs(page); page.locator("#hunt .post",has_text="Lamp tester").click()
    posting = page.locator("#hunt"); posting.get_by_role("button",name="Try its pay in Finance").click()
    what.wait_for(); has(what,"Trying pay for Lamp tester at Paper Works","$41,600 a year","Type what you would take home")
    what.get_by_label("Take-home each payday").fill("1200"); what.get_by_label("How often").select_option("once"); what.get_by_label("First payday").fill(day(14)); has(out,"Short from "+shown(11),"$1,000.00")

    # To the comparison, with nothing known yet.
    press(what,"Compare ways to earn meanwhile"); box.wait_for(); has(box,"Paper only","Inconclusive","Missing:")
    expect(not box.get_by_role("button",name="Preview in Finance").count(),"COMPARE-1 a preview without figures"); every("empty",box,SMALL)
    idea = card("A service or software idea")
    idea.get_by_text("Write it down: A service or software idea").click()
    for label,value in (("Name","Made-up service"),("Evidence that someone pays","Two made-up requests"),("Money it would bring in","300"),("Costs","50"),("Your time, minutes","600"),("Days to first money","8"),("Stop rule","No sale in 20 tries")):
        idea.get_by_label(label,exact=False).first.fill(value)
    every("form",box,SMALL); expect(not page.evaluate(NAMELESS),"COMPARE-6 a field without a label")
    press(idea,"Save"); has(idea,"$250.00 left after costs","$25.00 an hour")

    # Also from the experiments, and back.
    press(box,"Back to experiments"); page.locator("#plans").get_by_role("button",name="Compare ways to earn",exact=True).click(); box.wait_for()

    # COMPARE-4. Only the press puts it into Finance, once however often, and beside the pay being tried.
    for turn in (1,2):
        press(idea,"Preview in Finance: A service or software idea") if turn==1 else (press(what,"Compare ways to earn meanwhile"),idea.get_by_role("button",name="Preview in Finance: A service or software idea").click())
        has(what,"before tax","Made-up service"); has(out,"$1,250.00","Temporary earnings of $250.00")
        expect(what.get_by_label("Temporary earnings after costs").input_value()=="250.00","COMPARE-4 counted twice")
    expect(held()==before,"COMPARE-4 the records changed"); every("whatif",what,"")

    # COMPARE-5. A corrected figure replaces the old one.
    press(what,"Compare ways to earn meanwhile"); box.wait_for(); change = idea.get_by_text("Change: A service or software idea"); change.wait_for()
    if not idea.locator("details",has=page.locator("form")).evaluate("n=>n.open"): change.click()
    idea.get_by_label("Money it would bring in",exact=False).fill("150"); press(idea,"Save"); has(idea,"$100.00 left after costs")
    press(idea,"Preview in Finance: A service or software idea"); has(out,"$1,100.00")

    # A change made elsewhere: refused once, and saving again keeps it in the fields not touched here.
    def reopen():
        press(what,"Compare ways to earn meanwhile"); box.wait_for(); change = idea.get_by_text("Change: A service or software idea"); change.wait_for()
        if not idea.locator("details",has=page.locator("form")).evaluate("n=>n.open"): change.click()
    side = lambda:next(x for x in call(url,"income/compare?today="+day(0))["slots"] if x["slot"]=="idea")
    reopen(); idea.get_by_label("Costs",exact=False).first.fill("60"); now = side()
    call(url,"income/compare/idea?today="+day(0),request_id="else",revision=now["revision"],next_test="Typed elsewhere",**{k:now[k] for k in ("plan","name","demand","uncertainty","stop_if","first_days","minutes","money","costs","stop_met","choice")})
    press(idea,"Save"); has(idea,"changed somewhere else"); press(idea,"Save"); has(idea,"$90.00 left after costs")
    expect((side()["next_test"],side()["costs"])==("Typed elsewhere",6000),f"COMPARE-5 a change made elsewhere is lost: {side()}")
    # The same role keeps the pay typed for it, and earnings already tried keep their mark.
    press(box,"Back to the role: Lamp tester"); posting.get_by_role("button",name="Try its pay in Finance").click(); what.wait_for(); has(what,"before tax")
    expect(what.get_by_label("Take-home each payday").input_value()=="1200","the pay typed for a role is gone")
    reopen()

    # COMPARE-2. A met stop rule takes the preview away.
    idea.get_by_label("The stop rule has been met").check(); press(idea,"Save"); has(idea,"Blocked","marked its stop rule")
    expect(page.evaluate("!fin.whatif?.extra&&journey.earn===null"),"COMPARE-2 a blocked one stays in the what-if")
    expect(not idea.get_by_role("button",name="Preview in Finance: A service or software idea").count(),"COMPARE-2 a blocked one previews")
    # COMPARE-6. A read that fails keeps what is shown and calls it old. Then back to the role.
    page.route("**/v1/income/compare?**",lambda r:r.abort()); page.evaluate("loadWeigh()"); has(box,"this may be old","Made-up service"); page.unroute("**/v1/income/compare?**")
    press(box,"Read again"); comes(lambda:"may be old" in box.inner_text(),False)
    press(box,"Back to the role: Lamp tester"); has(posting,"Lamp tester","Paper Works")
    expect(posting.get_by_role("button",name="Try its pay in Finance").is_visible(),"COMPARE-6 not back at the role")
    # Without finance records there is still a way back.
    page.evaluate("()=>{fin.data=null;finBox.replaceChildren()}"); page.route("**/v1/ledger/screen",lambda r:r.fulfill(json=dict(records=None)))
    posting.get_by_role("button",name="Try its pay in Finance").click(); fin.get_by_role("button",name="Back to the role: Lamp tester").click(); has(posting,"Paper Works"); page.unroute("**/v1/ledger/screen")
    sign_out(page); expect(page.evaluate("journey.role===null&&weigh.data===null"),"COMPARE-7 signing out leaves it"); expect(not errors,str(errors))
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("Ways to earn are compared on paper, and a role leads to its cash and back")
