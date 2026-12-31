"""Today: what needs the owner first, the agents beside development, unknown kept unknown, and a drawing that can rest. ORBIT-01, ORB-4 to ORB-7."""
import json, sys, tempfile, urllib.error, urllib.request
from datetime import date, datetime, timedelta, timezone
import job_records
from browser_case import TOKEN, browser, comes, looks, picture, section, server, sideways, sign_in

problems = []; sent = iter(range(9999))
def expect(ok,what): problems.append(what) if not ok else None
def ask(url,path,token=TOKEN,**body):
    data = json.dumps(dict(body,request_id=f"today-{next(sent)}")).encode() if body else None
    try:
        with urllib.request.urlopen(urllib.request.Request(url+"/v1/"+path,data,{"Authorization":"Bearer "+token,"Content-Type":"application/json"}),timeout=10) as a: return json.load(a)
    except urllib.error.HTTPError as e: raise RuntimeError(f"{path}: {e.code} {e.read()[:300]}") from None
def now(): return datetime.now(timezone.utc).isoformat()
def blank(kind,**given): return {**dict.fromkeys(job_records.KINDS[kind].model_fields),**given}

def fill(url):
    """Two agents at work and one that is off, a result to accept, a failure, a late and a coming follow-up, a feature and two open changes."""
    for id,on in (("scout",True),("builder",True),("ledger",False)):
        ask(url,"crew",id=id,name=id.title(),duty="Does sample work",part="staff",provider="claude")
        if on: ask(url,f"crew/{id}/switch",revision=1,enabled=True)
    claude = next(p for p in ask(url,"overview")["providers"] if p["name"]=="claude")
    if not claude["enabled"]: ask(url,"providers/claude/switch",revision=claude["revision"],enabled=True)
    ask(url,"pool",revision=1,slots=3,heavy=3); keys = {w:ask(url,"identities",name=w,scopes=["worker"])["token"] for w in ("ann","ben")}
    for id,title,agent in (("matches","Sort the new postings","scout"),("recipes","Add the filter list","builder"),("totals","Compare the totals",None),("letters","Tidy the letters",None)): ask(url,"tasks",id=id,title=title,**({"agent":agent} if agent else {}))
    for id,outcome in (("totals","passed"),("letters","failed")): ask(url,f"tasks/{id}/attempt",revision=1,provider="claude",outcome=outcome,evidence="Sample run",command="sample")
    leases = [ask(url,"workers/claim",keys[who],task_id=id,revision=1,adapter="claude",ttl=120,agent=agent)["lease_id"] for who,id,agent in (("ann","matches","scout"),("ben","recipes","builder"))]
    post(url,"features/sample")
    ask(url,"changes/projects",repo="maker/tool"); reader = ask(url,"identities",name="reader",scopes=["report"])["token"]
    change = lambda number,state:dict(number=number,title=f"Sample change {number}",branch="work",author="maker",draft=False,created_at="2026-12-28T10:00:00Z",commit=str(number)[0]*40,checks=[dict(name="tests",state=state)],checked_at=now())
    ask(url,"changes/report",reader,repo="maker/tool",private=False,simulated=False,observed_at=now(),changes=[change(1,"failed"),change(2,"running")])
    day = lambda n:(date.today()+timedelta(days=n)).isoformat(); at = "2026-12-20T10:00:00+00:00"
    postings = [blank("postings",id=f"{n:012x}",source="a",external_id=str(n),company="Sample Gardens",title=title,first_seen=at,last_seen=at,active=1) for n,title in ((1,"Seed Packer"),(2,"Bulb Sorter"),(3,"Moss Trimmer"),(4,"Fern Waterer"))]
    decisions = [blank("decisions",id=f"{n:012x}",status=status,updated_at=at,notes="",next_action=step,next_action_at=when) for n,status,step,when in ((1,"applied","Call again",day(-2)),(2,"interview","Write to them",day(3)),(3,"rejected","Never shown",day(0)),(4,"applied","No date","soon"))]
    ask(url,"job-search/import",import_id="a",as_of=at,parts=1,counts=dict(postings=4,decisions=4,passes=0,ratings=0,locals=0)); ask(url,"job-search/import/part",import_id="a",part=1,records=json.dumps(dict(postings=postings,decisions=decisions))); ask(url,"job-search/import/finish",import_id="a")
    return leases,keys
def post(url,path):
    r = urllib.request.Request(url+"/v1/"+path,json.dumps(dict(request_id=f"today-{next(sent)}")).encode(),{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    with urllib.request.urlopen(r,timeout=10) as a: return json.load(a)

# On the first screen, above the bar: the most pressing row, the counts and the time.
FIRST = """()=>{const low=(document.querySelector('#tabs').getBoundingClientRect().top||innerHeight),at=s=>document.querySelector(s)?.getBoundingClientRect().bottom??1e9;return ['.hero small','.counts','.day-row'].filter(s=>at(s)>low)}"""
if __name__=="__main__":
    with tempfile.TemporaryDirectory() as d, server(d,settings={"ATLAS_LIVE_STATUS":"on"}) as url, browser() as b:
        page = b.new_page(viewport=dict(width=1440,height=900),color_scheme="dark"); errors = []; page.on("pageerror",lambda e:errors.append(str(e))); page.on("console",lambda m:errors.append(m.text) if m.type=="error" and "Failed to load" not in m.text else None)
        day = page.locator("#today"); text = lambda:day.inner_text(); counts = lambda:page.locator(".counts button").all_inner_texts(); titles = lambda:page.locator(".day-card").first.locator(".day-row b").all_inner_texts()
        # Empty: nothing is made up, and nothing proven is claimed.
        sign_in(page,url,to=None); expect(page.evaluate("tab")=="Today","Atlas does not open on Today"); expect(comes(counts,["Nothing needs a look","0 agents working","No feature blocked"])==["Nothing needs a look","0 agents working","No feature blocked"],f"an empty Atlas: {counts()}")
        for said in ("Nothing waits for you","No proven outcome is recorded yet","No agent is added yet","Job Search holds no records yet","Finance holds no records yet"): expect(said in text(),f"an empty Atlas does not say: {said}")
        leases,keys = fill(url); page.click("#connect")
        # ORB-5: decisions, then what is due, then failures. Nothing twice. The count opens its list.
        want = ["Compare the totals","Call again","Tidy the letters","Sample change 1"]
        expect(comes(titles,want)==want,f"the order: {titles()}"); expect(counts()[0]=="4 need a look" and counts()[1]=="2 agents working",f"the counts: {counts()}")
        expect("2 days late" in text() and "Never shown" not in text() and "No date" not in text() and "Write to them" in text(),"the follow-ups"); expect(text().count("Call again")<=2 and text().count("Sample change 1")==1,"something is listed twice")
        rows = page.locator(".day-row"); working = page.locator(".day-row",has_text="Scout"); expect("Working" in working.inner_text() and "Sort the new postings" in working.inner_text(),"what Scout does: "+working.inner_text())
        dev,crew = (page.locator(".day-card",has=page.get_by_role("heading",name=n,exact=True)).bounding_box() for n in ("Development","Agents")); expect(abs(dev["y"]-crew["y"])<2 and crew["x"]>dev["x"]+dev["width"],"development and the agents do not stand side by side")
        expect("of" in page.locator(".share").first.inner_text() and "proven" in page.locator(".share").first.inner_text(),"no total beside the progress")
        page.locator(".counts button").first.click(); expect(page.evaluate("document.activeElement.key")=="task:totals","the first count does not lead to its list")
        # Every row leads to the thing itself.
        def leads(name,tab,words):
            page.click("#home"); page.locator(".day-row",has_text=name).first.click(); seen = comes(lambda:page.evaluate("tab")==tab and page.evaluate(f"!!document.activeElement.closest('main')&&document.activeElement.closest('.item,details,.posting,.talk')?.textContent.includes({json.dumps(words)})||false"),True)
            expect(seen is True,f"{name} leads to {page.evaluate('tab')}, {page.evaluate('document.activeElement.textContent')[:80]}")
        leads("Compare the totals","Work","Compare the totals"); leads("Sample change 1","Development","Sample change 1"); leads("Overdue and due-today","Development","Overdue and due-today"); leads("Scout","Agents","Scout"); leads("Call again","Apps","Seed Packer")
        page.click("#home"); page.locator(".hero .solid").click(); expect(comes(lambda:page.evaluate("tab"),"Work")=="Work","Start review does not open the first one")
        # A finished lease is no work, at the next check and without a press.
        page.click("#home"); ask(url,"workers/finish",keys["ben"],lease_id=leases[1],outcome="passed",evidence="Sample",result=dict(base="a"*40,commit="b"*40,diff="d",log="l",command="c",exit_code=0)); page.evaluate("checkStatus()")
        expect(comes(lambda:counts()[:2],["5 need a look","1 agent working"])==["5 need a look","1 agent working"],f"after a finished job: {counts()}")
        expect(len(titles())==3,f"a long list is not cut: {titles()}"); page.get_by_text("Show all 5").click(); expect(len(titles())==5 and page.evaluate("document.activeElement.key")=="task:recipes",f"the whole list: {titles()}")
        # Coming back shows the time of what is shown, then reads again.
        section(page,"Status"); page.route("**/v1/overview",lambda r:None); page.evaluate("daily.read='11:11'"); page.click("#home"); expect("11:11" in page.locator(".hero small").inner_text(),"an old reading gets a new time"); page.unroute("**/v1/overview"); page.evaluate("checkStatus()"); expect(comes(lambda:"11:11" in page.locator(".hero small").inner_text(),False) is False,"coming back does not read again")
        # A project that was never read is not a project without changes.
        ask(url,"changes/projects",repo="maker/unread"); page.evaluate("checkStatus()"); expect(comes(lambda:counts()[0],"At least 5 need a look")=="At least 5 need a look" and "not known for maker/unread" in text(),f"an unread project: {counts()}")
        def failing(route):
            answer = route.fetch(); said = answer.json(); f = said["features"][0]; f["criteria"][0]["result"] = dict(status="failed",commit=f["commit"]); route.fulfill(response=answer,json=said)
        page.route("**/v1/features",failing); page.evaluate("checkStatus()"); expect(comes(lambda:counts()[2],"1 feature blocked")=="1 feature blocked",f"a failed check: {counts()}")
        page.locator(".counts button").nth(2).click(); expect(page.evaluate("tab")=="Today" and page.evaluate("document.activeElement.key||''").startswith("progress "),"the blocked count does not lead to its list")
        expect("Sample" in page.locator(".share").first.locator("xpath=..").inner_text() and "Only the pretend AI" in text(),"made-up work is not marked"); page.unroute("**/v1/features"); page.evaluate("checkStatus()"); comes(lambda:counts()[2],"No feature blocked"); page.evaluate("()=>{daily.all=false}")
        # ORB-7: the drawing moves, pauses, and rests out of sight and with less motion.
        moving = lambda:(lambda a:(page.wait_for_timeout(260),page.evaluate("spin.at"))[1]!=a)(page.evaluate("spin.at"))
        page.mouse.wheel(0,-9999); expect(comes(moving,True) is True,"the drawing does not move"); page.click(".motion"); expect(not moving(),"the drawing cannot be paused"); page.reload(); sign_in(page,url,to=None); expect(not moving(),"the pause is forgotten"); page.click(".motion"); expect(comes(moving,True) is True,"the drawing cannot be started again")
        section(page,"Status"); expect(comes(moving,False) is False,"the drawing moves out of sight"); page.click("#home"); expect(comes(moving,True) is True,"the drawing does not come back"); page.emulate_media(reduced_motion="reduce"); expect(comes(moving,False) is False and not page.locator(".motion").is_visible(),"the drawing ignores a request for less motion")
        # ORB-4, ORB-17: every width and both themes. On a phone the first screen holds what matters.
        for width,theme in looks(page,(320,390,768,840,1024,1150,1440)):
            page.evaluate("scrollTo(0,0)"); page.wait_for_timeout(60); expect(not sideways(page),f"{width} {theme} scrolls sideways")
            small = page.evaluate("[...document.querySelectorAll('#today button')].filter(n=>n.checkVisibility()&&n.getBoundingClientRect().height<43.5).map(n=>n.textContent)"); expect(not small,f"{width}: too small {small}")
            cut = page.evaluate("[...document.querySelectorAll('#today button,#today h1,#today h2,#today p')].filter(n=>n.checkVisibility()&&n.scrollWidth>n.clientWidth+1&&!n.matches('.motion')).map(n=>n.textContent)"); expect(not cut,f"{width}: cut off {cut}")
            if width==390: expect(not page.evaluate(FIRST),f"not on the first screen of a phone: {page.evaluate(FIRST)}")
            picture(page,f"today-{width}-{theme}")
        page.set_viewport_size(dict(width=1440,height=900))
        # ORB-6: a part that fails is unknown, and the rest stays. It is never counted as nothing.
        page.route("**/v1/features",lambda r:r.abort()); page.route("**/v1/job-search/due*",lambda r:r.abort()); page.evaluate("checkStatus()"); expect(comes(lambda:counts()[2],"Development unknown")=="Development unknown",f"without the features: {counts()}")
        expect(counts()[0].startswith("At least ") and "The features could not be read" in text() and "The follow-ups could not be read" in text(),"what is missing is not said: "+text()[:600]); page.unroute("**/v1/features"); page.unroute("**/v1/job-search/due*")
        # After a failed refresh nothing reads as working.
        page.evaluate("checkStatus()"); comes(lambda:counts()[2]!="Development unknown",True); page.route("**/v1/overview",lambda r:r.abort()); page.click("#connect"); expect(comes(lambda:counts()[1],"Agents unknown")=="Agents unknown",f"offline: {counts()}")
        expect("Working" not in text() and "Unknown" in page.locator(".day-row",has_text="Scout").inner_text() and "could not be read again" in text(),"offline something reads as working"); picture(page,"today-offline")
        page.unroute("**/v1/overview"); page.evaluate("checkStatus()"); expect(comes(lambda:counts()[1],"1 agent working")=="1 agent working",f"back again: {counts()}")
        # A check leaves the keyboard where it is.
        page.locator(".day-row",has_text="Scout").focus(); ask(url,"tasks",id="more",title="One more"); page.evaluate("()=>{daily.drawn='';drawToday()}"); expect(page.evaluate("document.activeElement.key")=="agent:scout" or page.evaluate("document.activeElement.key")=="agent scout","a check takes the keyboard")
        # ORB-16: nothing stays after signing out.
        page.click("#disconnect"); expect(page.evaluate("todayBox.textContent.replace(/(Pause|Move) the drawing/,'')")=="" and not page.locator("#today").count() and page.evaluate("Object.keys(daily.parts).length")==0,"Today stays after signing out")
        page.fill("#token",TOKEN); page.click("#connect"); page.locator(".hero h1").wait_for(); expect(page.evaluate("tab")=="Today","signing in again does not open Today"); page.click("#disconnect")
        # Another sign-in sees no follow-ups, finances or changes.
        reader = ask(url,"identities",name="guest",scopes=["read"])["token"]; asked = []; page.on("request",lambda r:asked.append(r.url)); sign_in(page,url,reader,to=None); page.locator(".day-row",has_text="Scout").wait_for()
        expect("Coming up" not in text() and "Cash less cards" not in text() and not any(w in u for u in asked for w in ("job-search","ledger","changes")),"another sign-in asks for the owner's records")
        expect(not errors,f"page errors: {errors}")
    # An installed Atlas has no Work section, so an agent's finished job is decided beside the agent. A sign-in that may only read gets no dead button.
    with tempfile.TemporaryDirectory() as d, server(d,settings={"ATLAS_LIVE_STATUS":"on","ATLAS_PRACTICE":"off"}) as url, browser() as b:
        leases,keys = fill(url); done = lambda who,n:ask(url,"workers/finish",keys[who],lease_id=leases[n],outcome="passed",evidence="Sample",result=dict(base="a"*40,commit="b"*40,diff="d",log="l",command="c",exit_code=0)); done("ann",0)
        page = b.new_page(viewport=dict(width=390,height=844)); sign_in(page,url,to=None); row = page.locator(".day-row",has_text="Sort the new postings").first; row.wait_for(); expect("Simulated" in row.inner_text(),"an installed Atlas does not mark simulated work")
        page.locator(".hero .solid").click(); accept = page.locator("button:visible",has_text="Accept reviewed result"); accept.click(); expect(comes(lambda:next(t["status"] for t in ask(url,"overview")["tasks"] if t["id"]=="matches"),"accepted")=="accepted","the job cannot be accepted beside its agent")
        done("ben",1); page.goto("about:blank"); sign_in(page,url,ask(url,"identities",name="guest",scopes=["read"])["token"],to=None); page.locator(".day-row",has_text="Add the filter list").first.wait_for(); expect(not page.locator(".hero .solid").count() and not page.locator("button.day-row",has_text="Add the filter list").count(),"a limited sign-in gets a button that does nothing")
    if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
    print("Today: the order, the counts, the way to each thing, what is unknown, the drawing, 7 widths in 2 themes")
