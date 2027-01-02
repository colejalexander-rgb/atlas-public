"""When each loan is paid off, a larger payment and the cash with the loans on the Finance page (FIN-11), in a real browser. Everything here is made up."""
import contextlib, io, json, os, sys, tempfile
from datetime import date, timedelta
from pathlib import Path
from browser_case import TOKEN, browser, comes, looks, picture, section, server, sideways, sign_in, sign_out
import ledger_import, ledger_settings

OWNER = Path(__file__).resolve().parent.parent/"apps/finance/owner.sample.json"
NOW = date(2026,12,30)
problems = []
def expect(ok,what): problems.append(what) if not ok else None
SMALL = "[...document.querySelectorAll('#fin button,#fin summary,#fin input:not([type=checkbox])')].filter(n=>n.offsetParent&&n.getBoundingClientRect().height<44).map(n=>n.textContent||n.ariaLabel)"

def loan(id="l",**more): return dict(dict(id=id,name="Boat",lender="Example Lender",apr=0,startingBalance=1000,balanceAsOf="2026-12-20",monthlyPayment=300,dueDay=5,matchText="example lender"),**more)
def files(*loans,until=NOW,items=None,ledger="5000.00"):
    """5,000.00 of cash, a rent of 100.00 on the 5th and nothing else each month."""
    t = {}
    def add(id,amount,day,name): t[id] = dict(id=id,accountId="a",amount=f"{amount:.2f}",date=str(day),description=name,counterparty=name,category="uncategorized",status="posted")
    for n in range((until-date(2026,7,1)).days+1):
        day = date(2026,7,1)+timedelta(days=n)
        if day.day==5: add(f"r{n}",100,day,"Paper room")
        if day.day%7==0: add(f"s{n}",1,day,"Paper shop")
    room = dict(id="r",name="Room",amount=100,kind="housing",everyMonths=1,dueDay=5,decision="keep",match="paper room")
    return {"finance-data":dict(accounts=dict(a=dict(id="a",name="Everyday",institution="Example Bank",type="depository",subtype="checking",currency="USD",ledger=ledger,available=ledger,balanceDate=str(until),source="feed")),transactions=t,manualLoans={x["id"]:x for x in loans},lastSync=str(until)+"T18:00:00.000Z"),
        "analysis-settings":dict(runway=dict(monthlyIncome=0,everydayMonthly=0,items=[room] if items is None else items)),"budget-settings":{}}
BIKE = loan("m",name="Bicycle <img src=x onerror=alert(1)> with a rather long name in the Harbour Arcade",apr=36.5,dueDay=30,monthlyPayment=400,matchText="bicycle lender",lender="")

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    os.environ["ATLAS_OWNER_TOKEN"] = TOKEN; copy = Path(d)/"copy"; copy.mkdir()
    def run(command,*args):
        said = io.StringIO()
        with contextlib.redirect_stdout(said),contextlib.redirect_stderr(said): code = command.main(list(map(str,args)))
        expect(code==0,"a command: "+said.getvalue())
    page = b.new_page(viewport=dict(width=1440,height=900)); errors,asked = [],[]; page.on("pageerror",lambda e:errors.append(str(e))); page.on("request",lambda r:asked.append(r.url+" "+(r.post_data or "")))
    page.clock.set_fixed_time("2026-12-30T17:00:00"); fin = page.locator("#fin")
    card = lambda title:fin.locator(".host",has=page.locator("h3",has_text=title)).first; CASH = "Cash with the loans"
    owed = fin.locator(".host",has=page.get_by_role("heading",name="Loans",exact=True)); cash = card(CASH)
    def has(at,*wants): [expect(w in (seen := at.inner_text()),f"missing {w!r}: "+seen) for w in wants]
    def bring(data,wanted=None):
        for name,rows in data.items(): (copy/(name+".json")).write_text(json.dumps(rows),encoding="utf8")
        run(ledger_import,copy,"--url",url,"--replace"); page.evaluate("typeof loadFin==='function'&&session&&loadFin()") if wanted else None
        if wanted: comes(lambda:wanted in fin.inner_text(),True); expect(wanted in fin.inner_text(),f"never came: {wanted!r}")
    # Without the private settings nothing is known, and each card says so.
    bring(files(loan(),BIKE)); sign_in(page,url); section(page,"Apps","Finance"); cash.wait_for()
    for at in (owed,cash): has(at,"Not known","private settings that Atlas sorts your transactions with are missing"); expect("$" not in at.inner_text(),"LOAN-6 an amount without settings: "+at.inner_text())
    expect(owed.get_by_role("button",name="Change the loan ").count()==2,"LOANEDIT-6 without settings a loan cannot be changed")
    # By hand. The boat: 1,000.00 at 0 percent in four payments. The bicycle: 10.00, 18.91 and 6.64 of interest, and 235.55 on 28 February.
    run(ledger_settings,OWNER,"--url",url); page.evaluate("fin.day='';loadFin()"); comes(lambda:"All paid off by" in owed.inner_text(),True)
    has(owed,"All paid off by Apr 5, 2027","$2,000.00 is owed, with $35.55 of interest still to come.","$300.00 a month at 0% · 4 payments left","Paid off on Apr 5, 2027, with a last payment of $100.00 · $0.00 of interest still to come","$400.00 a month at 36.5% · 3 payments left","Paid off on Feb 28, 2027, with a last payment of $235.55 · $35.55 of interest","Fees are not in it.","From records up to Dec 28, 2026 · 2 days old.")
    # Cash: 5,000.00 less 24 rents, 1,000.00 and 1,035.55 leaves 564.45. If they went on, 800.00 a month in two halves, the first today: 200.00 is left after 5 June.
    has(cash,"More than 24 months","It lasts that long because loans end. Otherwise it would end on Jun 30, 2027.","Cash on Dec 29, 2028","$564.45","Starts from $5,000.00 of cash less cards, less $400.00 of loan payments due today.")
    cash.locator("summary",has_text="When each loan payment ends").click(); has(cash,"Boat","$300.00 a month · added here, because none of your commitments pays it","Feb 28, 2027")
    order = page.evaluate("[...document.querySelectorAll('#fin .host h3')].map(n=>n.textContent)"); expect(order.index("Budget")<order.index("Loans")<order.index(CASH)<order.index("Accounts and cards"),f"LOAN-7 the order {order}")
    expect(not fin.locator("img").count(),"LOAN-7 a name becomes part of the page")
    # A larger payment: 200.00 more. The bicycle: 422.71 on 30 January, one payment and 12.84 less. The boat: 500.00 twice.
    asked.clear(); more = owed.get_by_label("On top of each monthly payment"); has(owed,"Type an amount to see what it changes for each loan."); more.focus(); page.keyboard.type("200")
    has(owed,"for each loan as if only that one got it","Jan 30, 2027","$600.00 a month · 1 payment fewer · $12.84 less interest","Feb 5, 2027","$500.00 a month · 2 payments fewer · $0.00 less interest")
    page.evaluate("fin.keep=true;drawFin()"); expect(more.input_value()=="200" and page.evaluate("document.activeElement.closest('.extra')!==null") and "1 payment fewer" in owed.inner_text(),"LOAN-7 a redraw loses the amount or the keyboard")
    more.fill("some"); has(owed,"Enter an amount above 0, such as 50.00."); more.fill("0"); has(owed,"Enter an amount above 0"); more.fill("1,250.5")
    has(owed,"$1,550.50 a month"); expect(not asked and "1,250" not in page.evaluate("JSON.stringify([location.href,{...localStorage},{...sessionStorage},document.cookie])"),f"LOAN-3 the amount leaves the page: {asked}"); more.fill("200")
    def every(name):
        for state in (True,False):
            page.evaluate("open=>{for(const n of document.querySelectorAll('#fin details'))n.open=open}",state)
            for width,theme in looks(page,(320,390,768,1440)):
                expect(not sideways(page),f"LOAN-7 {name} {width} {theme} scrolls sideways"); expect(not page.evaluate(SMALL),f"LOAN-7 {name} {width}: too small {page.evaluate(SMALL)}")
                if folder := os.getenv("ATLAS_SHOTS"): owed.locator("xpath=..").screenshot(path=f"{folder}/loans-{name}-{'open' if state else 'shut'}-{width}-{theme}.png")
        page.set_viewport_size(dict(width=1440,height=900))
    every("two")
    # One loan that a commitment pays, one that is never paid off, one that lacks its rate and one that is paid.
    pays = dict(id="p",name="Boat payment",amount=300,kind="loan",everyMonths=1,dueDay=5,decision="keep",match="example lender"); room = files()["analysis-settings"]["runway"]["items"][0]
    bring(files(loan(),items=[room,pays]),"Paid off on Apr 5, 2027\n")
    cash.locator("summary",has_text="When each loan payment ends").click(); has(cash,"your commitment Boat payment","$1,600.00","Otherwise it would end on Jan 5, 2028."); has(owed,"$1,000.00 is owed, with $0.00 of interest still to come.")
    bring(files(loan(),loan("n",name="Barn",apr=36.5,monthlyPayment=20,matchText="barn lender",lender=""),loan("k",name="Kite",apr="",matchText="kite lender",lender=""),loan("z",name="Lamp",startingBalance=0,matchText="lamp lender",lender="")),"1 of 4 not known")
    has(owed,"1 thing could make this wrong","The payment does not cover the interest, so this loan is never paid off.","Kite has no interest rate that can be right.","Press Change to put it right.","Lamp\nPaid off","On the loans that are known, $2,000.00 is owed, with $0.00 of interest still to come on the loans that end.","Without it the loan is never paid off.")
    has(cash,"could make this wrong"); has(cash,"Counted all the way, because the end is not known: Kite.","Because loans end, the cash lasts 92 days longer."); every("mixed")
    bring(files(loan(),loan("k",name="Kite",monthlyPayment="",matchText="kite lender",lender="")),"Not in it, so the cash may end sooner: Kite. What is paid each month is not known."); expect("Kite is not counted in the cash" in cash.evaluate("n=>n.textContent"),"LOAN-6 what the cash leaves out"); every("missing")
    # Many loans stand behind a fold.
    bring(files(*[loan(f"l{n}",name=f"Loan {n:02}",matchText=f"lender {n:02} x",lender="") for n in range(30)]),"The other loans"); expect(owed.locator(".item:visible").count()==12,"LOAN-7 thirty loans stand open"); every("many")
    # No commitment, old records and no loan at all.
    bring(files(loan(),items=[]),"No commitments are entered."); has(cash,"Not known","on the card How long the cash lasts"); has(owed,"Paid off on Apr 5, 2027"); expect("$" not in cash.inner_text(),"LOAN-6 an amount without commitments")
    bring(files(loan(),until=NOW-timedelta(days=12)),"The records end on 2026-12-14."); has(cash,"Not known","bring newer finance records"); expect("$" not in cash.inner_text(),"LOAN-6 an amount from old records")
    # A balance that cannot be read is not shown as nothing, and is not saved as nothing. An entry without a name can be put right too.
    bring(files(loan(startingBalance="1,2oo"),loan("n",name="")),"has no balance that can be read"); has(owed,"A loan without a name","This entry cannot be read as a loan."); owed.get_by_role("button",name="Change the loan Boat").click(); odd = page.get_by_role("form",name="Change the loan Boat")
    expect(odd.get_by_label("Balance, $").input_value()=="","LOANEDIT-2 an unreadable balance looks like 0"); odd.get_by_role("button",name="Save").click(); has(odd,"Balance is empty."); odd.get_by_role("button",name="Cancel").click()
    # A mistake in this part leaves the rest.
    page.evaluate("()=>{window.loansWere=FinanceLoans.loans;FinanceLoans.loans=()=>{throw Error('made to fail')};drawFin()}"); has(owed,"These could not be worked out. made to fail"); has(fin,"Net worth","Transactions"); page.evaluate("()=>{FinanceLoans.loans=loansWere}")
    bring(files(),"2 days old"); comes(lambda:page.locator("#fin h3",has_text="Loans").count(),0); expect(not cash.count() and not owed.count(),"LOAN-7 a card without a loan")
    # The owner adds a loan where none is, corrects it, enters a new balance, takes that back and removes it (FIN-13).
    bring(files(),"2 days old"); comes(lambda:page.locator("#fin h3",has_text="Cash with the loans").count(),0); held = lambda:page.evaluate("Object.values(fin.files['finance-data'].manualLoans||{})")
    form = page.get_by_role("form",name="Add a loan"); told = fin.locator(".told"); field = lambda at,name:at.get_by_label(name,exact=True)
    def saved(said): told.get_by_text(said,exact=False).wait_for()
    def fill(at,**given):
        for name,value in given.items(): field(at,NAMES[name]).fill(value)
    NAMES = dict(name="Name",lender="Lender (optional)",rate="Interest rate, % a year",balance="Balance, $",day="Day of this balance",payment="Monthly payment, $",due="Due day of the month",text="Text on the bank charge")
    opener = fin.get_by_role("button",name="Add a loan",exact=True); opener.focus(); page.keyboard.press("Enter"); form.wait_for(); expect(page.evaluate("document.activeElement.ariaLabel||document.activeElement.parentNode.textContent").startswith("Name") and field(form,NAMES["day"]).input_value()=="2026-12-30","LOANEDIT-6 the form opens elsewhere")
    def refused(said): form.get_by_role("button",name="Save").click(); has(form,said); expect(not held(),"LOANEDIT-1 something was saved")
    refused("Name is empty."); fill(form,name="Boat <b>x</b>"); refused("Interest rate is empty."); fill(form,rate="101"); refused("enter a number from 0 to 100"); fill(form,rate="0%"); refused("Balance is empty."); fill(form,balance="1,000",day="2027-01-02"); refused("a day that is not in the future"); fill(form,day="2026-12-20",text="payment"); refused("too short or too general")
    fill(form,text="paper room"); has(form,"6 payments out fit this loan, 0 of them after the day of the balance. Nothing comes off the balance.","count as loan payments, not as spending"); fill(form,day="2026-10-20"); has(form,"2 of them after the day"); fill(form,day="2026-12-20",text="example lender",payment="300",due="5")
    for width,theme in looks(page,(320,390,768,1440)):
        expect(not sideways(page),f"LOANEDIT-6 the form {width} {theme} scrolls sideways"); expect(not page.evaluate(SMALL),f"LOANEDIT-6 {width}: too small {page.evaluate(SMALL)}")
        if folder := os.getenv("ATLAS_SHOTS"): form.screenshot(path=f"{folder}/loan-form-{width}-{theme}.png")
    page.set_viewport_size(dict(width=1440,height=900)); form.get_by_role("button",name="Save").click(); saved("Saved. “Boat <b>x</b>” was added."); has(owed,"Paid off on Apr 5, 2027","4 payments left"); has(cash,"$1,600.00")
    change = page.get_by_role("form",name="Change the loan Boat <b>x</b>"); owed.get_by_role("button",name="Change the loan Boat <b>x</b>").click(); expect(field(change,NAMES["balance"]).input_value()=="1000.00" and field(change,NAMES["rate"]).input_value()=="0","LOANEDIT-2 what is held does not show")
    fill(change,balance="600"); expect(field(change,NAMES["day"]).input_value()=="2026-12-30","LOANEDIT-2 a new balance keeps its old day"); change.get_by_role("button",name="Save").click(); saved("was changed."); has(owed,"2 payments left"); [now] = held(); expect((now["startingBalance"],now["balanceAsOf"],now["kind"])==(600,"2026-12-30","other"),str(now))
    fin.get_by_role("button",name="Undo the last change, to a loan").click(); saved("Undone."); has(owed,"4 payments left"); owed.get_by_role("button",name="Change the loan Boat <b>x</b>").click(); change.get_by_role("button",name="Remove").click(); saved("was removed."); comes(lambda:owed.count(),0); expect(not held() and not fin.locator("b",has_text="x").count(),"LOANEDIT-1 a removed loan stays")
    for _ in range(2): fin.get_by_role("button",name="Undo the last change, to a loan").click(); saved("Undone.")
    # Signing out leaves nothing.
    sign_out(page); expect(page.evaluate("fin.work===null&&fin.extra===''&&!finBox.children.length"),"LOAN-7 signing out leaves what was typed"); expect(not errors,str(errors))
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("Finance shows when each loan is paid off and the cash with the loans, at 4 widths in 2 themes")
