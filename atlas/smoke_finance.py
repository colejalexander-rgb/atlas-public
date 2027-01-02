"""FIN-05 in Chromium: the owner's finance records come in with the two commands and show with their age, their gaps and a search. Every record is made up."""
import contextlib, io, json, os, re, sys, tempfile, time, urllib.request
from datetime import date, timedelta
from pathlib import Path
from browser_case import TOKEN, browser, comes, looks, picture, section, server, sideways, sign_in
import ledger_import, ledger_settings

OWNER = Path(__file__).resolve().parent.parent/"apps/finance/owner.sample.json"
NOW = date(2026,12,30)
problems = []
def expect(ok,what): problems.append(what) if not ok else None
SMALL = "[...document.querySelectorAll('#fin button,#fin input:not([type=checkbox]),#fin label.tick,#fin select,#fin summary')].filter(n=>n.offsetParent&&n.getBoundingClientRect().height<44).map(n=>n.textContent||n.type)"
# A setting's own name, or a script. Nothing on a card may show one (FIN-18).
INTERNAL = r"\b(?:words|profile|plan)\.[a-zA-Z]|\b(?:words|profile) has\b|\w\.py\b"
NAMELESS = "[...document.querySelectorAll('#fin input,#fin select')].filter(n=>!n.labels.length).length"

def made_up(rows,end=NOW):
    """Accounts, a loan and this many transactions, the last one on the day given. A plus is money out, as in the older app."""
    w = json.loads(OWNER.read_text(encoding="utf8"))["words"]["categories"]; day = lambda n:str(end-timedelta(days=n))
    shops = [("Market Lane grocery",41.37),("Paper Shop with a rather long name in the Harbour Arcade",18.05),(w["dining"][0],23.5),(w["groceries"][0],64.2),(w["leisure"][0],12),("Water utility",38.4),(w["travel"][0],210)]
    account = lambda id,name,ledger,**more:{id:dict(dict(id=id,name=name,institution="Example Bank",type="depository",subtype="checking",currency="USD",ledger=ledger,available=ledger,balanceDate=day(0),source="feed"),**more)}
    accounts = account("a","Everyday","3120.55")|account("s","Rainy day","8400.00",subtype="savings",balanceDate=day(6))|account("c","Blue card","-642.18",type="credit",subtype="credit_card",institution="Imaginary Union")
    t = {}
    for n in range(rows):
        name,cost = shops[n%len(shops)]; id = f"t{n:05}"
        t[id] = dict(id=id,accountId="ac"[n%3>0],amount=f"{cost+n%9:.2f}",date=day(n*400//rows),description=name.upper()+f" {n%50:03}",counterparty=name,category="uncategorized",status="posted")
    t["pay"] = dict(id="pay",accountId="a",amount="-2100.00",date=day(12),description="Kite Works payroll",status="posted"); t["save"] = dict(id="save",accountId="s",amount="-3.10",date=day(2),description="Interest",status="posted")
    t["wait"] = dict(id="wait",accountId="c",amount="7.77",date=day(0),description="Lantern Fair",status="pending")
    loan = dict(id="l",name="Bicycle loan",lender="Example Lender",apr=4.5,startingBalance=1800,balanceAsOf=day(20),monthlyPayment=90,matchText="example lender")
    fixed = lambda id,name,amount,match,**more:dict(dict(id=id,name=name,amount=amount,kind="bill",everyMonths=1,dueDay=5,decision="keep",match=match),**more)
    runway = dict(monthlyIncome=0,items=[fixed("w","Water",42,"water utility"),fixed("g","Gym with a rather long name in the Harbour Arcade",25,"example gym",decision="cancel")])
    return {"finance-data":dict(accounts=accounts,transactions=t,manualLoans=dict(l=loan),lastSync=day(0)+"T18:00:00.000Z"),"analysis-settings":dict(rollingDays=30,expenseCategoryOverrides=dict(t00001="shopping"),runway=runway,manualBills=[dict(id="m",name="Bicycle insurance",amount=1234.56,dueDay=2)]),
        "budget-settings":dict(monthlySpendLimit=4000,categoryBudgets=dict(groceries=150,dining=2000,shopping=500))}
def run(command,*args):
    said = io.StringIO()
    with contextlib.redirect_stdout(said),contextlib.redirect_stderr(said): code = command.main(list(map(str,args)))
    return code,said.getvalue()

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    os.environ["ATLAS_OWNER_TOKEN"] = TOKEN
    copy = Path(d)/"copy"; copy.mkdir()
    def bring(files,*more):
        for name,data in files.items(): (copy/(name+".json")).write_text(json.dumps(data),encoding="utf8")
        code,said = run(ledger_import,copy,"--url",url,*more); expect(code==0 and "read back and matches" in said,"the import: "+said)
    page = b.new_page(viewport=dict(width=390,height=844)); errors,asked,logged = [],[],[]; page.on("pageerror",lambda e:errors.append(str(e))); page.on("console",lambda m:logged.append(m.text)); page.on("request",lambda r:asked.append(r.url+" "+(r.post_data or "")))
    page.clock.set_fixed_time("2026-12-30T17:00:00"); sign_in(page,url); fin = page.locator("#fin"); text = lambda:fin.inner_text(); tag = lambda:page.locator("header .tag").inner_text()
    def every(name):
        page.evaluate("for(const n of document.querySelectorAll('#fin details'))n.open=true")
        for width,theme in looks(page,(320,390,768,1440)): expect(not sideways(page),f"FINVIEW-7 {name} {width} {theme} scrolls sideways"); expect(not page.evaluate(SMALL),f"FINVIEW-7 {name} {width}: too small {page.evaluate(SMALL)}")
        # Forgotten in the same step. The page hears of a closed fold a moment later, and a redraw in between would open it again.
        page.evaluate("()=>{for(const n of document.querySelectorAll('#fin details'))n.open=false; fin.folds.clear()}")
        for width,theme in looks(page,(320,390,768,1440)): picture(page,f"finance-{name}-{width}-{theme}")
        page.set_viewport_size(dict(width=390,height=844)); expect(not page.evaluate(NAMELESS),f"FINVIEW-7 {name}: a field without a label")
    def again(): section(page,"Apps","Job Search"); section(page,"Apps","Finance")
    card = lambda title:fin.locator(".host",has=page.locator("h3",has_text=re.compile(f"^{title}$"))).inner_text()
    # Every card's words, the folded ones too, without the transactions' own text.
    seen_all = lambda:fin.evaluate("n=>[...n.querySelectorAll('.host')].flatMap(h=>{const out=[],walk=document.createTreeWalker(h,NodeFilter.SHOW_TEXT);let t;while(t=walk.nextNode())out.push(t.data);return out}).join(' ')")
    # Nothing here yet.
    section(page,"Apps","Finance"); fin.get_by_text("No finance records are in Atlas yet").wait_for(); expect("$" not in text() and tag()=="Sandbox · Sample data","FINVIEW-3 an empty page: "+text()); every("empty")
    PLANS = ("How long the cash lasts","Bills due","Budget")
    expect(not any(w in text() for w in PLANS),"FIN-04 cards without records: "+text())
    # Records without the private settings.
    bring(made_up(400)); again(); fin.get_by_text("Daily review",exact=True).wait_for(); fin.get_by_text("Sources",exact=True).click(); fin.get_by_text("Copied",exact=False).or_(fin.get_by_text("This is a copy of your older Finance app",exact=False)).first.wait_for()
    expect("Records up to Dec 30, 2026 · today" in text() and "does not update by itself" in text(),"FINVIEW-2 "+text()[:300]); expect("Net worth\nNot known" in text() and "$11,520.55" in text() and "Cash less cards is $10,878.37." in text(),"FINVIEW-4 what is known without settings: "+card("Net worth"))
    expect("Not known: some private settings that Atlas sorts your transactions with are missing" in card("Spending") and "$" not in card("Spending"),"FINVIEW-3 spending without settings: "+card("Spending")); expect("Kite Works payroll" in text(),"FINVIEW-4 the transactions"); [expect("Not known" in card(t) and "private settings that Atlas sorts your transactions with are missing" in card(t) and "$" not in card(t),f"FIN-04 {t} without settings: "+card(t)) for t in PLANS]; expect(tag().endswith("except Finance"),"FINVIEW-5 the header: "+tag()); expect(not re.search(INTERNAL,seen_all()),"ASK-4 without settings: "+str(re.findall(INTERNAL,seen_all()))); every("no-settings")
    # With them, and the figures by hand: 3,120.55 + 8,400.00 - 642.18 - 1,800.00.
    code,said = run(ledger_settings,OWNER,"--url",url); expect(code==0 and re.search(r"Stored \d+ settings and read them back",said) and not any(w in said for w in ("feldspar","beryl")),"FINVIEW-4 the settings: "+said)
    again(); fin.get_by_text("$9,078.37").first.wait_for(); seen = text(); expect("Bicycle loan" in seen and "$1,800.00" in seen and "Everyday" in card("Accounts and cards") and "6 days old" in card("Accounts and cards"),"FINVIEW-1 the accounts: "+card("Accounts and cards"))
    own = page.evaluate("""()=>{const f=FinanceFigures.figures(fin.files,JSON.parse(fin.data.settings),{now:new Date()});return [f.month.value.headline,f.lastMonth.value.headline,f.lastMonth.value.range.start,f.lastMonth.value.range.end]}""")
    money = lambda v:f"${v:,.2f}"; expect(own[2:]==["2026-11-01","2026-11-30"] and all(money(v) in card("Spending") for v in own[:2]) and own[1]>0,f"FINVIEW-1 the two months {own}: "+card("Spending"))
    # The same months added up here, from the rows: everything the made-up shops took, but for the hotel, which is work travel in the sample settings.
    records = made_up(400)["finance-data"]["transactions"].values(); hotel = json.loads(OWNER.read_text(encoding="utf8"))["words"]["categories"]["travel"][0]
    for month,v in zip(("2026-12","2026-11"),own): expect(round(sum(float(t["amount"]) for t in records if t["date"][:7]==month and t["status"]=="posted" and float(t["amount"])>0 and t["counterparty"]!=hotel)-v,2)==0,f"FINVIEW-1 {month} adds up to another sum than {v}")
    expect("things could make this wrong" in card("Net worth") or "thing could make this wrong" in card("Net worth"),"FINVIEW-3 the doubts: "+card("Net worth")); expect(" of cash and cards comes from " in card("Net worth") and "old or undated balance" in card("Net worth"),"FINVIEW-3 how much rests on old balances: "+card("Net worth")); expect("6 days old" in card("Needs attention") and "This list does not check yet: work trips" in card("Needs attention"),"FINVIEW-1 attention: "+card("Needs attention"))
    every("full")
    # Bills, budget and how long the cash lasts, below the two top figures, with their age and their gaps.
    cash,due,budget = (card(t) for t in PLANS)
    expect(all(w in cash for w in ("As it is","After planned cancellations","Bills and loans only","2028","months","could make this wrong","From records up to Dec 30, 2026 · today.")),"FIN-04 how long: "+cash)
    expect(all(w in due for w in ("Bicycle insurance","$1,234.56","in 3 days","a month.","From records up to")),"FIN-04 bills: "+due)
    expect(all(w in budget for w in ("this month","Free to spend this week","Categories with a limit","From records up to")),"FIN-04 budget: "+budget)
    expect(text().index("Daily review")<text().index("How long the cash lasts")<text().index("Net worth")<text().index("Accounts and cards"),"FIN-04 the order of the cards")
    expect(not fin.locator(".host",has=page.locator("h3",has_text=re.compile("^Missed payments$"))).count(),"FIN-04 a card for no missed payment")
    doubts = fin.locator(".host",has=page.locator("h3",has_text=re.compile("^How long the cash lasts$"))).locator("details").first; doubts.locator("summary").focus(); page.keyboard.press("Enter")
    expect(doubts.get_attribute("open") is not None and "was never seen in the records" in doubts.inner_text(),"FIN-04 the doubts by keyboard: "+doubts.inner_text()); page.keyboard.press("Enter")
    for width,theme in looks(page,(390,1440)):
        page.locator("#fin h3",has_text=re.compile("^How long the cash lasts$")).scroll_into_view_if_needed()
        if folder := os.getenv("ATLAS_SHOTS"): page.locator("#fin .split").nth(1).screenshot(path=f"{folder}/plan-top-{width}-{theme}.png"); page.locator("#fin .split").nth(2).screenshot(path=f"{folder}/plan-budget-{width}-{theme}.png")
    page.set_viewport_size(dict(width=390,height=844))
    # Search and month.
    rows = fin.locator(".host",has=page.locator("h3",has_text=re.compile("^Transactions$"))); count = lambda:rows.locator("[role=status]").inner_text(); expect(count()=="403 transactions, newest first. The first 50 are shown.",count()); rows.get_by_text("Show more").click(); expect(rows.locator(".item").count()==100,"Show more")
    find = fin.get_by_label("Search by name",exact=False); find.fill("KITE payroll"); comes(count,"1 transaction, newest first."); expect(count()=="1 transaction, newest first." and "$2,100.00" in rows.inner_text(),"FINVIEW-1 the search: "+rows.inner_text()); find.fill("2,100.00"); expect(comes(count,"1 transaction, newest first.")=="1 transaction, newest first.","a search for an amount")
    find.fill("lantern"); comes(lambda:"Lantern Fair" in rows.inner_text(),True); expect("-$7.77" in rows.inner_text() and "pending, not counted" in rows.inner_text(),"a pending row: "+rows.inner_text())
    find.fill(""); fin.get_by_label(re.compile("^Month(?!ly)")).select_option(label="November 2026"); expected = sum(t["date"].startswith("2026-11") for t in records); expect(comes(lambda:count().split()[0],str(expected))==str(expected),"FINVIEW-1 the month filter: "+count()); find.fill("zzz"); expect(comes(count,"0 transactions, newest first.")=="0 transactions, newest first.","nothing found"); picture(page,"finance-search")
    # The same records again keep what was typed. A lost connection keeps the page and says so.
    page.evaluate("loadFin()"); page.wait_for_timeout(300); expect(find.input_value()=="zzz","reading the same records again empties the search")
    page.route("**/v1/ledger/screen",lambda r:r.abort()); page.evaluate("loadFin()"); fin.get_by_text("Atlas could not be read again",exact=False).wait_for(); expect("$9,078.37" in text(),"a lost connection empties the page"); page.unroute("**/v1/ledger/screen")
    # Left open into a month the records do not reach.
    page.clock.set_fixed_time("2027-01-05T09:00:00"); page.evaluate("finDay()"); fin.get_by_text("6 days old",exact=False).filter(visible=True).first.wait_for(); seen = card("Spending"); expect("All spending\tNot known\t$" in seen and "The records end before January 2027." in seen and "All spending\tNot known\t$0.00" not in seen,"FINVIEW-2 a month without records: "+seen); expect("Last sync was" in card("Needs attention"),"FINVIEW-3 an old sync"); every("old")
    expect("Not known: The records end before January 2027." in card("Budget") and "$" not in card("Budget") and all("6 days old" in card(t) for t in PLANS) and "could make this wrong" in card("Bills due"),"FIN-04 old records: "+card("Budget")+card("Bills due"))
    # The newest row is from 30 December. Seven days on the figures still stand, a day later they do not.
    for day,old in (("2027-01-06",7),("2027-01-07",8),("2027-02-28",60)):
        page.clock.set_fixed_time(day+"T09:00:00"); page.evaluate("finDay()"); comes(lambda:f"{old} days old" in card("Bills due"),True); cash,due = card("How long the cash lasts"),card("Bills due")
        if old==7: expect("months" in cash and "$" in due and "Not known" not in cash+due,f"FIN-04 {old} days old: "+cash+due); continue
        for seen in (cash,due): expect(all(w in seen for w in ("Not known: The records end on Dec 30, 2026.","bring newer finance records into Atlas",f"{old} days old")) and not any(w in seen for w in ("$","months","None found","ledger_import")),f"FIN-04 {old} days old: "+seen)
        every(f"records-{old}-days-old")
    page.clock.set_fixed_time("2026-12-30T17:00:00")
    # Only a pending row in the new month, and later no row at all in the month before.
    waits = made_up(400); waits["finance-data"]["transactions"]["wait"]["date"] = "2027-01-04"; bring(waits,"--replace"); page.clock.set_fixed_time("2027-01-05T09:00:00"); again(); comes(lambda:"-$7.77" in text() and "Jan 4, 2027" in text(),True); seen = card("Spending")
    expect("All spending\tNot known\t$" in seen and "Not known: The records end before January 2027." in seen and "Records through Dec 30, 2026" in text(),"FINVIEW-2 a month with a pending row only: "+seen)
    gap = made_up(400); gap["finance-data"]["transactions"] = {k:t for k,t in gap["finance-data"]["transactions"].items() if t["date"][:7]!="2026-11"}; bring(gap,"--replace"); page.clock.set_fixed_time("2026-12-30T17:00:00"); again(); comes(lambda:"No posted transaction is in November 2026." in card("Spending"),True); seen = card("Spending")
    expect(re.search(r"All spending\t\$[0-9.,]+\tNot known",seen) and "No posted transaction is in November 2026." in seen,"FINVIEW-2 an empty month before: "+seen)
    # A payment that came every month and stopped is missed.
    late = made_up(400); lender = json.loads(OWNER.read_text(encoding="utf8"))["words"]["lenders"][0]
    late["finance-data"]["transactions"].update({f"m{i}":dict(late["finance-data"]["transactions"]["t00001"],id=f"m{i}",accountId="a",accountSubtype="checking",amount="55.00",date=day,description=lender,counterparty=lender,status="posted") for i,day in enumerate(("2026-09-14","2026-10-14","2026-11-14"))})
    bring(late,"--replace"); again(); comes(lambda:"payment seen since 2026-11-14" in card("Needs attention"),True); expect(f"No {lender} payment seen since 2026-11-14" in card("Needs attention"),"PLAN-8 a missed payment: "+card("Needs attention"))
    expect("1 payment looks missed" in card("Missed payments") and text().count("payment seen since 2026-11-14")==1,"FIN-04 a missed payment is counted once and listed once: "+card("Missed payments"))
    # No commitments and no limit, and then one private list short: each says why and what would make it known.
    bare = made_up(400); del bare["analysis-settings"]["runway"]; bare["budget-settings"] = {}; bring(bare,"--replace"); again(); comes(lambda:"No commitments are entered." in text(),True)
    expect("under Monthly income and commitments" in card("How long the cash lasts") and "Not known: No monthly limit is set." in card("Budget") and "set it with Set the limits" in card("Budget") and "$1,234.56" in card("Bills due"),"FIN-04 nothing entered: "+card("How long the cash lasts")+card("Budget")); every("nothing-entered")
    short = json.loads(OWNER.read_text(encoding="utf8")); del short["plan"]["unlistedCards"]; one = Path(d)/"short.json"; one.write_text(json.dumps(short)); code,said = run(ledger_settings,one,"--url",url); expect(code==0,"the command: "+said)
    bring(made_up(400),"--replace"); again(); comes(lambda:"private setting is missing" in text(),True); expect("Atlas needs your answer to a question on this card" in card("How long the cash lasts") and "Do any of your cards leave purchases out" in card("How long the cash lasts") and "Is any of these not a bill?" not in card("How long the cash lasts") and "this month" in card("Budget"),"FIN-04 a missing setting: "+card("How long the cash lasts")); expect(not re.search(INTERNAL,seen_all()),"ASK-4 one missing: "+str(re.findall(INTERNAL,seen_all()))); run(ledger_settings,OWNER,"--url",url)
    everything = json.loads(OWNER.read_text(encoding="utf8"))
    for part,key in [(part,key) for part,held in everything.items() for key in held]:
        less = json.loads(json.dumps(everything)); del less[part][key]; one.write_text(json.dumps(less)); code,said = run(ledger_settings,one,"--url",url); expect(code==0,f"the command without {part}.{key}: "+said)
        again(); comes(lambda:"Daily review" in text() and "Working out" not in text(),True); found = re.findall(INTERNAL,seen_all()); expect(not found,f"ASK-4 without {part}.{key}: {found}")
    run(ledger_settings,OWNER,"--url",url)
    # A card paid too much, and names that turn the reading direction.
    odd = made_up(20); odd["finance-data"]["accounts"]["c"].update(ledger="642.18",name="Blue\u202ecard"); odd["finance-data"]["transactions"]["t00001"]["counterparty"] = "Turned\u202eshop"; bring(odd,"--replace"); again(); fin.get_by_text("paid too much",exact=False).first.wait_for(state="attached")
    for title in ("Net worth","Accounts and cards"): expect("is a credit, but it is counted as owed" in fin.locator(".host",has=page.locator("h3",has_text=re.compile(f"^{title}$"))).evaluate("n=>n.textContent"),"FINVIEW-3 a card with a credit: "+title)
    turned = page.evaluate("""()=>{const out=[],walk=document.createTreeWalker(document.querySelector('#fin'),NodeFilter.SHOW_TEXT);let n;while(n=walk.nextNode())for(const w of ['Shopping','balance of','paid too much']){const at=n.data.indexOf(w);if(at<0||!n.parentElement.offsetParent)continue;const x=i=>{const r=document.createRange();r.setStart(n,i);r.setEnd(n,i+1);return r.getBoundingClientRect()},a=x(at),b=x(at+w.length-1);if(a.width&&b.width&&Math.abs(a.top-b.top)<4)out.push([w,a.left<b.left])}return out}""")
    expect({w for w,_ in turned}=={"Shopping","balance of","paid too much"} and all(ok for _,ok in turned),f"a name turns the words after it: {turned}")
    # Settings figures.js refuses. The command stops them, so they are sent past it.
    bad = json.loads(OWNER.read_text(encoding="utf8")); bad["words"]["neeeds"] = ["made up"]; wrong = Path(d)/"bad.json"; wrong.write_text(json.dumps(bad)); code,said = run(ledger_settings,wrong,"--url",url); expect(code==1 and "neeeds" in said,"the command takes a bad file: "+said)
    ask = urllib.request.Request(url+"/v1/ledger/settings",json.dumps(dict(request_id="bad",settings=json.dumps(bad))).encode(),{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"}); urllib.request.urlopen(ask,timeout=10).close()
    again(); fin.get_by_text("Your private settings are not used",exact=False).wait_for(); expect("neeeds" not in text() and "$11,520.55" in text() and not re.search(INTERNAL,seen_all()),"FINVIEW-4 a refused setting: "+text()[:400])
    section(page,"Today"); comes(lambda:"Reading" not in page.locator("#ws-content").inner_text(),True); page.wait_for_timeout(500); seen = page.locator("#ws-content").inner_text(); expect(not re.search(INTERNAL,seen),"ASK-4 Today with refused settings: "+seen[:900]); section(page,"Apps","Finance")
    # A mistake in the part for bills and runway takes nothing off the page.
    half = {**json.loads(OWNER.read_text(encoding="utf8")),"plan":{"neverBil":["made up"],"unlistedCards":["card"]}}
    ask = urllib.request.Request(url+"/v1/ledger/settings",json.dumps(dict(request_id="half",settings=json.dumps(half))).encode(),{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"}); urllib.request.urlopen(ask,timeout=10).close()
    again(); comes(lambda:"are not used" in text(),False); expect("are not used" not in text() and not re.search(r"All spending\tNot known",card("Spending")),"PLAN-3 a mistake in plan: "+text()[:400])
    # A hostile name is text.
    evil = made_up(20); evil["finance-data"]["transactions"]["t00000"]["counterparty"] = "<img src=x onerror=alert(1)><script>1</script>"; run(ledger_settings,OWNER,"--url",url); bring(evil,"--replace"); again(); fin.get_by_text("<img src=x",exact=False).first.wait_for(); expect(not fin.locator("img,script").count(),"a name becomes part of the page")
    # A few thousand rows on a slow phone.
    bring(made_up(5000),"--replace"); slow = page.context.new_cdp_session(page); slow.send("Emulation.setCPUThrottlingRate",dict(rate=4)); took = 99
    for _ in range(2):      # GitHub's computers are shared. Only what is slow twice is slow.
        if took>=3: started = time.time(); again(); fin.get_by_text("5003 transactions",exact=False).wait_for(timeout=30000); took = time.time()-started; print(f"{took:.1f} s")
    print(f"5,000 transactions in {took:.1f} s, four times slower"); expect(took<3,f"FINVIEW-7 5,000 transactions take {took:.1f} s")
    find.fill("harbour 0"); started = time.time(); comes(lambda:"5003" in count(),False); expect(time.time()-started<1.5,"the search is slow"); slow.send("Emulation.setCPUThrottlingRate",dict(rate=1))
    # Nothing of it is kept or sent, and signing out removes it.
    kept = page.evaluate("JSON.stringify([location.href,document.title,{...localStorage},{...sessionStorage},document.cookie])"); expect(not any(w in kept for w in ("$","harbour","Everyday","Blue card")),"FINVIEW-5 kept in the browser: "+kept)
    expect(not any(w in a for a in asked for w in ("harbour","KITE","lantern","Everyday")),"FINVIEW-5 the search leaves the page"); page.click("#disconnect")
    expect(page.evaluate("fin.data===null&&fin.files===null&&!finBox.children.length") and "$" not in page.locator("#workspace").inner_text() and "Everyday" not in page.content().split("<script>")[0] and tag()=="Sandbox · Sample data","FINVIEW-5 signing out leaves records on the page")
    ask = urllib.request.Request(url+"/v1/identities",json.dumps(dict(request_id="p",name="phone",scopes=["read"])).encode(),{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    with urllib.request.urlopen(ask,timeout=10) as r: token = json.load(r)["token"]
    asked.clear(); sign_in(page,url,token); section(page,"Apps","Finance"); page.get_by_text("Only the owner’s sign-in shows the real records.",exact=False).wait_for(); expect("Calculated balance" in page.locator("#ws-content").inner_text() and not fin.count() and not any("ledger" in a for a in asked),"FINVIEW-5 another sign-in")
    expect(not any(w in m for m in logged for w in ("Everyday","harbour","$","GROCERY")),f"FINVIEW-5 the console: {logged}"); expect(not errors,str(errors))
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("Finance shows the owner's copy with its age and its gaps, at 4 widths in 2 themes")
