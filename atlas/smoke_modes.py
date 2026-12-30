"""The Gaming mode section in Chromium: what is held back and why, what is still stopping, and what nobody confirmed free."""
import json, sqlite3, sys, tempfile, time, urllib.request
from datetime import datetime, timezone
from browser_case import TOKEN, browser, looks, picture, section, server, sideways, sign_in

problems = []
def expect(ok,what): problems.append(what) if not ok else None

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    n = iter(range(999))
    def send(path,body=None,token=TOKEN):
        data = body is not None and json.dumps(dict(body,request_id=f"s{next(n)}")).encode() or None
        r = urllib.request.Request(url+"/v1/"+path,data=data,headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
        with urllib.request.urlopen(r,timeout=10) as a: return json.load(a)
    send("pool",dict(revision=1,slots=4,heavy=3)); keys = {w:send("identities",dict(name=w,scopes=["worker"]))["token"] for w in ("ann","ben","cat")}
    def claim(who,id,**more): return send("workers/claim",dict(task_id=id,revision=1,adapter="isolated",ttl=120,**more),keys[who])["lease_id"]
    for id,more in dict(render={},index={},model=dict(load="gpu"),big=dict(load="heavy"),picture=dict(load="gpu"),note={}).items(): send("tasks",dict(id=id,title="Sample "+id,**more))
    claim("ann","render",can_yield=True); claim("ben","index",can_yield=False); m = claim("cat","model"); send("workers/finish",dict(lease_id=m,outcome="passed",evidence="x",result=dict(base="a"*40,commit="b"*40,diff="d",log="l",command="c",exit_code=0)),keys["cat"])
    send("schedules/copy",dict(revision=0,title="Sample copy",first=datetime.fromtimestamp(time.time()-3600,timezone.utc).isoformat(),every=86400,grace=0,backup=True))
    c = sqlite3.connect(d+"/test.db"); c.execute("UPDATE schedules SET since=since-90000"); c.commit(); c.close()      # as if it had waited for a day
    page = b.new_page(viewport=dict(width=390,height=844)); errors = []; page.on("pageerror",lambda e:errors.append(str(e))); sign_in(page,url); section(page,"Work"); box = page.locator("#ws-content")
    box.get_by_text("Computer use · Normal").wait_for(); expect("not confirmed free" in box.inner_text(),"memory that nobody confirmed is not shown at the top")
    stale = b.new_page(viewport=dict(width=390,height=844)); sign_in(stale,url); section(stale,"Work"); stale.get_by_text("Switch to Maintenance").wait_for()
    page.get_by_text("Switch to Gaming").click(); box.get_by_text("Computer use · Gaming").wait_for(); text = box.inner_text()
    for want in ("Gaming is on since","2 heavy jobs are still running","Heavy jobs wait while Gaming is on","big","It cannot stop early","at the latest","Nothing saved yet","nobody confirmed that the memory is free","Nothing is ended by force"): expect(want in text,"missing: "+want)
    for want in ("Backup late: Sample copy","None has passed yet","does not prove that the backup can be restored"): expect(want in text,"missing: "+want)
    expect(text.index("Gaming is on since")<text.index("Sample render"),"the mode is not above the jobs")
    stale.get_by_text("Switch to Maintenance").click(); stale.get_by_text("changed",exact=False).first.wait_for(); expect(send("overview")["modes"]["mode"]=="gaming","an old page changed the mode")
    for width,theme in looks(page,(320,390,768,1440)): expect(not sideways(page),f"{width} {theme} scrolls sideways"); picture(page,f"modes-{width}-{theme}")
    page.get_by_text("I checked, model freed it").click(); page.get_by_text("I checked, model freed it").wait_for(state="detached"); expect(send("overview")["modes"]["not_free"]==[],"confirming changed nothing")
    phone = b.new_page(); sign_in(phone,url,send("identities",dict(name="phone",scopes=["read"]))["token"]); section(phone,"Work"); phone.get_by_text("Computer use · Gaming").wait_for(); expect(phone.get_by_text("Switch to").count()==0,"a read-only sign-in is offered the switch")
    page.set_viewport_size(dict(width=390,height=844)); back = page.get_by_text("Back to Normal"); y = back.bounding_box(); expect(y["y"]+y["height"]<844-65,f"the way back is not on the first phone screen: {y}")
    back.click(); box.get_by_text("Computer use · Normal").wait_for(); expect(back.count()==0 and send("overview")["modes"]["held"]==[],"the way back changes nothing")
    page.get_by_text("Turn the automatic hold on").click(); page.get_by_text("Turn the automatic hold off").wait_for(); text = box.inner_text()
    for want in ("It is not known whether a game runs","No report yet","turn this off and use the modes above"): expect(want in text,"missing: "+want)
    sensor = send("identities",dict(name="sensor",scopes=["report"]))["token"]
    def seen(what): send("presence/report",dict(seen=what,observed_at=datetime.now(timezone.utc).isoformat()),sensor); page.click("#connect")
    seen("game"); box.get_by_text("A game is running").first.wait_for(); picture(page,"presence-game"); seen("clear"); box.get_by_text("Heavy jobs return after five quiet minutes").first.wait_for(); expect("The first may start after" in box.inner_text() and "Any job may start" not in box.inner_text(),"no time is given, or the page says that any job may start"); expect(send("overview")["modes"]["mode"]=="normal","the sensor changed the mode")
    for width,theme in looks(page,(320,1440)): expect(not sideways(page),f"{width} {theme} scrolls sideways"); picture(page,f"presence-{width}-{theme}")
    expect(not errors,str(errors))
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("Gaming mode shows what waits and why, what is still running and what nobody confirmed free, at 4 widths in 2 themes")
