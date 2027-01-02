"""SPEED-04 in Chromium: how fast each app is useful with years of made-up records, what may not grow, and the page the browser keeps (issue 236).

Strict: the records are read once, the top cards come first, no hidden list is asked for and no answer is over its size.
Loose: on a phone profile each app is useful within LIMIT, tried twice, because GitHub's computers differ."""
import contextlib, gzip, io, json, os, sys, tempfile, time, urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from browser_case import TOKEN, browser, comes, server, sign_in, section, open_app
from playwright.sync_api import TimeoutError
import job_records, ledger_import, ledger_settings

OWNER = Path(__file__).resolve().parent.parent/"apps/finance/owner.sample.json"
ENTRIES, YEARS, POSTINGS = 6000, 5, 8000
# Milliseconds on the phone profile. The target of issue 236 is 700. Shared computers under load took 1100, and the code
# before SPEED-04 took over 2000, so this catches a way back without failing by chance.
LIMIT = 1600
# In thousands of bytes, packed as sent: the page itself and the large answers.
SIZES = {"/":550,"/v1/ledger/screen":300,"/v1/job-search/day":150,"/v1/job-search/looks":150}
# When each app's own content is there.
USEFUL = {"Finance":"[...document.querySelectorAll('#fin h3')].some(n=>n.textContent==='Daily review')",
    "Job Search":"!!document.querySelector('#jobday .jobline-pick,#jobday .jobpick')",
    "GigCheck":"!!document.querySelector('#gig .host')","Burble":"!!bur.data&&!!document.querySelector('#bur p')",
    "Food":"!!eat.data&&!!document.querySelector('#food .tabs')","Shopping":"!!buy.data&&!!document.querySelector('#shopping .tabs')","Income experiments":"!!plans.data&&!!document.querySelector('#plans .host')"}
problems = []
def expect(ok,what): problems.append(what) if not ok else None
today = date.today(); now = datetime.now(timezone.utc)
at = lambda days:(now-timedelta(days=days)).isoformat(timespec="seconds"); key = lambda n:f"{n:012x}"

def records():
    shops = [("Market Lane grocery",41.37),("Paper Shop in the Harbour Arcade",18.05),("Lantern Cafe",23.5),("Water utility",38.4),("Example gym",25),("Corner Fuel Station",36)]
    account = lambda id,name,ledger,**more:{id:dict(dict(id=id,name=name,institution="Example Bank",type="depository",subtype="checking",currency="USD",ledger=ledger,available=ledger,balanceDate=str(today),source="feed"),**more)}
    accounts = account("a","Everyday","3120.55")|account("s","Rainy day","8400.00",subtype="savings")|account("c","Blue card","-642.18",type="credit",subtype="credit_card")
    t = {}
    for n in range(ENTRIES):
        name,cost = shops[n%len(shops)]; id = f"t{n:05}"; day = str(today-timedelta(days=n*365*YEARS//ENTRIES))
        t[id] = dict(id=id,accountId="ac"[n%3>0],amount=f"{cost+n%9:.2f}",date=day,description=f"{name.upper()} {n%50:03}",counterparty=name,category="uncategorized",status="posted")
    for m in range(12*YEARS): t[f"p{m}"] = dict(id=f"p{m}",accountId="a",amount="-2100.00",date=str(today-timedelta(days=12+30*m)),description="Kite Works payroll",status="posted")
    loan = dict(id="l",name="Bicycle loan",lender="Example Lender",apr=4.5,startingBalance=1800,balanceAsOf=str(today-timedelta(days=20)),monthlyPayment=90,matchText="example lender")
    runway = dict(monthlyIncome=0,items=[dict(id="w",name="Water",amount=42,match="water utility",kind="bill",everyMonths=1,dueDay=5,decision="keep")])
    return {"finance-data":dict(accounts=accounts,transactions=t,manualLoans=dict(l=loan),lastSync=at(0)),"analysis-settings":dict(rollingDays=30,runway=runway),"budget-settings":dict(monthlySpendLimit=4000)}

def jobs():
    blank = lambda kind,**given:{**dict.fromkeys(job_records.KINDS[kind].model_fields),**given}
    text = "Pack seeds, label the trays and keep the bench tidy. "*20
    return dict(passes=[],locals=[],decisions=[],
        postings=[blank("postings",id=key(n),source="a",external_id=str(n),company=f"Sample Gardens {n}",title=f"Seed Packer {n}",location="Exampleton",url=f"https://jobs.example.invalid/{n}",description=text,first_seen=at(n%30+1),last_seen=at(1),active=1) for n in range(1,POSTINGS+1)],
        ratings=[blank("ratings",id=key(n),passed=1,rank=float(n%90),rule_components="{}",rule_verdict="maybe",rule_why="[]",rule_why_not="[]",rule_gaps="[]",reasons="[]",scored_at=at(1)) for n in range(1,POSTINGS+1)])

def call(url,path,**body):
    ask = urllib.request.Request(url+"/v1/"+path,json.dumps(body).encode(),{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    with urllib.request.urlopen(ask,timeout=120) as r: return json.load(r)

def fill(url,folder):
    copy = folder/"copy"; copy.mkdir()
    for name,data in records().items(): (copy/(name+".json")).write_text(json.dumps(data),encoding="utf8")
    with contextlib.redirect_stdout(io.StringIO()):
        if ledger_import.main([str(copy),"--url",url]) or ledger_settings.main([str(OWNER),"--url",url]): sys.exit("The made-up finance records did not come in")
    held = jobs(); size = 2000; parts = [{k:v[i:i+size] for k,v in held.items()} for i in range(0,POSTINGS,size)]
    call(url,"job-search/import",request_id="i",import_id="a",as_of=at(0),parts=len(parts),counts={k:len(v) for k,v in held.items()})
    for n,part in enumerate(parts,1): call(url,"job-search/import/part",request_id=f"p{n}",import_id="a",part=n,records=json.dumps(part))
    call(url,"job-search/import/finish",request_id="f",import_id="a")

def sizes(url):
    day = "?day="+str(today)+"&since="+str(today)+"T00:00:00%2B00:00"
    for path,limit in SIZES.items():
        ask = urllib.request.Request(url+path+(day if path.endswith("/day") else ""),headers={"Authorization":"Bearer "+TOKEN,"Accept-Encoding":"gzip"})
        with urllib.request.urlopen(ask,timeout=60) as r: sent,packed = r.read(),r.headers.get("Content-Encoding")=="gzip"
        big = len(sent if packed else gzip.compress(sent))//1000; print(f"{path}: {big} KB packed, limit {limit}")
        expect(big<=limit,f"SPEED-4 {path} is {big} KB packed, over {limit}")

def finance_once(b,url):
    """Today reads the records, and Finance uses what was read."""
    page = b.new_page(viewport=dict(width=390,height=844),bypass_csp=True); errors = []; page.on("pageerror",lambda e:errors.append(str(e)))
    sign_in(page,url,to=None); page.wait_for_function("()=>daily.money!==null",timeout=60000)
    reads = lambda:page.evaluate("FinanceFigures.parts.reads()")
    # What is painted first: the headings in the frame that follows the first card.
    page.evaluate("""()=>{window.first=null;let asked=false;const h=()=>[...document.querySelectorAll('#fin h3')].map(n=>n.textContent)
      new MutationObserver(()=>{if(!asked&&h().includes('Daily review')){asked=true;requestAnimationFrame(()=>first=h())}}).observe(document.body,{childList:true,subtree:true})}""")
    before = reads(); section(page,"Apps"); open_app(page,"Finance")
    titles = lambda:page.evaluate("[...document.querySelectorAll('#fin h3')].map(n=>n.textContent)")
    comes(lambda:"Transactions" in titles(),True,60); first = page.evaluate("first")
    expect(reads()==before,f"SPEED-2 opening Finance read the records {reads()-before} times again")
    top = ("Daily review","How long the cash lasts","Bills due","Budget","Left per day","Run rate","Daily spending"); later = ("Month by month","Net worth","Accounts and cards","Transactions")
    expect(first and all(t in first for t in top) and not any(t in first for t in later),f"SPEED-3 on screen first: {first}")
    expect(all(t in titles() for t in top+later),f"SPEED-3 in the end: {titles()}")
    # Drawn again: the same reading. A changed record: one more.
    page.evaluate("()=>{fin.keep=true;drawFin()}"); expect(reads()==before,"SPEED-2 a redraw reads the records again")
    page.evaluate("()=>{fin.data={...fin.data,records:fin.data.records+' '};fin.keep=true;drawFin()}"); expect(reads()==before+1,f"SPEED-2 a changed record is read {reads()-before} times")
    expect(not errors,str(errors)); page.close()

def timed(b,url,app):
    """Milliseconds from the press to the app's own content, on a phone profile. Nothing worked out before is kept."""
    other = "GigCheck" if app!="GigCheck" else "Food"
    context = b.new_context(viewport=dict(width=390,height=844),bypass_csp=True); page = context.new_page(); errors = []; asked = []; page.on("pageerror",lambda e:errors.append(str(e)))
    sign_in(page,url); page.evaluate("app=>localStorage.atlasApp=app",other); section(page,"Apps"); page.wait_for_function("()=>daily.money!==null",timeout=60000); page.wait_for_timeout(1500)
    slow = context.new_cdp_session(page); slow.send("Network.enable"); slow.send("Network.emulateNetworkConditions",dict(offline=False,latency=60,downloadThroughput=1_250_000,uploadThroughput=1_250_000)); slow.send("Emulation.setCPUThrottlingRate",dict(rate=4))
    page.evaluate("()=>{fin.reading=null;daily.money=null}")
    page.on("request",lambda r:asked.append(r.url))
    page.evaluate("""([app,seen])=>{window.took=null;const there=new Function('return '+seen),start=performance.now()
      const look=()=>{if(took===null&&there())took=performance.now()-start};new MutationObserver(look).observe(document.body,{childList:true,subtree:true})
      ;[...document.querySelectorAll('#apps button')].find(b=>b.textContent===app).click();look()}""",[app,USEFUL[app]])
    page.wait_for_function("()=>took!==null",timeout=60000); took = page.evaluate("took"); page.wait_for_timeout(500)
    if app=="Job Search": expect(not any(a.endswith("/job-search/find") for a in asked),f"SPEED-4 the hidden list was asked for: {asked}")
    expect(not errors,str(errors)); context.close()
    return took

def kept_page(url):
    """OPEN-1. The browser keeps the page and asks whether it changed. Nothing of the owner's stays behind when it is left."""
    for whole in (True,False):
        with browser(whole=whole) as b:
            page = b.new_page(bypass_csp=True); answers = []; errors = []; page.on("pageerror",lambda e:errors.append(str(e)))
            # Each time the page is asked for: the tag of the kept copy, which Atlas answers 304 when it is still the same (test_hardening).
            page.on("request",lambda r:answers.append(r.all_headers().get("if-none-match","")) if r.url.rstrip("/")==url else None)
            private = lambda:page.evaluate("document.body.textContent.includes('Market Lane')||document.body.textContent.includes('Bicycle')")
            def opened():
                sign_in(page,url); page.wait_for_function("()=>daily.money!==null",timeout=60000); section(page,"Apps"); open_app(page,"Finance")
                comes(private,True,60)
            opened(); answers.clear(); page.reload(); expect(len(answers)==1 and answers[0].startswith('"'),f"OPEN-1 a reload does not ask about the kept page: {answers}")
            expect(not private() and page.is_visible("#signin"),"OPEN-1 the records are there after a reload")
            opened(); page.goto(url+"/manifest.webmanifest"); answers.clear(); page.go_back(wait_until="commit")
            # Back shows the kept page without asking Atlas, which may have a newer one. So the page loads itself again.
            try: page.wait_for_function("()=>document.readyState==='complete'&&performance.getEntriesByType('navigation')[0].type==='reload'",timeout=30000)
            except TimeoutError: expect(False,f"OPEN-1 Back shows the kept page and does not ask, with the page kept whole: {whole}")
            page.wait_for_selector("#signin")
            expect(not private(),f"OPEN-1 Back shows the records, with the page kept whole: {whole}")
            if whole:      # what is frozen to come back to holds nothing
                opened(); page.evaluate("()=>dispatchEvent(new PageTransitionEvent('pagehide',{persisted:true}))")
                expect(not private() and page.evaluate("credential===''"),"OPEN-1 a page that is left whole keeps the records")
            expect(not errors,str(errors))

with tempfile.TemporaryDirectory() as d, server(d) as url:
  with browser() as b:
    os.environ["ATLAS_OWNER_TOKEN"] = TOKEN
    fill(url,Path(d)); sizes(url); finance_once(b,url)
    for app in USEFUL:
        took = timed(b,url,app)
        if took>LIMIT: took = min(took,timed(b,url,app))
        print(f"{app}: useful in {took:.0f} ms on the phone profile, limit {LIMIT:.0f}")
        expect(took<=LIMIT,f"SPEED-4 {app} takes {took:.0f} ms, over {LIMIT:.0f}")
  kept_page(url)
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("The apps are useful in time with years of made-up records")
