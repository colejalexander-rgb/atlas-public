"""LINE-04, PULL-7 in Chromium: the switch, what accepting does, and what became of it. By keyboard, in both widths. Every record is made up and nothing leaves."""
import json, sqlite3, sys, tempfile, urllib.error, urllib.request
from pathlib import Path
from browser_case import TOKEN, browser, comes, looks, picture, server, sideways, sign_in, tab
from test_deliveries import new

problems,calls = [],0
def expect(ok,what): problems.append(what) if not ok else None
def call(url,path,body=None,token=TOKEN,bare=False):
    global calls; calls += 1; data = None if body is None else json.dumps(body if bare else dict(body,request_id=f"a{calls}")).encode()
    try: return json.load(urllib.request.urlopen(urllib.request.Request(url+"/v1/"+path,data=data,headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})))
    except urllib.error.HTTPError as e: sys.exit(f"{path}: {e.code} {e.read().decode()[:300]}")
with tempfile.TemporaryDirectory() as d:
    words = Path(d)/"words.txt"; words.write_text("Zebracorp\n",encoding="utf-8")
    with server(d,settings=dict(ATLAS_PRIVATE_WORDS=str(words))) as url, browser() as b:
        worker,judge,sender = (call(url,"identities",dict(name=n,scopes=s))["token"] for n,s in (("w",["worker"]),("judge",["read","review"]),("s",["deliver"]))); task = lambda id:next(t for t in call(url,"overview")["tasks"] if t["id"]==id)
        def done(id,title,line="x = 1",accept=True,**more):
            t = call(url,"tasks",dict(id=id,title=title,needs_review=True,project="atlas",test="unit",**more)); l = call(url,"workers/claim",dict(task_id=id,revision=1,adapter="isolated",brief=t["brief"]),worker)
            call(url,"workers/finish",dict(lease_id=l["lease_id"],outcome="passed",evidence="x",result=dict(base="a"*40,commit="b"*40,diff=new(id+".py",line),log="l",command="c",exit_code=0)),worker)
            with sqlite3.connect(d+"/test.db",timeout=10) as c: c.execute("UPDATE attempts SET simulated=0,provider='claude' WHERE task=?",(id,))
            c.close(); call(url,f"tasks/{id}/review",dict(revision=task(id)["revision"],number=1,commit="b"*40,verdict="approved",evidence="x"),judge)
            if accept: call(url,f"tasks/{id}/accept",dict(revision=task(id)["revision"]))
        ask = lambda **said:call(url,"deliveries/next",said,sender,bare=True)["delivery"]; done("older","An older change")
        page = b.new_page(viewport=dict(width=1440,height=900)); errors = []; page.on("pageerror",lambda e:errors.append(str(e))); page.on("dialog",lambda e:e.accept())
        box = page.locator("#deliveries"); fresh = lambda:page.evaluate("checkStatus()"); go = lambda name:tab(page,name).click(); says = lambda text:comes(lambda:text in box.inner_text(),True)
        sign_in(page,url,to="Development"); expect(says("stays on your computer") and not box.locator("button").count(),"something is offered before it is set up")
        ask(); fresh(); flip = box.get_by_role("button",name="Send accepted work to GitHub"); flip.wait_for(); expect(not box.get_by_role("button",name="Send it").count(),"an older one can be sent while it is off")
        flip.focus(); page.keyboard.press("Enter"); off = box.get_by_role("button",name="Stop sending accepted work"); off.wait_for(); expect(comes(lambda:page.evaluate("document.activeElement.textContent"),"Stop sending accepted work")=="Stop sending accepted work","the keyboard is lost after the switch")
        # At the job, before the press.
        done("now","Show the age",accept=False,workflow="age"); go("Work"); page.evaluate("refresh()"); note = page.locator(".sent-note",has_text="The design and the tests that it was built on go along"); note.wait_for(); accept = page.get_by_role("button",name="Accept reviewed result"); accept.focus(); page.keyboard.press("Enter"); page.locator(".sent-note",has_text="GitHub: waits to be sent").wait_for()
        job = ask(); call(url,"deliveries/now/done",dict(digest=job["digest"],state="opened",pull=160),sender); done("held","Ask for the name","zebracorp"); ask(trouble="unreachable"); page.evaluate("refresh()"); link = page.locator(".sent-note a"); link.first.wait_for(); expect(link.first.get_attribute("href").endswith("/pull/160"),"the link at the job")
        go("Development"); fresh(); expect(says("Open pull request 160"),"the link in Development"); expect("holds something from your private list" in box.inner_text() and "zebracorp" not in box.inner_text().lower(),"why it was not sent"); expect("GitHub could not be reached" in box.inner_text(),"the trouble is not told")
        summary = box.locator("summary",has_text="Accepted before it was switched on, 1"); summary.focus(); page.keyboard.press("Enter"); again = box.get_by_role("button",name="Send it to GitHub"); again.focus(); page.keyboard.press("Enter"); expect(says("waits to be sent"),"an older one is not taken")
        call(url,"tasks/now/reopen",dict(revision=task("now")["revision"])); fresh(); expect(says("The pull request is still open"),"a taken-back one looks current")
        for width,theme in looks(page,(390,1440)): expect(not sideways(page),f"{width} {theme}: the page moves sideways"); picture(page,f"deliver-{width}-{theme}")
        expect(not errors,f"errors: {errors}")
if problems: sys.exit("Failed: "+"; ".join(problems))
print("Accepted work on its way to GitHub: the switch, the note at the job, the link, the reason and an older one, by keyboard and in both widths")
