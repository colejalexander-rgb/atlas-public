"""UI-01 in Chromium: the app screens on fixtures, and what the page says when something is missing, slow, offline or refused."""
import json, re, sys, tempfile, urllib.request
from datetime import datetime, timedelta, timezone
from browser_case import TOKEN, browser, comes, looks, picture, section, server, sideways, sign_in

SIZES = (320,390,768,1440)
problems = []
def expect(ok,what): problems.append(what) if not ok else None
def ago(hours): return (datetime.now(timezone.utc)-timedelta(hours=hours)).isoformat()
class Api:
    n = 0
    def __init__(self,url): self.url = url
    def post(self,path,**body):
        Api.n += 1
        r = urllib.request.Request(self.url+"/v1/"+path,data=json.dumps(dict(body,request_id=f"u{Api.n}")).encode(),headers={"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
        with urllib.request.urlopen(r,timeout=10) as a: return json.load(a)
    def host(self,id,**payload):
        t = ago(0); self.post("status/report",reading=dict(id=id,kind="host",simulated=True,mode="active",last_attempt="success",last_attempt_at=t,last_success_at=t,max_age_minutes=5,payload=dict(condition="up",**payload)))
def text(page,where="#ws-content"): return page.locator(where).inner_text()
def focus(page): return page.evaluate("document.activeElement.tagName+' '+document.activeElement.textContent.trim().slice(0,40)")
# Hold answers for a path until released, from inside the page, so nothing else waits.
HOLD = """part=>{const real=window.fetch;window.held=[];window.fetch=(...a)=>String(a[0]).endsWith(part)?new Promise(go=>window.held.push(()=>go(real(...a)))):real(...a);
 window.release=()=>{window.fetch=real;window.held.forEach(f=>f())}}"""

def workflows(page,api,b,url):
    api.host("sample-bare"); api.host("sample-good",cpu_pct=0,backup=dict(result="success",completed_at=ago(5),restore_verified=True,restore_at=ago(5)))
    api.host("sample-failed",backup=dict(result="error",completed_at=ago(20))); api.host("sample-old",backup=dict(result="success",completed_at=ago(60))); api.host("sample-off",backup_off=True)
    api.host("sample-ended",backup=dict(result="success",completed_at=ago(5),sign_in_ends=ago(1),sign_in_ended=True))
    page.click("#connect"); page.locator("#hosts h2",has_text="sample-off").wait_for()
    def card(id):
        box = page.locator("#hosts .host",has_text=id+" · sample data"); read = lambda t:box.locator(t).all_text_contents()
        # The four graph tiles say the figure now, and the line under the name says how long it has been up.
        return dict([*zip(read("dt"),read("dd")),*zip(read(".tile>small:first-child"),read(".tile strong")),("Uptime",box.locator(".monitor-head p").inner_text().split(" · ")[1][3:])])
    bare = card("sample-bare"); expect({bare[k] for k in ("CPU","Memory","Disk","Temperature","Uptime","Backup age")}=={"unknown"},f"UI-1 missing sensors: {bare}")
    expect(card("sample-good")["CPU"]=="0%","UI-1 a reading of zero stays zero")
    for id,want in (("sample-good","5 hours"),("sample-failed","20 hours (error)"),("sample-old","60 hours (stale)"),("sample-off","not set up")): expect(card(id)["Backup age"]==want,f"UI-1 backup of {id}: {card(id)['Backup age']}")
    expect(card("sample-ended").get("Google sign-in")=="ended, copies stopped" and "Google sign-in" not in card("sample-good"),f"UI-1 sign-in: {card('sample-ended')}")
    # The owner's apps hold their own records, so the made-up ones and the button that checks them are used with another sign-in.
    other = b.new_page(); sign_in(other,url,api.post("identities",name="sample-reader",scopes=["read"])["token"]); section(other,"Apps","Job Search"); other.get_by_text("Overdue: ",exact=False).first.wait_for(); expect("Due today: " in text(other),"UI-1 follow-ups")
    # 12.8 miles at $0.35 and a $1.25 toll leave 12.50-4.48-1.25=6.77. Over 38 minutes that is 10.69 an hour. $25 an hour needs 4.48+1.25+15.84=21.57.
    api.post("gig/settings",revision=1,hourly_cents=2500,cost_cents=35,extra100=0,goal_cents=50000); section(page,"Apps","GigCheck"); page.get_by_text("Goal $25.00 an hour",exact=False).wait_for()
    for label,value in (("Pay offered, $","12.50"),("Miles to drop off","6.4"),("Miles back","6.4"),("Total minutes with waiting","38"),("Tolls, $","1.25")): page.get_by_label(label).fill(value)
    page.get_by_text("Work it out").click(); page.get_by_text("Below your goal").wait_for(); expect(all(w in text(page) for w in ("Left after costs\n$6.77","$10.69","Ask at least\n$21.57")),"UI-1 offer with the drive back")
    page.get_by_label("Miles back").fill("0"); page.get_by_text("Work it out").click(); page.get_by_text("Below your goal").wait_for(); expect("$9.01" in text(page),"UI-1 leaving out the drive back changes the answer")
    page.get_by_label("Pay offered, $").fill(""); page.get_by_text("Work it out").click(); expect("Pay offered: enter a number above zero" in text(page),"UI-1 an empty offer says what is missing")
    section(other,"Apps","Finance"); seen = text(other); expect(all(w in seen for w in ("Difference\n$0.00","Cash runway","Lowest balance $1,515.00")),"UI-1 finance")
    section(other,"Apps","Job Search"); other.get_by_text("Check sample workflows").click(); other.get_by_text("4 sample shifts · 0 added on replay · 0 bank entries").wait_for(); other.close()

def states(page,url,api,b):
    # Loading: the page must not look empty or finished.
    fresh = b.new_page(); sign_in(fresh,url)
    for name in ("Apps","Development"):
        fresh.evaluate(HOLD,"/v1/"+{"Development":"features"}.get(name,name.lower())); section(fresh,name); fresh.wait_for_timeout(100); expect("Loading" in text(fresh),f"UI-2 loading: {name} shows nothing while it waits"); fresh.evaluate("release()"); fresh.wait_for_timeout(400); expect("Loading" not in text(fresh),f"UI-2 loading: {name} stays on Loading")
    expect("No feature is recorded yet." in text(fresh),"UI-2 empty"); fresh.close()
    # Offline, then back.
    page.route("**/v1/**",lambda r:r.abort()); section(page,"Work"); page.get_by_text("Create sample task").click(); comes(lambda:"Atlas did not answer" in text(page,"#ws-message"),True)
    said = text(page,"#ws-message"); expect("Atlas did not answer" in said and "Failed to fetch" not in said,f"UI-2 offline: an action only says: {said}")
    page.evaluate("checkStatus()"); page.wait_for_timeout(300); expect("cannot be reached" in text(page,"#status") and page.locator("#hosts .host").count()==0,"UI-2 offline status")
    page.unroute("**/v1/**"); page.evaluate("checkStatus()"); page.locator("#hosts .host").first.wait_for(state="attached"); page.get_by_text("Create sample task").click(); page.get_by_text("0 of 5 attempts used",exact=False).wait_for()
    # Stale: another device changed the task.
    t = page.evaluate("overview.tasks[0]"); api.post(f"tasks/{t['id']}/attempt",revision=t["revision"],provider="claude",outcome="failed",evidence="elsewhere"); page.get_by_text("Record sample pass").click()
    expect(comes(lambda:"Stale" in text(page,"#ws-message"),True),"UI-2 stale"); page.click("#connect"); page.get_by_text("1 of 5 attempts used",exact=False).wait_for()
    # The keyboard keeps its place after an action in a section that loads by itself.
    section(page,"Development"); page.get_by_text("Add the JOB-02 sample").click(); page.locator("summary",has_text=re.compile("JOB-02")).click(); page.get_by_text("Reject this commit").wait_for()
    page.evaluate(HOLD,"/v1/features"); page.get_by_text("Reject this commit").focus(); page.keyboard.press("Enter"); page.wait_for_timeout(800); page.evaluate("release()"); page.wait_for_timeout(500)
    expect(not focus(page).startswith("BODY"),"UI-2 keyboard: focus is lost after an action in Features")

def entering(b,url):
    # Today waits for the slowest app. The rest of the page must not: the sign-in goes and every section is there (PAGE-1).
    page = b.new_page(); page.set_default_timeout(8000); page.goto(url); page.evaluate(HOLD,"/v1/ledger/screen"); page.fill("#token",TOKEN); page.click("#connect")
    page.wait_for_function("()=>window.held.length"); page.wait_for_timeout(300)
    expect(not page.locator("#token").is_visible() and page.locator("body.signed").count()==1,"the sign-in form stays while Finance is on its way"); expect("Signed in to Atlas" in text(page,"#ws-message"),"nothing says that the sign-in worked")
    expect("Agent work" in page.evaluate("[...ws.children].filter(n=>n.section==='Usage').map(n=>n.textContent).join()"),"Usage waits for Finance"); page.evaluate("release()"); page.close()

def checks(b,url,api):
    # The check every 30 seconds draws what is new and leaves the rest alone, so the keyboard keeps its place and nothing is read out again (PAGE-2).
    page = b.new_page(); sign_in(page,url); more = {"notices":[]}; stop = page.get_by_text("Stop all work",exact=True)
    def patched(r): a = r.fetch(); d = a.json(); d["alerts"]["notices"] = more["notices"]; r.fulfill(response=a,json=d)
    page.route("**/v1/overview",patched); check = lambda:(page.evaluate("checkStatus()"),page.wait_for_timeout(200))
    check(); page.evaluate("()=>{window.told=0;new MutationObserver(l=>window.told+=l.length).observe(document.querySelector('#status'),{childList:true,subtree:true,characterData:true});document.querySelector('#controls button').first=true}")
    stop.focus(); check(); expect(page.evaluate("document.activeElement.first")==True,"a check without news takes the keyboard from Stop all work"); expect(page.evaluate("window.told")==0,"a check without news draws the status again, so it is read out again")
    api.host("sample-late",cpu_pct=1); check(); expect(page.evaluate("window.told")>0 or page.locator("#hosts h2",has_text="sample-late").count()==1,"a new host is not drawn")
    token = api.post("identities",name="sample-asker",scopes=["read","home"])["token"]; other = b.new_page(); sign_in(other,url,token)
    other.evaluate("api('approvals',{action:'restart',revision:overview.device.revision},true)"); other.wait_for_timeout(300); other.close()
    stop.focus(); check(); page.get_by_text("Deny",exact=True).wait_for(); expect(focus(page)=="BUTTON Stop all work","a new request takes the keyboard from Stop all work: "+focus(page))
    page.get_by_text("Deny",exact=True).focus(); check(); expect(focus(page)=="BUTTON Deny","a check takes the keyboard from Deny: "+focus(page)); page.keyboard.press("Enter"); page.get_by_text("Deny",exact=True).wait_for(state="detached")
    # Two requests wait, or two tasks. After an answer to one the keyboard never lands on the same button of the other, where a second Enter would answer that too.
    askers = [api.post("identities",name=f"sample-asker-{n}",scopes=["read","home"])["token"] for n in (1,2)]
    settled = lambda:(page.wait_for_timeout(50),page.evaluate("document.activeElement!==document.body"))[1]
    for word in ("Deny","Approve for 10 minutes"):
        for token in askers: other = b.new_page(); sign_in(other,url,token); other.evaluate("api('approvals',{action:'restart',revision:overview.device.revision},true)"); other.close()
        mine = page.locator("#controls").get_by_text(word,exact=True); denies = page.locator("#controls").get_by_text("Deny",exact=True); check(); expect(comes(denies.count,2)==2,"two requests do not both wait")
        mine.first.focus(); page.keyboard.press("Enter"); comes(denies.count,1); comes(settled,True); page.wait_for_timeout(200)
        expect(focus(page)!="BUTTON "+word,f"after one answer the keyboard is on {word} of the other request"); page.keyboard.press("Enter"); page.wait_for_timeout(400); expect(denies.count()==1,f"a second Enter after {word} answers the other request too")
        if denies.count(): denies.first.click(); comes(denies.count,0)
    for n in (1,2): api.post("tasks",id=f"job-two-{n}",title=f"Two of a kind {n}")
    page.evaluate("refresh()"); section(page,"Work"); stops = page.locator("#ws-content").get_by_text("Cancel task",exact=True); page.get_by_text("Two of a kind 2").first.wait_for(); many = stops.count()
    stops.first.focus(); page.keyboard.press("Enter"); expect(comes(stops.count,many-1)==many-1,"a task is not cancelled"); comes(settled,True); page.wait_for_timeout(200)
    expect(many>1 and focus(page)!="BUTTON Cancel task","after one task is cancelled the keyboard is on Cancel task of another"); section(page,"Status")
    # A notice that comes in between shows at the next check, not at the next refresh.
    page.get_by_text("No notices yet.").wait_for(); more["notices"] = [dict(at=ago(0),kind="problem",lines=["sample-late: web is stopped"],phones=0)]
    plan = page.get_by_text("Plan 8 hours off for sample-late"); check(); plan.wait_for(); more["notices"] = [dict(more["notices"][0],lines=["sample-late: disk is full"])]; plan.focus(); check()
    expect("sample-late: disk is full" in text(page) and "No notices yet." not in text(page),"a new notice waits for a refresh"); expect(focus(page).startswith("BUTTON Plan 8 hours off for sample-late"),"a new notice takes the keyboard: "+focus(page)); page.close()

def records(page,b,url,api):
    # In words, with an empty state, and the raw rows one tap away.
    section(page,"Development"); expect("Project index" not in text(page),"records: a project index with nothing in it")
    section(page,"Settings"); page.locator("#settings summary",has_text="Activity").click(); expect("recorded event" in text(page) and "[]" not in text(page),"records: the count is not said in words")
    page.get_by_text("View recent events (owner)").click(); page.get_by_text("Recent events, newest first").wait_for(); seen = text(page)
    expect("By owner" in seen and '"seq"' not in seen,"records: events are not in words"); page.get_by_text("As data",exact=True).click(); expect('"seq"' in text(page),"records: the raw rows are gone")
    phone = b.new_page(); sign_in(phone,url,api.post("identities",name="sample-denied",scopes=["read"])["token"]); phone.evaluate("api('audit').catch(()=>{})"); phone.wait_for_timeout(300); phone.close()
    page.get_by_text("View denied requests (owner)").click(); page.get_by_text("Denied requests, newest first").wait_for(); expect("By sample-denied · refused with status 403" in text(page),"records: a denied request does not say who and why")
    api.post("memory",revision=1,project="LONG",note="first line\n"+"x"*300); page.evaluate("refresh()"); page.get_by_text("Recent events, newest first").wait_for(state="detached"); page.get_by_text("Denied requests, newest first").wait_for(state="detached")
    section(page,"Development")
    page.locator("details.fold>summary",has_text="LONG").click(); page.locator(".item",has_text="LONG").locator("summary").click(); page.get_by_text("first line").wait_for()
    page.evaluate("refresh()"); page.get_by_text("first line").wait_for()      # it stays open
    for width,theme in looks(page,SIZES): expect(not sideways(page),f"records {width} {theme} scrolls sideways"); picture(page,f"records-{width}-{theme}")

def denied(url,api,b):
    api.post("memory",revision=1,project="SAMPLE",note="synthetic private note")
    token = api.post("identities",name="sample-phone",scopes=["read","task"])["token"]
    for width,theme in ((390,"dark"),(1440,"dark")):
        page = b.new_page(viewport=dict(width=width,height=844))
        if width==1440: token = api.post("identities",name="sample-desk",scopes=["read","task"])["token"]
        sign_in(page,url,token); section(page,"Development"); page.locator("details.fold>summary",has_text="SAMPLE").click(); page.locator(".item",has_text="SAMPLE").locator("summary").click(); page.get_by_text("synthetic private note",exact=False).wait_for(); picture(page,f"denied-before-{width}")
        api.post(f"identities/{'sample-phone' if width==390 else 'sample-desk'}/revoke"); page.evaluate("checkStatus()"); page.wait_for_timeout(400); picture(page,f"denied-after-{width}")
        expect("synthetic private note" not in page.content(),f"UI-3 denied: private notes stay on the page at {width}"); expect(page.locator("#token").is_visible(),f"UI-2 denied: no way to sign in again at {width}")
        expect("no longer accepted" in text(page,"#ws-message"),f"UI-2 denied: the page says: {text(page,'#ws-message')} {text(page,'#status')}"); page.close()
    # Stopped work is refused, not unreachable. The page keeps its place and recovers.
    token = api.post("identities",name="sample-tablet",scopes=["read"])["token"]; page = b.new_page(); sign_in(page,url,token)
    api.post("controls/stop"); page.evaluate("checkStatus()"); page.wait_for_timeout(300); said = text(page,"#status"); expect("stopped by the owner" in said and "cannot be reached" not in said,f"UI-2 stopped: {said}")
    api.post("controls/resume",revision=2); page.evaluate("checkStatus()"); page.locator("#status").get_by_text("Alert",exact=False).first.wait_for(); page.close()

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    print("Chromium",b.version,"at",SIZES); api,errors = Api(url),[]; page = b.new_page(); page.on("pageerror",lambda e:errors.append(str(e))); sign_in(page,url)
    entering(b,url); workflows(page,api,b,url); states(page,url,api,b); checks(b,url,api); records(page,b,url,api); denied(url,api,b)
    for width,theme in looks(page,SIZES):
        section(page,"Status"); expect(not sideways(page),f"UI-2 {width} {theme} scrolls sideways")
    # The header follows the readings, and forgets them on leaving.
    expect("Sample data" in text(page,"header"),"the header does not say sample data"); page.evaluate("showControls({...overview,live:true})")
    said = text(page,"header"); expect("Live readings" in said and "Sample data" not in said,f"a real reading is called sample data: {said}")
    for width,theme in looks(page,SIZES): expect(not sideways(page),f"{width} {theme}: the live header scrolls sideways")
    page.click("#disconnect"); expect("Sample data" in text(page,"header"),"the live header stays after disconnect"); expect(text(page)=="" and text(page,"#status")=="","UI-3 something stays after disconnect"); expect(not errors,str(errors))
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("Every workflow and state is as expected")
