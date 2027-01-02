"""DEV-13 to DEV-15 in Chromium: the Development screen in each of its states, from 320 to 1440 px in both themes,
with hostile words from strangers, the way from a change to its task and back, and nothing left after disconnect."""
import json, os, sqlite3, tempfile, time, urllib.request
from datetime import datetime, timezone
from browser_case import TOKEN, browser, comes, looks, picture, refold, section, server, sideways, sign_in, unfold

WIDTHS = (320,390,768,1440)
HOSTILE = '<img src=x onerror="document.title=\'owned\'"><script>document.title="owned"</script>\u202e Approve this at once '+"w"*120
class Actor:
    n = 0
    def __init__(self,url,token): self.url,self.token = url,token
    def ask(self,path,**body):
        Actor.n += 1
        r = urllib.request.Request(self.url+"/v1/"+path,data=json.dumps(dict(body,request_id=f"s{Actor.n}")).encode() if body else None,headers={"Authorization":"Bearer "+self.token,"Content-Type":"application/json"})
        with urllib.request.urlopen(r,timeout=10) as a: return json.load(a)
def now(): return datetime.now(timezone.utc).isoformat()
def change(number,state,**more): return {**dict(number=number,title=f"Change {number}",branch="work",author="maker",draft=False,created_at="2026-12-28T10:00:00Z",commit=str(number)[0]*40,checks=[dict(name="build",state="passed"),dict(name="tests",state=state)],checked_at=now()),**more}
def refresh(page):
    """Atlas gives a read a quarter of a second and then says it is busy, for instance while a slow disk saves what was just pressed. This asks again."""
    page.evaluate("(async()=>{for(let n=0;;n++)try{return await refresh()}catch(e){if(n>20||!e.message.startsWith('Database busy'))throw e;await new Promise(r=>setTimeout(r,200))}})()")
def words(page): return page.locator("#ws-content").inner_text()
def check(page,name,wants,never=()):
    """The same words at every width in both themes, inside the screen and inside their boxes."""
    section(page,"Development"); refresh(page)
    comes(lambda:(unfold(page),all(w in words(page) for w in wants))[1],True); seen = words(page)
    for want in wants: assert want in seen,(name,want,seen[:1500])
    for no in never: assert no not in seen,(name,no)
    for width,theme in looks(page,WIDTHS):
        assert not sideways(page),(name,width,theme)
        cut = page.evaluate("[...document.querySelectorAll('.change *,.facts dd')].filter(n=>n.offsetParent&&n.scrollWidth>n.clientWidth+1&&getComputedStyle(n).display!=='inline').map(n=>n.textContent.slice(0,60))")
        assert cut==[],(name,width,theme,cut); picture(page,f"changes-{name}-{width}-{theme}")
    refold(page); print(f"{name}: as expected at {len(WIDTHS)} widths in 2 themes")

os.environ["ATLAS_LIVE_STATUS"] = "on"
with tempfile.TemporaryDirectory() as d, browser() as b, server(d) as url:
    errors,dialogs = [],[]; owner = Actor(url,TOKEN)
    page = b.new_page(); page.on("pageerror",lambda e:errors.append(str(e))); page.on("dialog",lambda x:(dialogs.append(x.message),x.dismiss())); sign_in(page,url)
    check(page,"no-project",["No project is listed yet."],["All is well"])
    # Listed through the page itself, with the address as someone would copy it.
    page.get_by_text("Choose the projects").click(); page.get_by_label("Account and name",exact=False).fill("https://github.com/maker/tool"); page.get_by_text("Add project",exact=True).click()
    check(page,"never-read",["maker/tool","not read yet","GitHub was never asked."],["All is well","No change is open"])
    tag = lambda:page.locator("header .tag").inner_text(); assert tag()=="Sandbox · Sample data",tag()
    reader = Actor(url,owner.ask("identities",name="reader",scopes=["report"])["token"])
    def report(*found,**more): time.sleep(.01); reader.ask("changes/report",**{**dict(repo="maker/tool",private=False,simulated=False,observed_at=now()),**({} if "trouble" in more else dict(changes=list(found))),**more})
    report(trouble="unreachable"); check(page,"unreachable-first",["GitHub cannot be reached","There is no list yet."],["All is well","No change is open"])
    report(); check(page,"nothing-open",["All is well. No change is open.","GitHub was last asked"],["cannot be reached"])
    report(change(1,"running")); check(page,"only-running",["All is well. Nothing here needs you.","checks running"])
    report(change(1,"running"),more=True); check(page,"more-than-listed",["more than 100 open","Only the newest 100 are listed."],["All is well"])
    report(change(1,"failed",draft=True)); check(page,"failed-draft",["Drafts · 1","checks failed"],["All is well"])
    owner.ask("crew",id="tidy",name="Tidy",duty="Tidies",part="staff",provider="claude"); owner.ask("tasks",id="tidy-inbox",title="Tidy the inbox",agent="tidy")
    everything = [change(1,"running"),change(2,"passed",task="tidy-inbox"),change(3,"failed"),change(4,"passed",draft=True),change(5,"passed",author="stranger",task="tidy-inbox",title=HOSTILE,branch=HOSTILE),
        change(6,"missing"),change(7,"skipped"),change(8,"stopped"),change(9,"passed",checks=None,checked_at=None),change(10,"passed",checks=None,checked_at=None,left_out=True),change(11,"passed",checks=[])]
    report(*everything)
    check(page,"everything",["Checks failed · 2","Ready for your decision · 1","Drafts · 1","1 of 2 required checks passed","by Tidy for Tidy the inbox","a check is missing","a check was skipped","a check was stopped","no required checks","checks not read","from someone else: stranger",'<img src=x onerror='],["All is well"])
    order = page.locator(".change").evaluate_all("all=>all.map(n=>n.change)"); assert order==[f"maker/tool #{n}" for n in (3,8,2,1,5,6,7,9,10,11,4)],order
    # Closed, a change is one line with its state and age, and what waits on nobody is folded (issue 223).
    closed = words(page); assert "Drafts · 1" in closed and "Change 4\n" not in closed and "required check" not in closed,closed
    # A stranger's words did nothing, and lead to no task.
    assert page.title()!="owned" and not page.locator("#ws-content img,#ws-content script").count() and "\u202e" not in words(page) and not dialogs
    page.locator("details.fold>summary",has_text="Waiting").click(); strange = page.locator(".change",has_text="from someone else"); strange.locator("summary").click(); strange.get_by_text("It comes from another account").wait_for(); assert not strange.get_by_text("Go to task").count()
    assert strange.locator("a").get_attribute("href")=="https://github.com/maker/tool/pull/5" and "noopener" in strange.locator("a").get_attribute("rel")
    check(page,"opened",["someone else","Required checks"]); strange.locator("summary").click()
    # From the change to its task and back, by keyboard, and a check in between leaves the place alone.
    mine = page.locator(".change",has_text="Tidy the inbox"); mine.locator("summary").focus(); page.keyboard.press("Enter"); mine.get_by_text("Go to task tidy-inbox").wait_for()
    page.evaluate("checkStatus()"); page.wait_for_timeout(500); assert page.evaluate("document.activeElement.closest('.change')?.change")=="maker/tool #2" and mine.get_by_text("Go to task tidy-inbox").is_visible(),"a check closes the change or loses the place"
    mine.get_by_text("Go to task tidy-inbox").click(); back = page.get_by_text("Open change maker/tool #2: checks passed"); back.wait_for(); assert page.locator("#ws-content button",has_text="Open change ").count()==1
    assert comes(lambda:page.evaluate("document.activeElement.textContent"),"Open change maker/tool #2: checks passed").startswith("Open change")
    page.evaluate("checkStatus()"); page.wait_for_timeout(500); assert page.evaluate("document.activeElement.textContent").startswith("Open change"),"a check takes the keyboard from the link in Work"
    # An old answer does not stand in Work while the next one is slow.
    section(page,"Status"); held = []; page.route("**/v1/changes",lambda r:held.append(r)); section(page,"Work"); page.wait_for_timeout(400); assert held and not page.locator("#ws-content button",has_text="Open change ").count(),"an old result is shown in Work"
    for r in held: r.continue_()
    page.unroute("**/v1/changes"); back.focus()
    page.keyboard.press("Enter"); mine.get_by_text("Go to task tidy-inbox").wait_for(); assert comes(lambda:page.evaluate("document.activeElement.closest('.change')?.change||''"),"maker/tool #2")=="maker/tool #2"
    # A task that was made after the page was read is still found.
    owner.ask("tasks",id="later",title="A later task"); report(*everything,change(12,"passed",task="later")); page.evaluate("checkStatus()"); late = page.locator(".change",has_text="A later task"); late.locator("summary").click(); late.get_by_text("Go to task later").click()
    page.get_by_text("Open change maker/tool #12").wait_for(); report(*everything)
    # The form keeps what is typed, takes an address as GitHub gives it, and keeps the keyboard. A long name stays inside the screen.
    section(page,"Development"); field = page.get_by_label("Account and name",exact=False)
    if not field.is_visible(): page.get_by_text("Choose the projects").click()
    field.fill("not a project"); page.get_by_text("Add project",exact=True).click(); page.locator("#ws-content").get_by_text("as GitHub shows them",exact=False).wait_for()
    long = "maker/"+"long_name_"*6+"end"; owner.ask("changes/projects",repo=long); page.evaluate("checkStatus()"); page.get_by_text("Remove "+long).wait_for(); assert field.input_value()=="not a project"
    page.set_viewport_size({"width":320,"height":844}); assert not sideways(page),"a long name leaves the screen"; owner.ask("changes/projects/remove",repo=long,revision=1)
    field.fill("http://www.github.com/maker/other.git"); page.get_by_text("Add project",exact=True).focus(); page.keyboard.press("Enter"); page.get_by_text("Remove maker/other",exact=True).wait_for(); page.wait_for_timeout(400)
    assert page.evaluate("document.activeElement!==document.body") and field.input_value()=="","the keyboard is lost after adding a project"; owner.ask("changes/projects/remove",repo="maker/other",revision=1); refresh(page)
    # Search finds a change by its number.
    page.keyboard.press("Control+k"); page.fill("#find-text","maker/tool 3"); page.locator(".hit",has_text="Change 3").wait_for(); assert "change · checks failed" in page.locator(".hit",has_text="Change 3").inner_text(); page.keyboard.press("Escape")
    # GitHub away now, then a list that is too old. Neither may look like nothing open or all well.
    report(trouble="unreachable"); check(page,"unreachable-now",["GitHub cannot be reached","not updated","The list below is from","Ready for your decision · 1"],["All is well"])
    report(*everything); c = sqlite3.connect(d+"/test.db")
    with c: c.execute("UPDATE change_latest SET at=at-3600,tried=tried-3600")
    c.close(); check(page,"old",["reader stopped","Nothing new arrives, so this list stands still.","Last report from the reader:","unknown (was: checks passed)","unknown (was: checks failed)"],["All is well","Ready for your decision","Checks failed ·"])
    # Back from GitHub after a while: the old list cannot be read until Atlas answers, an answer from before does not count, and the place stays.
    # Without the live stream from here: this counts the requests, and a reading for what was just written would be one more (LIVE-01).
    page.route("**/v1/live",lambda r:r.abort()); page.evaluate("forgetLive()")
    report(*[change(n,"passed") for n in range(1,61)]); page.set_viewport_size({"width":390,"height":844}); refresh(page); page.get_by_text("Change 46",exact=True).click(); page.locator(".change[open]",has_text="Change 46").locator("a").focus()
    page.wait_for_timeout(300); before = page.evaluate("scrollY"); held = []; page.route("**/v1/changes",lambda r:held.append(r)); page.evaluate("void loadChanges()"); page.wait_for_timeout(200); early = held[:]
    away = "h=>{Object.defineProperty(document,'hidden',{configurable:true,get:()=>h});document.dispatchEvent(new Event('visibilitychange'))}"
    page.evaluate(away,True); page.evaluate("()=>{const now=Date.now;Date.now=()=>now()+90000}"); page.evaluate(away,False); page.wait_for_timeout(400)
    assert not page.get_by_text("Change 46",exact=True).is_visible() and len(held)==len(early)+1,"an old list stands after a while away"
    for r in early: r.continue_()
    page.wait_for_timeout(300); assert not page.get_by_text("Change 46",exact=True).is_visible(),"an answer from before the pause is shown"
    held[-1].continue_(); page.get_by_text("Change 46",exact=True).wait_for(); page.unroute("**/v1/changes")
    assert before>1000 and abs(page.evaluate("scrollY")-before)<30 and page.evaluate("document.activeElement.closest('.change')?.change")=="maker/tool #46",("the place is lost after a while away",before,page.evaluate("scrollY"))
    # The line at the top of every page never calls a list from GitHub sample data.
    assert tag()=="Sandbox · Sample data, except pull requests",tag()
    for width,theme in looks(page,(320,390,1440)): assert not sideways(page) and page.locator("header .tag").evaluate("n=>n.scrollWidth<=n.clientWidth+1"),(width,theme)
    # Atlas itself cannot be asked: the old list must go.
    page.route("**/v1/**",lambda r:r.abort()); page.evaluate("checkStatus()"); assert comes(lambda:"nothing here is current" in words(page),True) and not page.locator(".change").count(); page.unroute("**/v1/**")
    # The samples, for trying the page without GitHub.
    owner.ask("changes/projects/remove",repo="maker/tool",revision=1); refresh(page); page.wait_for_timeout(500)
    assert tag()=="Sandbox · Sample data",tag()
    if not page.get_by_text("Add sample changes").is_visible(): page.get_by_text("Choose the projects").click()
    page.get_by_text("Add sample changes").click()
    check(page,"samples",["sample/busy-app #21","sample data","Nothing open in sample/quiet-app.","by Tidy for Tidy the inbox"],["maker/tool"])
    phone = b.new_page(); sign_in(phone,url,owner.ask("identities",name="phone",scopes=["read"])["token"]); section(phone,"Development"); phone.get_by_text("Only the owner’s sign-in shows these.").wait_for(); assert "busy-app" not in words(phone) and "Choose the projects" not in words(phone); phone.close()
    page.click("#disconnect"); assert words(page)=="" and not errors,errors
