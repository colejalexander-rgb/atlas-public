"""What is left per day, the run rate and daily spending on the Finance page (FIN-09), in a real browser. Everything here is made up."""
import contextlib, io, json, os, sys, tempfile, time
from datetime import date, timedelta
from pathlib import Path
from browser_case import TOKEN, browser, comes, looks, picture, section, server, sideways, sign_in, sign_out
import ledger_import, ledger_settings

OWNER = Path(__file__).resolve().parent.parent/"apps/finance/owner.sample.json"
NOW = date(2026,12,30)
problems = []
def expect(ok,what): problems.append(what) if not ok else None
SMALL = "[...document.querySelectorAll('#fin button,#fin summary')].filter(n=>n.offsetParent&&n.getBoundingClientRect().height<44).map(n=>n.textContent)"

def files(since=date(2026,7,1),until=NOW,limit=1000,extra=()):
    """10.00 at a shop every day, a rent of 300.00 on the 5th, a club of 25.00 on the last day, pay of 1,000.00 on the 15th."""
    t = {}
    def add(id,amount,day,name,status="posted"): t[id] = dict(id=id,accountId="a",amount=f"{amount:.2f}",date=str(day),description=name,counterparty=name,category="uncategorized",status=status)
    for n in range((until-since).days+1):
        day = since+timedelta(days=n); add(f"s{n}",10,day,"Paper shop")
        if day.day==5: add(f"r{n}",300,day,"Paper room")
        if day.day==15: add(f"p{n}",-1000,day,"Kite Works payroll")
        if (day+timedelta(days=1)).day==1: add(f"c{n}",25,day,"Paper club")
    for n,(amount,day,name,status) in enumerate(extra): add(f"x{n}",amount,day,name,status)
    due = lambda id,name,amount,day,match:dict(id=id,name=name,amount=amount,kind="bill",everyMonths=1,dueDay=day,decision="keep",match=match)
    return {"finance-data":dict(accounts=dict(a=dict(id="a",name="Everyday",institution="Example Bank",type="depository",subtype="checking",currency="USD",ledger="3000.00",available="3000.00",balanceDate=str(until),source="feed")),transactions=t,lastSync=str(until)+"T18:00:00.000Z"),
        "analysis-settings":dict(runway=dict(monthlyIncome=1100,items=[due("r","Room",300,5,"paper room"),due("c","Club <b>with</b> a rather long name in the Harbour Arcade",25,31,"paper club")])),"budget-settings":dict(monthlySpendLimit=limit) if limit else {}}
EXTRA = ((90,"2026-12-20","Lamp shop","posted"),(7.5,"2026-12-30","Tea <img src=x onerror=alert(1)>","pending"))

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    os.environ["ATLAS_OWNER_TOKEN"] = TOKEN; copy = Path(d)/"copy"; copy.mkdir()
    def run(command,*args):
        said = io.StringIO()
        with contextlib.redirect_stdout(said),contextlib.redirect_stderr(said): code = command.main(list(map(str,args)))
        expect(code==0,"a command: "+said.getvalue())
    def bring(data):
        for name,rows in data.items(): (copy/(name+".json")).write_text(json.dumps(rows),encoding="utf8")
        run(ledger_import,copy,"--url",url,"--replace")
    page = b.new_page(viewport=dict(width=1440,height=900)); errors,asked = [],[]; page.on("pageerror",lambda e:errors.append(str(e))); page.on("request",lambda r:asked.append(r.url+" "+(r.post_data or "")))
    page.clock.set_fixed_time("2026-12-30T17:00:00"); fin = page.locator("#fin")
    card = lambda title:fin.locator(".host",has=page.locator("h3",has_text=title)).first; text = lambda title:card(title).inner_text()
    def has(title,*wants): [expect(w in text(title),f"{title}, missing {w!r}: "+text(title)) for w in wants]
    CARDS = ("Left per day","Run rate","Daily spending","Month by month")
    # Without the private settings nothing is known, and each card says so.
    bring(files(extra=EXTRA)); sign_in(page,url); section(page,"Apps","Finance"); card("Run rate").wait_for()
    for title in CARDS: has(title,"Not known","private settings that Atlas sorts your transactions with are missing"); expect("$" not in text(title),"PACEVIEW-4 an amount without settings: "+text(title))
    # The figures by hand. Left: 1,000.00 less 690.00 spent, 7.50 pending and 25.00 to come is 277.50. With today's 17.50 back in, over two days.
    run(ledger_settings,OWNER,"--url",url); page.evaluate("fin.day='';loadFin()"); comes(lambda:"a day" in text("Left per day"),True)
    has("Left per day","$147.50 a day","For each of the 2 days up to Dec 31, 2026, with today.","$130.00 of today’s share is left, after $17.50 today.","$277.50","$1,000.00","$690.00","$7.50","$25.00","From records up to Dec 30, 2026 · today.")
    card("Left per day").locator("summary",has_text="Still to come").click(); has("Left per day","Club <b>with</b> a rather long name","Dec 31, 2026")
    # 28 November to 27 December: 30 days of 10.00, the lamp, the rent and the club. Before it 635.00, 625.00 and 635.00.
    has("Run rate","$715.00 a month","from Nov 28, 2026 to Dec 27, 2026. $1,000.00 came in.","$631.67","$285.00","$368.33","Money out is up $83.33. Money in is steady. Difference is down $83.33, compared with the average of the 3 months before.","$390.00","$325.00","$1,100.00 a month")
    card("Run rate").locator("summary",has_text="The months compared").click(); has("Run rate","Aug 28, 2026 to Sep 27, 2026","$635.00")
    # Five whole months from July: 1,000.00 in each. Out: 635, 635, 625, 635 and 625 with 31 or 30 days, a rent and a club. December so far: 300 + 90 + 300.
    has("Month by month","36.9% kept","$5,000.00 came in and $3,155.00 went out over the last 5 whole months, so $1,845.00 was kept.","Dec 2026\nso far","\t$1,000\t$690\t$310","Nov 2026\t$1,000\t$625\t$375\n37.5%","Jul 2026\t$1,000\t$635\t$365\n36.5%","Loan payments count as money out."); expect("Earlier months" not in text("Month by month") and "left out" not in text("Month by month"),"RECORD-5 months that are not there")
    # 23 to 29 December, and 30 November to 29 December with the lamp.
    has("Daily spending","$10.00 a day","over the 7 days up to Dec 29, 2026","Over 30 days it is $13.00 a day.")
    reading = lambda:card("Daily spending").locator(".reading").inner_text(); plot = card("Daily spending").locator("svg")
    expect(reading()=="Dec 30, 2026 · $10.00 everyday · $7.50 pending","PACEVIEW-3 the first reading: "+reading()); expect(card("Daily spending").locator(".bar").count()==30,"PACEVIEW-3 the bars")
    plot.focus(); [page.keyboard.press("ArrowLeft") for _ in range(10)]; expect(reading()=="Dec 20, 2026 · $100.00 everyday" and plot.get_attribute("aria-valuetext")==reading(),"PACEVIEW-3 by keyboard: "+reading())
    bought = card("Daily spending").locator("summary",has_text="Purchases of that day"); bought.click(); comes(lambda:"Lamp shop" in text("Daily spending"),True); has("Daily spending","Lamp shop","$90.00"); plot.focus(); page.keyboard.press("End"); has("Daily spending","Tea <img src=x onerror=alert(1)>")
    box = plot.bounding_box(); page.mouse.move(box["x"]+box["width"]*4.5/30,box["y"]+40); expect(reading()=="Dec 5, 2026 · $10.00 everyday · $300.00 commitments","PACEVIEW-3 by pointer: "+reading())
    expect(not fin.locator("img,h3 b,.item span b").count(),"PACEVIEW-6 a name becomes part of the page")
    # A redraw keeps the day, the choice and the keyboard. The other chart keeps its own.
    card("Daily spending").get_by_role("button",name="60 days",exact=True).click(); expect(card("Daily spending").locator(".bar").count()==60,"PACEVIEW-3 sixty days"); plot.focus(); page.keyboard.press("Home"); said = reading(); expect(said.startswith("Nov 1, 2026"),"PACEVIEW-3 Home: "+said)
    page.evaluate("fin.keep=true;drawFin()"); expect(reading()==said and page.evaluate("document.activeElement===document.querySelector('.bars svg')"),"PACEVIEW-5 a redraw loses the day or the keyboard: "+reading())
    expect("Lamp shop" not in text("Daily spending") and card("Daily spending").locator("details[open]").count()==1,"PACEVIEW-5 a redraw shuts what was open"); page.evaluate("fin.keep=true")
    page.mouse.move(5,5)
    def every(name):
        for state in (True,False):
            page.evaluate("open=>{for(const n of document.querySelectorAll('#fin details'))n.open=open}",state)
            for width,theme in looks(page,(320,390,768,1440)):
                expect(not sideways(page),f"PACEVIEW-5 {name} {width} {theme} scrolls sideways"); expect(not page.evaluate(SMALL),f"PACEVIEW-5 {name} {width}: too small {page.evaluate(SMALL)}")
                if not state: picture(page,f"pace-{name}-{width}-{theme}")
        page.set_viewport_size(dict(width=1440,height=900))
    card("Daily spending").get_by_role("button",name="30 days",exact=True).click(); every("full")
    # A year of records: seven rows stand open, the earlier ones on demand, and the month the records start in is left out.
    bring(files(since=date(2025,12,10),extra=EXTRA)); page.evaluate("loadFin()"); comes(lambda:"Earlier months" in text("Month by month"),True); has("Month by month","over the last 11 whole months","The records start on Dec 10, 2025, so December 2025 is left out."); expect("Jan 2026" not in text("Month by month"),"RECORD-5 every month stands open")
    card("Month by month").locator("summary",has_text="Earlier months").click(); has("Month by month","Jan 2026"); every("year")
    # Three years, of which 24 months are shown and 12 counted. More went out than came in, and a month without records is marked.
    three = files(since=date(2024,1,1),extra=((9000,"2026-08-20","Lamp shop","posted"),)); rows = three["finance-data"]["transactions"]; three["finance-data"]["transactions"] = {k:t for k,t in rows.items() if t["date"][:7]!="2026-05"}
    bring(three); page.evaluate("loadFin()"); comes(lambda:"more spent than came in" in text("Month by month"),True); has("Month by month","37.9% more spent than came in","over the last 12 whole months","may be incomplete","A month with a mark is not in the percentage","Only the last 24 months are shown.")
    expect("no records" in card("Month by month").locator("details .months").evaluate("n=>n.textContent"),"RECORD-1 a hole is not marked"); every("three-years")
    # Past the limit, and no limit at all.
    bring(files(limit=500,extra=EXTRA)); page.evaluate("loadFin()"); comes(lambda:"over the limit" in text("Left per day"),True); has("Left per day","$197.50 over the limit","Nothing is left of this month’s limit. 2 days to go, with today."); expect("a day" not in text("Left per day").split("\n")[2],"PACEVIEW-1 an amount per day past the limit")
    bring(files(limit=0,extra=EXTRA)); page.evaluate("loadFin()"); comes(lambda:"No monthly limit is set." in text("Left per day"),True); has("Left per day","Not known","set it with Set the limits, on the Budget card"); expect("$" not in text("Left per day"),"PACEVIEW-1 an amount without a limit"); has("Run rate","$715.00")
    # Records that end three days ago: no bar and no 0 for the days after. Ten days ago: nothing is left to say per day.
    bring(files(until=NOW-timedelta(days=3))); page.evaluate("loadFin()"); comes(lambda:"3 days old" in text("Daily spending"),True); has("Daily spending","Nothing is posted yet for the last 3 days."); expect(card("Daily spending").locator(".bar").count()==27 and reading().startswith("Dec 27, 2026"),"PACEVIEW-3 days without records: "+reading())
    plot.focus(); page.keyboard.press("End"); expect(reading()=="Dec 30, 2026 · nothing posted yet","PACEVIEW-3 a day without records: "+reading())
    bring(files(until=NOW-timedelta(days=10))); page.evaluate("loadFin()"); comes(lambda:"10 days old" in text("Left per day"),True); has("Left per day","Not known: The records end on 2026-12-20.","bring newer finance records"); has("Run rate","to Dec 20, 2026","10 days old")
    # Five days of records: no average, no heading, and no month before the first record.
    bring(files(since=NOW-timedelta(days=4))); page.evaluate("loadFin()"); comes(lambda:"do not reach back 7 days" in text("Daily spending"),True); has("Run rate","$20.00 so far","This is not a whole month: the records start on Dec 26, 2026.","Which way it is heading is not known"); expect("a month" not in text("Run rate").split("\n")[1],"PACEVIEW-2 two days called a month"); has("Daily spending","The first 25 days are before the first record."); every("short")
    has("Left per day","Not known: The records start on Dec 26, 2026, after this month began.","older finance records, or wait"); expect("$" not in text("Left per day"),"PACEVIEW-1 a month whose start is missing")
    bring(files(since=NOW-timedelta(days=2))); page.evaluate("loadFin()"); comes(lambda:"The records start on Dec 28, 2026" in text("Run rate"),True); has("Run rate","Not known"); expect("$" not in text("Run rate"),"PACEVIEW-2 zeros of a month that is not here")
    # The limit is not passed when money is only kept back: 750.00 less 690.00 and 7.50 leaves 52.50, for 25.00 to come and a buffer of 200.00.
    tight = files(limit=750,extra=EXTRA); tight["budget-settings"]["safetyBuffer"] = 200; tight["analysis-settings"]["runway"]["monthlyIncome"] = 0; bring(tight); page.evaluate("loadFin()"); comes(lambda:"short" in text("Left per day"),True)
    has("Left per day","$172.50 short","The limit is not passed: $52.50 of it is not spent. What is still to come and your safety buffer need more than that."); expect("over the limit" not in text("Left per day") and "Income you entered" not in text("Run rate"),"PACEVIEW-1 kept back is called spent, or no income is called 0")
    # More came back than was spent today, and a large refund long ago: the average is below 0 and its line stays in the chart.
    # Only a refund to a card lowers the spending.
    back = files(until=NOW-timedelta(days=1),extra=((-40,"2026-12-30","Lamp shop refund","posted"),(-1900,"2026-11-30","Lamp shop refund","posted"))); back["finance-data"]["accounts"]["k"] = dict(back["finance-data"]["accounts"]["a"],id="k",name="Blue card",type="credit",subtype="credit_card",ledger="-50.00")
    for id in ("x0","x1"): back["finance-data"]["transactions"][id]["accountId"] = "k"
    bring(back); page.evaluate("loadFin()"); comes(lambda:"more came back than was spent today" in text("Left per day"),True); has("Left per day","$40.00 more came back than was spent today."); has("Daily spending","Over 30 days it is -$53.33 a day.")
    expect(page.evaluate("(()=>{const y=+document.querySelector('.bar-mean').getAttribute('y1');return y>=0&&y<=150})()"),"PACEVIEW-3 the average is drawn outside the chart")
    # Only a commitment today, and a pending purchase after days without a posted one.
    bring(files(until=NOW-timedelta(days=1),extra=((300,"2026-12-30","Paper room","posted"),))); page.evaluate("loadFin()"); comes(lambda:"of commitments was paid today" in text("Left per day"),True); has("Left per day","Everyday spending today comes to $0.00.","$300.00 of commitments was paid today.")
    bring(files(until=NOW-timedelta(days=4),extra=((7,"2026-12-30","Tea","pending"),))); page.evaluate("loadFin()"); comes(lambda:"4 days old" in text("Daily spending"),True); expect(reading()=="Dec 30, 2026 · nothing posted yet · $7.00 pending","PACEVIEW-3 a pending day: "+reading()); plot.focus(); page.keyboard.press("ArrowLeft"); expect(reading()=="Dec 29, 2026 · nothing posted yet","PACEVIEW-3 a day before a pending one: "+reading())
    # A new month the records do not reach has no whole limit left.
    page.clock.set_fixed_time("2027-01-02T09:00:00"); page.evaluate("finDay()"); comes(lambda:"The records end before January 2027." in text("Left per day"),True); has("Left per day","Not known"); expect("$" not in text("Left per day"),"PACEVIEW-1 a new month without records"); page.clock.set_fixed_time("2026-12-30T17:00:00"); page.evaluate("finDay()")
    # Every control keeps the keyboard, also when the number of doubts above it changes.
    kept = lambda:page.evaluate("(()=>{const n=document.activeElement;return [n.closest('.host')?.querySelector('h3').textContent,n.textContent.replace(/\\d+ things? could/,'could')]})()")
    bring(files(extra=EXTRA)); page.evaluate("fin.keep=true;loadFin()"); comes(lambda:"$147.50" in text("Left per day"),True)
    for title,name in (("Left per day","Still to come this month"),("Run rate","The months compared"),("Run rate","could make this wrong"),("Cash less cards","90 days")):
        card(title).locator("summary,button",has_text=name).focus(); before = kept(); page.evaluate("()=>{const d=JSON.parse(fin.data.records);d['finance-data'].accounts.a.balanceDate=d['finance-data'].accounts.a.balanceDate==='2026-10-01'?'2026-12-30':'2026-10-01';fin.data.records=JSON.stringify(d);fin.keep=true;drawFin()}"); expect(kept()==before and before[0]==title,f"PACEVIEW-5 a redraw moves the keyboard from {before} to {kept()}")
    bring(files(since=NOW-timedelta(days=4))); page.evaluate("loadFin()"); comes(lambda:"do not reach back 7 days" in text("Daily spending"),True)
    # A mistake in this part leaves the rest.
    page.evaluate("()=>{window.held=FinancePace.pace;FinancePace.pace=()=>{throw Error('made to fail')};drawFin()}"); has("Run rate and daily spending","could not be worked out. made to fail"); expect("Net worth" in fin.inner_text() and "$3,000.00" in fin.inner_text(),"PACEVIEW-4 a mistake here empties the page"); page.evaluate("()=>{FinancePace.pace=held}")
    # Signing out leaves nothing, in the page or the browser.
    expect(not any(w in a for a in asked for w in ("Lamp","Paper","Tea")),"PACEVIEW-6 a name leaves the page"); sign_out(page)
    expect(page.evaluate("fin.barAt===null&&fin.bars===30&&!finBox.children.length") and "Paper" not in page.evaluate("JSON.stringify([{...localStorage},{...sessionStorage}])"),"PACEVIEW-6 signing out leaves records"); expect(not errors,str(errors))
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("Finance shows what is left per day, the run rate and each day, at 4 widths in 2 themes")
