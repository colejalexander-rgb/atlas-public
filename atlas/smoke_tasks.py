"""The walkthrough in DESIGN.md on stopped tasks, in Chromium: which one needs the owner, why, since when and what to press."""
import json, sqlite3, sys, tempfile, time, urllib.request
from contextlib import closing
from browser_case import TOKEN, browser, comes, looks, picture, section, server, sideways, sign_in

problems = []
def expect(ok,what): problems.append(what) if not ok else None

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    n = iter(range(999))
    def send(path,body=None,token=TOKEN):
        data = body and json.dumps(dict(body,request_id=f"s{next(n)}")).encode()
        r = urllib.request.Request(url+"/v1/"+path,data=data,headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
        with urllib.request.urlopen(r,timeout=10) as a: return json.load(a)
    def task(id,*outcomes,**more):
        send("tasks",dict(id=id,title="Sample "+id,**more))
        for o in outcomes:
            t = next(t for t in send("overview")["tasks"] if t["id"]==id)
            send(f"tasks/{id}/attempt",dict(revision=t["revision"],provider="codex",outcome=o,evidence="Two reminders were saved",command="by hand"))
    task("spent","failed",max_attempts=1); task("retry","failed",max_attempts=3); task("later","failed",max_attempts=3,needs_review=True,retry_wait=600)
    task("passed","passed"); task("checked","passed",needs_review=True); task("closed"); send("tasks/closed/cancel",dict(revision=1)); task("fresh")
    page = b.new_page(viewport=dict(width=390,height=844)); errors = []; page.on("pageerror",lambda e:errors.append(str(e))); sign_in(page,url); section(page,"Work")
    def rows(p): return {i.locator("span").first.inner_text():(i.locator("b").first.inner_text(),i.inner_text()) for i in p.locator("#ws-content .item:visible").all() if i.locator("span").first.inner_text()!="Automatic hold for games"}
    seen = rows(page); want = {"Sample passed":("waits for you","Accept it, send it back or cancel it."),"Sample spent":("out of tries, needs you","1 try used. Allow one more or cancel it."),
        "Sample fresh":("not started","Not tried yet."),"Sample checked":("waits for a check","Someone else has to check it"),"Sample later":("last try failed","It can be tried again after "),"Sample retry":("last try failed","It can be tried again. 2 tries left."),"Sample closed":("cancelled","Not tried yet.")}
    expect(list(seen)==list(want),f"the order: {list(seen)}")
    for name,(state,why) in want.items(): expect(seen[name][0]==state and why in seen[name][1],f"{name}: {seen[name]}")
    expect(f"Last try {time.localtime().tm_mon}/{time.localtime().tm_mday}/{time.localtime().tm_year}" in seen["Sample spent"][1] and "Two reminders were saved" in seen["Sample spent"][1],"the last try has no time or result")
    text = page.locator("#ws-content").inner_text(); expect("2 tasks need you · read at " in text,"the count: "+text[:200])
    y = page.locator("#ws-content .item:visible").first.bounding_box(); expect(y["y"]+y["height"]<844-65,f"the first task is not on the first phone screen: {y}")
    new = page.get_by_text("Create sample task").bounding_box(); expect(new["y"]+new["height"]<y["y"],f"a new task cannot be made above the list: {new}")
    # The button for a task stands right under it, before the next one.
    expect(text.index("Sample spent")<text.index("Allow one more attempt")<text.index("Sample fresh"),"the action is not beside its task")
    page.get_by_text("Allow one more attempt").click(); page.get_by_text("1 task needs you",exact=False).wait_for(); expect(rows(page)["Sample spent"][0]=="last try failed","allowing one more changes nothing")
    for width,theme in looks(page,(320,390,768,1440)): expect(not sideways(page),f"{width} {theme} scrolls sideways"); picture(page,f"tasks-{width}-{theme}")
    # A job that was built on another, with its only try used, goes back when the other is opened again. It can then be allowed one more.
    task("first","passed",workflow="w"); send("tasks/first/accept",dict(revision=next(t for t in send("overview")["tasks"] if t["id"]=="first")["revision"])); task("second","passed",workflow="w",needs=["first"],max_attempts=1)
    page.set_viewport_size(dict(width=390,height=844)); page.click("#connect"); page.locator("summary",has_text="Open first again").click(); page.get_by_text("Take back and open again").click(); page.get_by_text("Allow one more attempt").wait_for()
    now = {t["id"]:t["status"] for t in send("overview")["tasks"]}; expect((now["first"],now["second"])==("ready","ready"),f"opening again: {now}"); send("tasks/first/cancel",dict(revision=next(t for t in send("overview")["tasks"] if t["id"]=="first")["revision"])); send("tasks/second/cancel",dict(revision=next(t for t in send("overview")["tasks"] if t["id"]=="second")["revision"]))
    phone = b.new_page(); sign_in(phone,url,send("identities",dict(name="phone",scopes=["read"]))["token"]); section(phone,"Work"); text = phone.locator("#ws-content").inner_text()
    expect("1 task needs the owner" in text and "you" not in text and phone.get_by_text("Cancel task").count()==0,"a read-only sign-in is told: "+text[:300])
    # Years of closed tasks are not all drawn. The rest comes a page at a time, and one of them can still be opened again (SPEED-01).
    with closing(sqlite3.connect(d+"/test.db")) as c, c:
        c.executemany("INSERT INTO tasks(id,title,status,accepted_at) VALUES(?,?,'accepted',?)",[(f"old-{i:03}",f"Old task {i}",i) for i in range(170)])
        c.executemany("INSERT INTO attempts(task,number,provider,outcome,evidence,command) VALUES(?,1,'script','passed',?,'by hand')",[(f"old-{i:03}",f"Result {i}") for i in range(170)])
    page.set_viewport_size(dict(width=390,height=844)); page.click("#connect"); more = page.get_by_role("button",name="Show older closed tasks"); more.wait_for()
    old = lambda: page.locator("#ws-content .item:visible",has_text="Old task ").count(); expect(old()==50,f"{old()} old tasks are drawn at first")
    said,sent = page.locator("#ws-content").inner_text(),send("overview"); expect(sent["older_tasks"]>=120 and f"{sent['older_tasks']} older closed tasks are not listed." in said,"it does not say how many are left out")
    expect(sent["attempt_count"]>170 and f"{sent['attempt_count']} simulated attempts" in said,"the count of attempts leaves some out")
    # A change that names a task closed long ago leads to the button that lists it.
    section(page,"Development"); page.evaluate("goTask('old-001')"); there = comes(lambda:page.evaluate("document.activeElement.textContent"),"Show older closed tasks")
    expect(there=="Show older closed tasks" and "old-001 is not listed yet" in page.locator("body").inner_text(),f"a task that is not listed leads to {there[:80]}")
    for total in (100,150,170):
        more.focus(); page.keyboard.press("Enter"); seen = comes(old,total); expect(seen==total,f"{seen} old tasks after a press, not {total}")
        there = page.evaluate("document.activeElement.textContent"); expect(there==("Show older closed tasks" if total<170 else "Every closed task is listed."),f"the keyboard loses its place: {there[:80]}")
    expect(page.evaluate("[...ws.children].filter(n=>n.task?.startsWith('old-')).length")==170,"a change that names an old task does not find it in the list")
    expect(not more.is_visible() and page.get_by_text("Every closed task is listed.").count()==1,"the end of the list is not told"); expect(page.get_by_text("Result 0").count()==1,"an old task has no result")
    for width,theme in looks(page,(320,1440)): expect(not sideways(page),f"with old tasks {width} {theme} scrolls sideways")
    page.locator("summary",has_text="Open old-000 again").click(); page.get_by_text("Take back and open again").locator("visible=true").click(); page.get_by_text("Updated").wait_for()
    expect({t["id"]:t["status"] for t in send("overview")["tasks"]}.get("old-000")=="ready","an old task cannot be opened again")
    expect(not errors,str(errors))
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("Every stopped task says who it needs, why, since when and what to press, at 4 widths in 2 themes")
