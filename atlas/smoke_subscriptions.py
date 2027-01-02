"""Subscriptions, price rises and charges worth a look on the Finance page (SUBS-02), in a real browser. Everything here is made up."""
import contextlib, io, json, os, sys, tempfile
from datetime import date, timedelta
from pathlib import Path
from browser_case import TOKEN, browser, comes, looks, picture, section, server, sideways, sign_in
import ledger_import, ledger_settings

OWNER = Path(__file__).resolve().parent.parent/"apps/finance/owner.sample.json"
NOW = date(2026,12,30)
problems = []
def expect(ok,what): problems.append(what) if not ok else None
SMALL = "[...document.querySelectorAll('#fin button,#fin summary')].filter(n=>n.offsetParent&&n.getBoundingClientRect().height<44).map(n=>n.textContent)"

def files(until=NOW):
    """A shop now and then. A stream that went from 10.00 to 12.50, a yearly club, a changing power bill, a cancelled one that still charges and one that stopped."""
    t = {}; w = json.loads(OWNER.read_text(encoding="utf8"))["words"]["categories"]
    def add(day,amount,name):
        if day<=until: t[f"t{len(t)}"] = dict(id=f"t{len(t)}",accountId="a",amount=f"{amount:.2f}",date=str(day),description=name,counterparty=name,category="uncategorized",status="posted")
    for n in range(0,600,9): add(until-timedelta(days=n),5+n*7%61,"Paper shop")
    for n in range(10):
        month = date(2026,3+n,5); add(month,10 if n<8 else 12.5,"Kite <b>Stream</b> with a rather long name in the Harbour Arcade"); add(month.replace(day=9),(80,95,60,72,110,93,70,88,99,83)[n],w["utilities"][0]); add(month.replace(day=12),20,"Rope Weekly")
        if n<5: add(month.replace(day=20),7,"Lamp Box")
    add(date(2025,6,1),50,"Tuba Club"); add(date(2026,6,1),50,"Tuba Club")
    item = dict(id="r",name="Rope magazine",amount=20,kind="subscription",everyMonths=1,dueDay=12,decision="cancelled",cancelledOn="2026-11-20",match="rope weekly")
    return {"finance-data":dict(accounts=dict(a=dict(id="a",name="Everyday",institution="Example Bank",type="depository",subtype="checking",currency="USD",ledger="3000.00",available="3000.00",balanceDate=str(until),source="feed")),transactions=t,lastSync=str(until)+"T18:00:00.000Z"),"analysis-settings":dict(runway=dict(monthlyIncome=0,items=[item]))}

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    os.environ["ATLAS_OWNER_TOKEN"] = TOKEN; copy = Path(d)/"copy"; copy.mkdir()
    def run(command,*args):
        said = io.StringIO()
        with contextlib.redirect_stdout(said),contextlib.redirect_stderr(said): code = command.main(list(map(str,args)))
        expect(code==0,"a command: "+said.getvalue())
    def bring(data):
        for name,rows in data.items(): (copy/(name+".json")).write_text(json.dumps(rows),encoding="utf8")
        run(ledger_import,copy,"--url",url,"--replace")
    page = b.new_page(viewport=dict(width=1440,height=900)); errors = []; page.on("pageerror",lambda e:errors.append(str(e)))
    page.clock.set_fixed_time("2026-12-30T17:00:00"); card = page.locator("#fin .host",has=page.locator("h3",has_text="Subscriptions and repeating charges")); text = lambda:card.inner_text()
    def has(*wants): [expect(w in text(),f"missing {w!r}: "+text()) for w in wants]
    again = lambda:page.evaluate("fin.day='';loadFin()")
    bring(files()); sign_in(page,url); section(page,"Apps","Finance"); card.wait_for(); has("Not known","private settings that Atlas sorts your transactions with are missing"); expect("$" not in text(),"SUBSVIEW-5 an amount without settings: "+text())
    # By hand: 12.50 + 20.00 + 50.00/12 + the average of ten power bills, 85.00.
    run(ledger_settings,OWNER,"--url",url); again(); comes(lambda:"a month" in text(),True)
    has("$121.67 a month","4 charges come again and again, $1,460.00 a year.","Subscriptions, 3","$36.67 a month","Bills, 1","$85.00 a month","From records up to Dec 30, 2026 · today.")
    has("Went up in the last year","Kite <b>Stream</b> with a rather long name","$12.50 a month","was $10.00 · up 25%, last rise Nov 5, 2026 · $30.00 more a year")
    has("Worth a look","Rope magazine","Charged on Dec 12, 2026, after you marked it cancelled on Nov 20, 2026.","It comes only once a year, next around Jun 1, 2027.","Atlas cannot see whether you use them")
    expect("Lamp Box" not in text() and "Not a repeating charge" not in text(),"SUBSVIEW-3 the lists are closed: "+text())
    card.locator("summary",has_text="All repeating charges").click(); card.locator("summary",has_text="Stopped").click()
    has("about $85.00 a month","from $60.00 to $110.00","Seen only twice, so this is a guess.","marked cancelled","next around Jan 5, 2027","Lamp Box","last on Jul 20, 2026"); expect(not card.locator(".item span b").count(),"SUBSVIEW-7 a name becomes part of the page")
    for width,theme in looks(page,(320,390,768,1440)):
        expect(not sideways(page),f"SUBSVIEW-6 {width} {theme} scrolls sideways"); small = page.evaluate(SMALL); expect(not small,f"SUBSVIEW-6 {width}: too small {small}"); card.scroll_into_view_if_needed(); picture(page,f"subscriptions-{width}-{theme}")
        if os.getenv("ATLAS_SHOTS"): card.screenshot(path=os.environ["ATLAS_SHOTS"]+f"/card-{width}-{theme}.png")
    # Left out by keyboard, then undone.
    card.get_by_role("button",name="Not a repeating charge: Tuba Club").press("Enter"); comes(lambda:"3 charges" in text(),True); has("$117.50 a month"); expect("is left out here now" in page.locator("#fin").inner_text(),"SUBSVIEW-4 what became of it")
    expect(page.evaluate("document.activeElement.textContent")=="All repeating charges" and card.get_by_role("button",name="Not a repeating charge: Rope").is_visible(),"SUBSVIEW-6 the keyboard: "+page.evaluate("document.activeElement.textContent"))
    page.locator("#fin").get_by_role("button",name="Undo").click(); comes(lambda:"4 charges" in text(),True)
    # A mistake here leaves the rest, and old records are not taken for today's.
    page.evaluate("window.keptSubs=FinanceSubscriptions.subscriptions;FinanceSubscriptions.subscriptions=()=>{throw Error('made up')};0"); again(); comes(lambda:"could not be worked out. made up" in text(),True); expect(page.locator("#fin h3",has_text="Transactions").count()==1,"SUBSVIEW-5 the rest of the page")
    page.evaluate("FinanceSubscriptions.subscriptions=window.keptSubs;0"); bring(files(NOW-timedelta(days=60))); again(); comes(lambda:"The records end on Oct 31, 2026." in text(),True); has("Not known")
    expect(not errors,"errors: "+str(errors))
print("\n".join(problems) or "The subscriptions card works in the browser."); sys.exit(bool(problems))
