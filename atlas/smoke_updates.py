"""FRESH-3 and FRESH-8 in Chromium: "Pull from main" and the automatic switch in Development, with a pretend updater.
Each state from 320 to 1440 px in both themes, by keyboard, with a stranger's words, and nothing left after disconnect."""
import json, os, sqlite3, tempfile, urllib.error, urllib.request
from datetime import datetime, timezone
from browser_case import TOKEN, browser, comes, looks, picture, refold, section, server, sideways, sign_in, unfold

OLD,NEW = "a"*40,"b"*40
count = 0
def now(): return datetime.now(timezone.utc).isoformat()

with tempfile.TemporaryDirectory() as d, browser() as b, server(d) as url:
    def ask(path,token=TOKEN,**body):
        global count; count += 1
        r = urllib.request.Request(url+"/v1/"+path,data=json.dumps(dict(body,**({} if path.endswith("/report") else dict(request_id=f"u{count}")))).encode() if body else None,headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
        with urllib.request.urlopen(r,timeout=10) as a: return json.load(a)
    key = ask("identities",name="updater-1",scopes=["report"])["token"]
    def report(**more): return ask("updates/report",key,**{**dict(observed_at=now(),installed=OLD,newest=NEW,behind=2,news=["Show the bill's date","Mend the chart"],checks="passed",holds=[],step="idle"),**more})
    errors = []; page = b.new_page(); page.on("pageerror",lambda e:errors.append(str(e))); sign_in(page,url)
    words = lambda:page.locator("#ws-content").inner_text()
    def check(name,wants,never=()):
        section(page,"Development"); page.evaluate("loadUpdates()"); comes(lambda:(unfold(page),all(w in words() for w in wants))[1],True); seen = words()
        for w in wants: assert w in seen,(name,w,seen[:1500])
        for w in never: assert w not in seen,(name,w,seen[:1500])
        for width,theme in looks(page,(320,390,768,1440)): assert not sideways(page),(name,width,theme); picture(page,f"updates-{name}-{width}-{theme}")
        refold(page); print(name+": as expected")
    def press(text): page.get_by_role("button",name=text,exact=True).focus(); page.keyboard.press("Enter")
    at = lambda:page.evaluate("document.activeElement.textContent")

    check("not-set-up",["The updater is not set up on the computer yet"],["Pull from main","automatic"])
    report(newest=OLD,behind=0,news=[]); check("up-to-date",["Up to date","newest main","New versions are installed only when you ask."],["Pull from main"])
    # The press, by keyboard. It says what it waits for, can be taken back, and a check in between leaves the keyboard alone.
    report(news=["Show the bill's date",'<img src=x onerror="document.title=1"> \u202e'+"w"*150]); check("behind",["2 newer changes on main","Show the bill's date","<img src=x","away for about half a minute","It may change stored data"],["waits for your yes"])
    assert not page.locator("#ws-content img").count()
    page.get_by_role("button",name="Pull from main",exact=True).focus(); page.evaluate("checkStatus()"); page.wait_for_timeout(400); assert at()=="Pull from main",at()
    page.keyboard.press("Enter"); page.get_by_text("It starts within a minute.",exact=False).wait_for(); assert report()["pull"]["commit"] is None
    page.get_by_text("You asked for it at").wait_for(); assert comes(at,"Take it back")=="Take it back",at(); page.wait_for_timeout(300); press("Take it back"); page.get_by_role("button",name="Pull from main",exact=True).wait_for(); assert report()["pull"] is None
    # What the owner has to say yes to is named, and the yes counts for that commit alone.
    report(holds=["data","settings","programs"]); check("holds",["This one waits for your yes","It would remove stored data","more access to the computer","programs that run beside Atlas","Yes, pull from main"])
    # A press that did not name all of it installs nothing, and the page says so until something else happens.
    asked = ask("updates/pull",commit=NEW,accept=["programs"])["pull"]["asked"]; report(holds=["data","settings","programs"],answered=asked)
    check("again",["Not installed yet: it needs one more yes","You asked for an update at","Nothing was installed","It would remove stored data","Yes, pull from main"],["This one waits for your yes","You asked for it at"])
    report(newest="c"*40); check("again-newer",["needed one more yes. There is a newer version since.","Pull from main"],["Not installed yet"])
    report(holds=["data","settings","programs"]); check("again-back",["Not installed yet"])
    press("Yes, pull from main"); page.get_by_text("You asked for it at").wait_for(); pull = report()["pull"]; assert (pull["commit"],pull["accept"])==(NEW,["data","programs","settings"]),pull
    report(step="preparing"); check("preparing",["a backup, the build and a trial"],["Pull from main"]); assert "Take it back" in words()
    report(step="switching",holds=["data"]); check("switching",["Atlas restarts now"],["waits for your yes","one more yes"])
    # Atlas goes away for the switch. That must read as the restart it is.
    page.route("**/v1/**",lambda r:r.abort()); page.evaluate("checkStatus()"); page.get_by_text("It is probably restarting with a new version",exact=False).wait_for()
    page.evaluate("updateLost-=4e5;checkStatus()"); page.get_by_text("longer than an update takes",exact=False).wait_for(); page.unroute("**/v1/**")
    report(installed=NEW,newest=NEW,behind=0,news=[],answered=pull["asked"],last=dict(outcome="updated",commit=NEW,at=now(),changed=["made_up","gig_shifts"])); check("updated",["Last update","worked","It changed stored data, in made_up and gig_shifts."],["You asked for it","waits for your yes"])
    page.evaluate("checkStatus()"); section(page,"Status"); page.locator("#old").get_by_text("Atlas was updated after this page was opened.",exact=False).wait_for(); page.locator("#old button",has_text="Load the new page").click(); sign_in(page,url); assert not page.locator("#old").is_visible()
    # The switch.
    section(page,"Development"); press("Switch automatic updates on"); page.get_by_role("button",name="Switch automatic updates off",exact=True).wait_for(); assert ask("updates")["auto"]
    report(); check("automatic",["Automatic updates","Now it waits for nobody to have used Atlas"])
    for name,more,wants,never in (
        ("checks-run",dict(checks="running"),["checks still run","Only a version whose checks passed is installed.","Pull from main"],()),
        ("checks-failed",dict(checks="failed"),["GitHub’s checks did not pass"],["Pull from main"]),
        ("changed",dict(trouble="changed"),["were changed by hand"],["Pull from main"]),
        ("github-away",dict(trouble="github"),["GitHub could not be asked lately","Pull from main"],()),
        ("went-back",dict(last=dict(outcome="went-back",commit=NEW,why="check",at=now())),["went back","The new version did not work, so the version before runs again with its data.","It tried this version already","Pull from main"],["Now it waits"]),
        ("stuck",dict(last=dict(outcome="stuck",commit=NEW,why="cut-short",at=now())),["needs a person","The guide says what to do."],["Pull from main"])): report(**more); check(name,wants,never)
    # A silent updater offers nothing it cannot do.
    with sqlite3.connect(d+"/test.db") as c: c.execute("UPDATE updates SET heard=heard-3600")
    c.close(); check("silent",["not running","It was last heard","Switch automatic updates off"],["Pull from main"])
    # Search leads here. A sign-in that is not the owner's sees none of it, and disconnecting leaves nothing.
    page.keyboard.press("Control+k"); page.fill("#find-text","pull from main"); page.locator(".hit",has_text="Development").wait_for(); page.keyboard.press("Escape")
    page.click("#disconnect"); page.wait_for_timeout(300); assert words()=="",words()
    guest = ask("identities",name="guest",scopes=["read"])["token"]; sign_in(page,url,guest); section(page,"Development"); page.get_by_text("Only the owner’s sign-in shows these.").wait_for(); assert "own version" not in words()
    try: ask("updates",guest); raise AssertionError("a guest reads the updates")
    except urllib.error.HTTPError as e: assert e.code==403,e.code
    assert not errors,errors
print("Updates in the page: passed")
