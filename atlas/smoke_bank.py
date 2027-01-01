"""FIN-06 in Chromium: the bank card on the Finance page, against a pretend bank. Every record and token is made up."""
import json, os, re, sys, tempfile, time, urllib.request
from browser_case import TOKEN, browser, comes, looks, picture, section, server, sideways, sign_in

problems = []
def expect(ok,what): problems.append(what) if not ok else None
SMALL = "[...document.querySelectorAll('#bank button,#bank input,#bank a')].filter(n=>n.offsetParent&&n.getBoundingClientRect().height<44).map(n=>n.textContent||n.type)"
NAMELESS = "[...document.querySelectorAll('#bank input')].filter(n=>!n.labels.length).length"
SECRET = "made-up-setup-token-9f3a"
RECORDS = {"finance-data":dict(accounts={"a":dict(id="a",name="Everyday",institution="Example Bank",type="depository",subtype="checking",currency="USD",ledger="1200.50",balanceDate="2026-12-29")},
    transactions={"t":dict(id="t",accountId="a",amount="4.25",date="2026-12-29",description="Paper Shop",status="posted")},lastSync="2026-12-29T18:00:00.000Z")}
# Times around the page's clock, which stands at 17:00 UTC.
NOW,OLD = "2026-12-30T16:14:00Z","2026-12-28T09:00:00Z"
def status(**more): return dict(dict(connected=False,since=None,last_good=None,last_try=None,running=False,sync_from=None,summary=None),**more)
def joined(**more): return status(**dict(dict(connected=True,since=NOW,last_good=NOW,last_try=dict(at=NOW,ok=True,why=""),summary=dict(accounts=2,added=14,changed=3,removed=1,missing=0,unsupported=0,warnings=[])),**more))

class Bank:
    """Stands in for the routes of atlas/bank.py."""
    def __init__(self): self.state,self.down,self.refuse,self.lose,self.sent,self.gets = status(),False,None,False,[],[]
    def __call__(self,route):
        ask = route.request; what = ask.url.split("/v1/bank")[1]
        answer = lambda data,code=200:route.fulfill(status=code,content_type="application/json",body=json.dumps(data))
        if ask.method=="GET": self.gets.append(time.time()); return answer(dict(detail="broken"),500) if self.down else answer(self.state)
        self.sent.append((what,ask.post_data_json))
        if self.lose: return route.abort()
        if self.refuse: return answer(dict(detail=self.refuse[1]),self.refuse[0])
        if what=="/connect": self.state = joined(last_good=None,last_try=None,summary=None,running=True)
        if what=="/sync": self.state = dict(self.state,running=True)
        if what=="/disconnect": self.state = status()
        answer(self.state)

def send(url,path,**body):
    ask = urllib.request.Request(url+"/v1/"+path,json.dumps(body).encode(),{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    with urllib.request.urlopen(ask,timeout=10) as r: return json.load(r)

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    context = b.new_context(viewport=dict(width=390,height=844),timezone_id="America/New_York"); page = context.new_page()
    errors,logged,asked,screens,outside,more = [],[],[],[],[],[]
    page.on("pageerror",lambda e:errors.append(str(e))); page.on("console",lambda m:logged.append(m.text)); page.on("request",lambda r:asked.append(r.url))
    context.on("request",lambda r:outside.append(r.url) if not r.url.startswith(url) else None)
    bank = Bank(); page.route(re.compile(r"/v1/bank"),bank)
    def screen(route):
        """The real records, with one more row once the pretend sync has brought one."""
        screens.append(1); got = route.fetch(); data = got.json()
        if more:
            files = json.loads(data["records"]); files["finance-data"]["transactions"]["n"] = dict(id="n",accountId="a",amount="6.00",date="2026-12-30",description="Lantern Fair",status="posted"); data["records"] = json.dumps(files)
        route.fulfill(response=got,json=data)
    page.route("**/v1/ledger/screen",screen)
    page.clock.set_fixed_time("2026-12-30T17:00:00Z"); sign_in(page,url)
    card,fin = page.locator("#bank"),page.locator("#fin"); text = lambda:card.inner_text() if card.is_visible() else ""; button = lambda name:card.get_by_role("button",name=name,exact=True); token = card.get_by_label("Setup token")
    again = lambda:(section(page,"Apps","Job Search"),section(page,"Apps","Finance"))
    view = lambda name:page.locator(".apptabs").get_by_text(name,exact=True).click()
    def shows(words):
        ok = comes(lambda:words in text(),True); expect(ok,f"not shown: {words!r} in {text()!r}")
    def every(name,ready=lambda:None):
        for width,theme in looks(page,(320,390,768,1440)):
            ready()
            expect(not sideways(page),f"{name} {width} {theme} scrolls sideways"); expect(not page.evaluate(SMALL),f"{name} {width}: too small {page.evaluate(SMALL)}"); picture(page,f"bank-{name}-{width}-{theme}")
        page.set_viewport_size(dict(width=390,height=844)); expect(not page.evaluate(NAMELESS),f"{name}: a field without a label")
    def reached(*names):
        """Each of these gets the keyboard by Tab alone."""
        page.locator(".apptabs button",has_text="Settings").focus(); seen = []
        for _ in range(12): page.keyboard.press("Tab"); seen.append(page.evaluate("document.activeElement.labels?.[0]?.firstChild.textContent||document.activeElement.textContent"))
        expect(all(n in seen for n in names),f"the keyboard does not reach {names}: {seen}")

    # The bank's status cannot be read: the page is as before.
    bank.down = True; section(page,"Apps","Finance"); fin.get_by_text("No finance records are in Atlas yet").wait_for(); page.wait_for_timeout(300); expect(not card.is_visible() and "Connect your bank" not in fin.inner_text(),"a failed status shows: "+text())
    # A new owner, with no records yet.
    bank.down = False; again(); page.locator(".apptabs").get_by_text("Settings",exact=True).click(); shows("It cannot move money."); expect(token.get_attribute("type")=="password" and token.get_attribute("autocomplete")=="one-time-code","the token field")
    comes(lambda:"Connect your bank under Settings" in fin.inner_text(),True); expect("Connect your bank under Settings" in fin.inner_text(),"the empty page: "+fin.inner_text())
    link = card.get_by_role("link"); expect(link.get_attribute("href")=="https://bridge.simplefin.org" and link.get_attribute("rel")=="noopener noreferrer" and link.get_attribute("target")=="_blank","the link")
    every("not-connected"); reached("Open SimpleFIN Bridge","Setup token","Connect")
    button("Connect").click(); shows("Paste the setup token first."); expect(not bank.sent,"an empty token is sent")
    gone = lambda:page.evaluate("t=>{const all=[location.href,document.title,document.cookie,JSON.stringify({...localStorage}),JSON.stringify({...sessionStorage}),document.documentElement.outerHTML,...[...document.querySelectorAll('input,textarea')].map(n=>n.value),...[...pendingWrites].flat()];return !all.some(x=>x.includes(t))}",SECRET)
    bank.refuse = (400,"That setup token was already used. Make a new one."); token.fill(SECRET); token.press("Enter"); shows("already used"); expect(token.input_value()=="" and gone(),"FIN-06 the token stays after a refusal")
    bank.refuse,bank.lose = None,True; token.fill(SECRET); button("Connect").click(); shows("A setup token works once"); expect(token.input_value()=="" and gone(),"FIN-06 the token stays after a lost answer")
    bank.lose = False; bank.sent.clear(); token.fill("  "+SECRET+"  "); token.press("Enter"); shows("Getting your bank data…")
    what,body = bank.sent[0]; expect(what=="/connect" and body["token"]==SECRET and body["zone"]=="America/New_York" and body.get("request_id") and len(bank.sent)==1,f"what is sent: {bank.sent}")
    expect(token.count()==1 and not token.is_visible() and gone(),"FIN-06 the token is on the page after sending"); expect(page.evaluate("document.activeElement.textContent")=="Sync now","the keyboard after connecting")
    every("running")
    start,before = len(bank.gets),len(screens); page.wait_for_timeout(5000); seen = bank.gets[start:]; expect(2<=len(seen)<=3 and all(1.8<y-x<3 for x,y in zip(seen,seen[1:])),f"not every 2 seconds: {[round(y-x,2) for x,y in zip(seen,seen[1:])]}"); expect(len(screens)==before,"records are read while the sync runs")
    # Done: the records are read once.
    send(url,"ledger/import",request_id="one",records=json.dumps(RECORDS)); bank.state = joined(); shows("Bank data from 11:14 AM today"); shows("Last sync: 2 accounts, 14 new, 3 changed, 1 removed.")
    view("Overview"); fin.get_by_text("Paper Shop").first.wait_for(); seen = len(bank.gets); page.wait_for_timeout(2600); expect(len(screens)==before+1 and len(bank.gets)==seen,f"after the sync: {len(screens)-before} reads of the records, {len(bank.gets)-seen} of the status")
    fin.get_by_text("Sources",exact=True).click(); expect("Atlas adds to these records from your bank." in fin.inner_text() and "does not update by itself" not in fin.inner_text(),"the line on where the records come from: "+fin.inner_text()[:300])
    view("Settings"); every("connected"); reached("Sync now","Disconnect")
    # A sync brings a row while something is typed in the search: the text and the keyboard stay.
    bank.sent.clear(); button("Sync now").click(); shows("Getting your bank data…"); expect(bank.sent[0][0]=="/sync" and button("Sync now").get_attribute("aria-disabled")=="true","the sync button")
    button("Sync now").click(force=True); expect(len(bank.sent)==1,"a second sync is asked for")
    view("Overview"); find = fin.get_by_label("Search by name",exact=False); find.fill("lantern"); find.focus(); more.append(1); bank.state = joined(); comes(lambda:"Lantern Fair" in fin.inner_text(),True)
    expect("Lantern Fair" in fin.inner_text() and find.input_value()=="lantern" and page.evaluate("document.activeElement.type")=="search",f"a redraw loses what was typed: {find.input_value()!r}")
    # A half typed token stays through a look at the status.
    view("Settings"); bank.state = status(); again(); token.fill("half"); token.focus(); page.evaluate("loadBank()"); page.wait_for_timeout(400); expect(token.input_value()=="half" and page.evaluate("document.activeElement.type")=="password","a redraw loses the typed token"); token.fill("")
    # Not yet allowed to sync again, warnings, and a refusal.
    bank.state = joined(sync_from="2026-12-30T17:03:00Z",summary=dict(accounts=3,added=0,changed=0,removed=0,missing=1,unsupported=1,warnings=["Example Bank asks you to sign in again at its own site. "+"x"*120,"One account was left out.","Second Checking: transactions from Dec 28, 2026 to Jan 8, 2027 may be missing."])); again(); shows("Sync can be used again at 12:03 PM."); shows("1 account missing, 1 not supported"); shows("Warning: One account was left out."); shows("Warning: Second Checking: transactions from Dec 28, 2026 to Jan 8, 2027 may be missing.")
    expect(button("Sync now").get_attribute("aria-disabled")=="true","sync before its time"); every("warnings")
    bank.state = joined(); again(); shows("Bank data from"); bank.refuse = (429,"Too many syncs today. Try again tomorrow."); button("Sync now").click(); shows("Too many syncs today."); bank.refuse = None
    # What was not added: closed at first, a list for each account, and an open one stays open through a look at the status.
    say = "First checking: 43 bank transactions left out, as they seem to be here already. If one is missing from your records, it is in this list"
    kept = dict(accounts=2,added=5,changed=0,removed=0,missing=0,unsupported=0,warnings=["Sign in again."],left=[dict(say=say,rows=[f"Nov {n%30+1}, 2026: $1,234.05 out. Here already on Nov {n%30+2}, 2026" for n in range(43)])])
    bank.state = joined(summary=kept); again(); shows(say); lists = card.locator("details:visible"); expect(lists.count()==1 and not lists.locator("li").first.is_visible(),"the list is open at first")
    reached("Sync now","Disconnect"); lists.locator("summary").focus(); page.keyboard.press("Enter"); expect(lists.locator("li").first.is_visible() and lists.locator("li").count()==43,"the keyboard does not open the list")
    page.evaluate("loadBank()"); page.wait_for_timeout(300); expect(lists.locator("li").first.is_visible(),"a look at the status closes the list")
    expect(lists.locator("summary").bounding_box()["height"]>=44,"the list's heading is too small"); every("left-out"); bank.state = joined(); again(); shows("Last sync:"); expect(not lists.count(),"an old list stays")
    # Failed, and old.
    bank.state = joined(last_good=OLD,last_try=dict(at=NOW,ok=False,why="The bank service did not answer.")); again(); shows("The last sync did not work. The bank service did not answer."); shows("Bank data from 4:00 AM on Dec 28, 2026"); shows("more than 24 hours old"); expect(not card.locator("details:visible").count(),"a list of no tries"); expect("Last sync:" not in text(),"old counts beside a failure")
    # Which kind of failure, and the tries before it. An open list stays open, and a failure that is past stays in it.
    bad = dict(at=NOW,ok=False,why="SimpleFIN took too long to answer",took=120); bank.state = joined(last_good=OLD,last_try=dict(bad,why=bad["why"]+". No record was changed"),tries=[bad,dict(at=OLD,ok=True,why=None,took=1)]); again(); shows("SimpleFIN took too long to answer. No record was changed")
    tried = card.locator("details:visible"); tried.locator("summary").focus(); page.keyboard.press("Enter"); shows("SimpleFIN took too long to answer, after 120 seconds"); shows("4:00 AM on Dec 28, 2026: worked, after 1 second"); expect(tried.locator("summary").bounding_box()["height"]>=44,"the tries' heading is too small")
    page.evaluate("loadBank()"); page.wait_for_timeout(300); expect(tried.locator("li").first.is_visible(),"a look at the status closes the tries"); every("tries")
    bank.state = joined(tries=[dict(bad,ok=True,why=None)]); again(); expect(not card.locator("details:visible").count(),"tries that all worked are shown"); bank.state = joined(last_good=OLD,last_try=dict(at=NOW,ok=False,why="The bank service did not answer.")); again(); shows("The bank service did not answer.")
    every("failed"); reached("Try again","Disconnect"); bank.sent.clear(); button("Try again").click(); shows("Getting your bank data…"); expect(bank.sent[0][0]=="/sync","Try again")
    # Leaving Finance stops the asking, by the other app or by another section.
    for leave in (lambda:section(page,"Apps","Job Search"),lambda:section(page,"Status")):
        section(page,"Apps","Finance"); shows("Getting your bank data…"); leave(); page.wait_for_timeout(300); seen = len(bank.gets); page.wait_for_timeout(4500); expect(len(bank.gets)==seen,f"asks after leaving Finance: {len(bank.gets)-seen}")
    section(page,"Apps"); section(page,"Apps","Finance")
    # Finished while nothing failed to be read; a read that fails keeps the card and goes on asking.
    bank.down = True; shows("could not be read again"); expect("Getting your bank data…" in text(),"a lost read empties the card"); bank.down = False; bank.state = joined(); shows("Bank data from 11:14 AM today")
    # Disconnect takes two presses.
    bank.sent.clear(); button("Disconnect").focus(); page.keyboard.press("Enter"); shows("Your records stay."); expect(not bank.sent,"one press disconnects"); every("disconnect",lambda:button("Disconnect").click() if button("Disconnect").count() else None)
    if button("Disconnect").count(): button("Disconnect").click()
    button("Press again to disconnect").focus(); page.keyboard.press("Shift+Tab"); expect(comes(lambda:button("Disconnect").count(),1)==1,"leaving the button keeps it armed")
    button("Disconnect").click(); button("Press again to disconnect").click(); shows("Disconnected. Your records stay."); expect(bank.sent[0][0]=="/disconnect" and token.is_visible() and "$" in fin.inner_text(),"disconnect"); expect(page.evaluate("document.activeElement.type")=="password","the keyboard after disconnecting")
    # Signing out while a sync runs.
    token.fill(SECRET); button("Connect").click(); shows("Getting your bank data…"); bank.state = status(); again(); shows("It cannot move money."); token.fill(SECRET); bank.state = joined(running=True); page.evaluate("loadBank()"); shows("Getting your bank data…")
    page.click("#disconnect"); seen = len(bank.gets); page.wait_for_timeout(2600)
    expect(len(bank.gets)==seen and page.evaluate("bank.data===null&&bank.ui===null&&!bankBox.children.length") and not page.locator("input[autocomplete=one-time-code]").count() and gone(),"signing out leaves the card or goes on asking")
    phone = send(url,"identities",request_id="q",name="phone",scopes=["read"])["token"]; asked.clear(); sign_in(page,url,phone); section(page,"Apps","Finance"); page.wait_for_timeout(300); expect(not card.count() and not any("/v1/bank" in a for a in asked),"another sign-in gets the card")
    expect(not outside,f"outside requests: {outside}"); expect(not any(SECRET in m or SECRET in a for m in logged for a in asked),"the token is logged"); expect(not errors,str(errors))
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("The bank card connects, syncs, fails and disconnects, at 4 widths in 2 themes")
