"""The day the cash runs out, on Today (FIN-17), in a real browser. Everything here is made up, and dated from the day it runs."""
import contextlib, io, json, os, sys, tempfile, time, urllib.request
from datetime import date, timedelta
from pathlib import Path
from browser_case import TOKEN, browser, comes, looks, server, sideways, sign_in
import ledger_settings

problems = []; sent = iter(range(999))
def expect(ok,what): problems.append(what) if not ok else None
def call(url,path,**body):
    ask = urllib.request.Request(url+"/v1/"+path,json.dumps(dict(body,request_id=f"end-{next(sent)}")).encode() if body else None,{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    with urllib.request.urlopen(ask,timeout=30) as r: return json.load(r)
NOW = date.today(); ago = lambda n:str(NOW-timedelta(days=n))
def month(n):
    """The 5th, n months back."""
    at = NOW.year*12+NOW.month-1-n; return date(at//12,at%12+1,5)
def files(ledger="6200.00",many=0,**runway):
    """A rent of 900.00 on the 5th, a car of 210.00 on the 5th and 14.00 on each third day. A week ago 7,000.00 was there."""
    t = {}
    def add(id,day,amount,text): t[id] = dict(id=id,accountId="a",date=str(day),amount=f"{amount:.2f}",description=text,counterparty=text,category="uncategorized",status="posted")
    for n in range(5):
        if month(n)<=NOW: add(f"rent{n}",month(n),900,"Paper room"); add(f"car{n}",month(n),210,"Kite motors")
    for n in range(1,150,3): add(f"shop{n}",ago(n),14,"Paper shop")
    for n in range(many): add(f"m{n}",ago(1+n%700),1+n%30/10,f"Made up shop {n%211}")
    own = lambda id,name,amount,kind,match:dict(id=id,name=name,amount=amount,kind=kind,everyMonths=1,dueDay=5,decision="keep",match=match)
    account = dict(id="a",name="Everyday",institution="Example Bank",type="depository",subtype="checking",currency="USD",ledger=ledger,balanceDate=ago(0),source="simplefin")
    return {"finance-data":dict(accounts=dict(a=account),transactions=t,lastSync=time.strftime("%Y-%m-%dT%H:%M:%S.000Z",time.gmtime()),balanceSnapshots=[dict(date=ago(8),netLiquidPosition=7000)]),
        "analysis-settings":dict(runway=dict(monthlyIncome=None,everydayMonthly=300,items=[own("r","Room",900,"housing","paper room"),own("c","Car",210,"loan","kite motors")])|runway),"budget-settings":{}}
WEEK = "**/v1/ledger/edit/week*"

if __name__=="__main__":
    with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
        os.environ["ATLAS_OWNER_TOKEN"] = TOKEN
        bring = lambda *a,**k:call(url,"ledger/import",records=json.dumps(files(*a,**k)),replace=True)
        edit = lambda **change:call(url,"ledger/edit/change",version=call(url,"ledger/screen")["edit"]["version"],change=json.dumps(change))
        bring()
        with contextlib.redirect_stdout(io.StringIO()): assert ledger_settings.main([str(Path(__file__).resolve().parent.parent/"apps/finance/owner.sample.json"),"--url",url])==0
        page = b.new_page(viewport=dict(width=1440,height=900)); errors = []; page.on("pageerror",lambda e:errors.append(str(e)))
        sign_in(page,url,to=None); card = page.locator("#today .day-card",has=page.get_by_role("heading",name="How long the cash lasts",exact=True))
        def has(*wants):
            for w in wants:
                read = lambda:card.evaluate("n=>{const d=n.querySelector('details');if(d)d.open=true;return n.innerText}")
                expect(comes(lambda:w in read(),True),f"missing {w!r}: "+read())

        def again(): page.evaluate("()=>{daily.money=null;loadToday()}")
        def shot(name):
            for width,theme in looks(page,(320,390,768,1440)):
                expect(not sideways(page),f"ENDDAY-8 {name} {width} {theme} scrolls sideways")
                small = page.evaluate("[...document.querySelectorAll('#today button')].filter(n=>n.checkVisibility()&&n.getBoundingClientRect().height<43.5).map(n=>n.textContent)"); expect(not small,f"ENDDAY-8 {name} {width}: too small {small}")
                if folder := os.getenv("ATLAS_SHOTS"): card.scroll_into_view_if_needed(); card.screenshot(path=f"{folder}/end-{name}-{width}-{theme}.png"); page.screenshot(path=f"{folder}/end-{name}-page-{width}-{theme}.png",full_page=True)
            page.set_viewport_size(dict(width=1440,height=900))
        # No income entered and nothing looked through: the date comes with why it cannot be trusted. The week cost more than planned.
        has("Don’t count on this date yet","No monthly income is entered","You have not said yet that your income and fixed costs are right.","lower than planned","sooner than on","Cash less cards","$6,200.00"); shot("doubt")
        big = lambda:card.locator(".sum").first.inner_text(); first = big()
        # Settings changed since are named, each with its amounts. The day is Finance's own.
        edit(op="income",cents=40000); edit(op="commitment",at=1,item=dict(name="Car",cents=26000,dueDay=5,kind="loan",match="kite motors")); again()
        has("Monthly income went from $0.00 to $400.00","Bills and loans went from $1,110.00 to $1,160.00 a month","later","$400.00 a month of income is counted, but none came in for 35 days.","Income is counted evenly by day"); expect(big()!=first,"ENDDAY-1 the day did not move")
        # The press in Finance, by keyboard, and its undo. Today counts on the day after it.
        edit(op="income",cents=0); card.get_by_role("button",name="Finance").click(); fin = page.locator("#fin"); right = fin.get_by_role("button",name="Income and commitments are right"); right.wait_for()
        expect(comes(lambda:page.evaluate("document.activeElement.closest('#finance-runway')!==null"),True),"Today did not focus the runway")
        seen = fin.locator(".host",has_text="How long the cash lasts").first.locator(".big").first.inner_text()
        right.focus(); page.keyboard.press("Enter"); told = fin.locator(".told"); told.get_by_text("Saved. Today counts on them for 31 days.").wait_for(); expect(not right.count() and "You said on" in fin.inner_text(),"ENDDAY-6 the press is still offered")
        # Today draws the old figures first, maybe with their rows folded, where an old warning and the old day cannot be read.
        # So it is waited for the new day, and then the warnings are looked for.
        page.click("#home"); again(); now = comes(big,seen); expect(now==seen,f"ENDDAY-1 Today says {now}, Finance {seen}")
        said = card.inner_text(); expect("Don’t count" not in said and "Runway unconfirmed" not in said,"ENDDAY-5 still not trusted: "+said); shot("right")
        edit(op="checked",day=ago(40)); again(); has("You last said on","Don’t count on this date yet")
        # What changed while Finance was read shows on Today at once, and not what was worked out minutes ago.
        edit(op="income",cents=12300); card.get_by_role("button",name="Finance").click(); fin.get_by_text("$123.00").first.wait_for(state="attached"); page.click("#home"); has("$123.00 a month of income is counted")
        # Without a week ago, and when it cannot be read, nothing is claimed.
        page.route(WEEK,lambda r:r.fulfill(json=dict(call(url,"ledger/screen")["edit"],week=None))); again(); has("What moved it is not known. Atlas kept no balance about a week ago."); page.unroute(WEEK)
        page.route(WEEK,lambda r:r.abort()); again(); has("What moved it is not known. The records of a week ago could not be read."); page.unroute(WEEK)
        page.evaluate("()=>{window.held=FinanceEndDay.endDay;FinanceEndDay.endDay=()=>{throw Error('made to fail')};daily.money=null;loadToday()}"); has("It could not be worked out. made to fail","$6,200.00"); page.evaluate("()=>{FinanceEndDay.endDay=held}")
        page.click("#disconnect"); expect(not page.evaluate("todayBox.textContent.includes('$')||!!daily.money"),"ENDDAY-8 signing out leaves figures"); expect(not errors,str(errors))
    # Much cash, no commitments, and many rows.
    with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
        with contextlib.redirect_stdout(io.StringIO()): assert ledger_settings.main([str(Path(__file__).resolve().parent.parent/"apps/finance/owner.sample.json"),"--url",url])==0
        bring("90000.00",many=5000,checkedOn=ago(1),monthlyIncome=0); page = b.new_page(viewport=dict(width=390,height=844)); sign_in(page,url,to=None); card = page.locator("#today .day-card",has=page.get_by_role("heading",name="How long the cash lasts",exact=True))
        has("More than 24 months","to more than 24 months away"); print("5,000 rows in",page.evaluate("async()=>{FinanceFigures.parts.forget();daily.money=null;const t=performance.now();await readMoney();return Math.round(performance.now()-t)}"),"ms")
        bring(items=[]); again(); has("Not known","No commitments are entered.")
    if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
    print("Today shows the day the cash runs out, why it moved and whether to trust it, at 4 widths in 2 themes")
