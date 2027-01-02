"""The walkthrough in DESIGN.md with a failed refresh, in Chromium: the place is kept, old data says so and nothing happens twice."""
import sys, tempfile
from browser_case import browser, comes, looks, picture, section, server, sideways, sign_in

problems = []
def expect(ok,what): problems.append(what) if not ok else None
def lines(page): return page.locator("#ws-content").inner_text()

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    errors = []; page = b.new_page(viewport=dict(width=390,height=844)); page.on("pageerror",lambda e:errors.append(str(e))); sign_in(page,url)
    bar,tasks = page.locator("#old"),lambda p=page:p.evaluate("overview.tasks.length")
    expect(not bar.is_visible(),"a current page says it is old")
    # Typing an offer when the connection drops.
    section(page,"Apps","GigCheck"); page.get_by_label("Pay offered, $").fill("24"); page.evaluate("scrollTo(0,500)"); place = page.evaluate("scrollY")
    page.route("**/v1/**",lambda r:r.abort()); page.evaluate("document.querySelector('#connect').click()"); bar.wait_for()
    expect("may be old" in bar.inner_text() and "Read at" in bar.inner_text() and "did not answer" in bar.inner_text(),"the bar: "+bar.inner_text())
    expect(page.get_by_label("Pay offered, $").input_value()=="24" and not page.locator("#token").is_visible() and page.evaluate("scrollY")==place,"a failed refresh loses the place")
    box = bar.bounding_box(); expect(box["y"]>0 and box["y"]+box["height"]<=page.locator("#tabs").bounding_box()["y"],"the bar is out of view or under the sections")
    for width,theme in looks(page): expect(not sideways(page) and bar.is_visible(),f"{width} {theme}: the bar does not fit"); picture(page,f"old-{width}-{theme}")
    page.set_viewport_size(dict(width=390,height=844)); again = bar.get_by_text("Refresh",exact=True); again.focus(); page.keyboard.press("Enter"); page.wait_for_timeout(300); expect(page.evaluate("document.activeElement.textContent")=="Refresh","a second failure loses the keyboard")
    page.unroute("**/v1/**"); page.keyboard.press("Enter"); bar.wait_for(state="hidden")
    # The bar goes first and the page puts the keyboard back once the whole refresh is done, so wait for that.
    expect(page.get_by_label("Pay offered, $").input_value()=="24","coming back loses what was typed"); expect(comes(lambda:page.evaluate("document.activeElement!==document.body"),True),"coming back loses the keyboard")
    # The answer to an action is lost after Atlas did it. Pressing again must not do it twice.
    section(page,"Work"); lost = []
    def drop(r): r.fetch(); lost.append(1); r.abort()
    page.route("**/v1/tasks",drop); page.get_by_text("Create sample task").click(); bar.get_by_text("cannot count twice",exact=False).wait_for(); page.unroute("**/v1/tasks")
    page.get_by_text("Create sample task").click(); bar.wait_for(state="hidden"); expect(lost==[1] and tasks()==1,f"a retry made {tasks()} tasks"); expect(page.evaluate("overview.tasks[0].id").startswith("job-"),"a real job is called a demo")
    # The action was done and only the refresh failed. That is not a failed action.
    page.route("**/v1/overview",lambda r:r.abort()); page.get_by_text("Record sample failure").click(); bar.get_by_text("That went through.",exact=False).wait_for(); page.unroute("**/v1/overview")
    bar.get_by_text("Refresh",exact=True).click(); page.get_by_text("1 of 5 attempts used",exact=False).wait_for(); expect(not bar.is_visible(),"the bar stays after a refresh")
    # What went wrong stands beside the button that was pressed, once, and is read out once, also in a form that says it itself.
    READ = "t=>[...document.querySelectorAll('*')].filter(n=>[...n.childNodes].some(x=>x.nodeType===3&&x.data.includes(t))&&!n.closest('[aria-hidden=true]')&&n.closest('[role=status],[aria-live]')&&(n.closest('[role=status],[aria-live]').ariaLive??'polite')!=='off').length"
    NEAR = "b=>[...b.parentElement.children].filter(n=>n!==b&&n.textContent===document.querySelector('#ws-message').textContent).map(n=>{const r=n.getBoundingClientRect(),under=document.querySelector('#tabs').getBoundingClientRect().top;return r.height>0&&r.top>=0&&r.bottom<=under})"
    page.evaluate("scrollTo(0,0)"); section(page,"Usage"); page.get_by_text("Add or change",exact=True).click(); page.get_by_text("Add usage from a real session").click(); save = page.get_by_role("button",name="Save usage entry")
    for turn in range(2): save.click(); page.locator("#ws-message").get_by_text("Not accepted",exact=False).wait_for(); page.wait_for_timeout(200); expect(save.evaluate(NEAR)==[True],f"a refused entry is not said once beside its button: {save.evaluate(NEAR)}"); expect(page.evaluate(READ,"Not accepted")==1,f"a refused entry is read out {page.evaluate(READ,'Not accepted')} times")
    page.locator("summary",has_text="What is kept for you on claude").click(); kept = page.get_by_role("button",name="Save for claude"); page.get_by_label("The last day, %").first.fill("900"); kept.click(); page.locator("#ws-message").get_by_text("Each amount must",exact=False).wait_for(); page.wait_for_timeout(200)
    expect(len(kept.evaluate(NEAR))==1 and page.evaluate(READ,"Each amount must")==1,f"a form that says it itself says it {len(kept.evaluate(NEAR))} times and is read out {page.evaluate(READ,'Each amount must')} times")
    page.route("**/v1/usage",lambda r:r.abort()); page.get_by_label("Task ID").fill("T1"); save.click(); bar.wait_for(); page.wait_for_timeout(200); expect(len(save.evaluate(NEAR))==1 and page.evaluate(READ,"cannot count twice")==1,f"an answer that is lost is read out {page.evaluate(READ,'cannot count twice')} times"); page.unroute("**/v1/usage")
    # The new entry is drawn first, and the message at the top changes once the whole refresh is done.
    save.click(); bar.wait_for(state="hidden"); page.get_by_text("T1 · claude",exact=False).filter(visible=True).first.wait_for(); expect(comes(lambda:"cannot count twice" in page.locator("main").inner_text(),False) is False,"an old error stays beside its button"); section(page,"Work")
    held = []; page.route("**/v1/tasks",held.append); page.get_by_text("Create sample task").click(); comes(lambda:(page.wait_for_timeout(50),len(held))[1],1); section(page,"Status"); held[0].abort(); bar.wait_for(); page.wait_for_timeout(200); page.unroute("**/v1/tasks")
    expect(page.locator(".wrong").count()==1 and not page.locator(".wrong").is_visible(),"what went wrong in Work shows in the section opened since"); bar.get_by_text("Refresh",exact=True).click(); bar.wait_for(state="hidden"); section(page,"Work")
    # Work that changed elsewhere is not shown as current, and a check does not redraw under the reader.
    other = b.new_page(); sign_in(other,url); section(other,"Work"); other.get_by_text("Cancel task").click(); other.get_by_text("cancelled",exact=True).wait_for()
    page.evaluate("checkStatus()"); bar.get_by_text("Work has changed since",exact=False).wait_for(); section(page,"Apps"); expect(not bar.is_visible(),"a change in Work is announced elsewhere"); section(page,"Work")
    bar.get_by_text("Refresh",exact=True).click(); page.get_by_text("cancelled",exact=True).wait_for(); expect(not bar.is_visible(),"the change stays announced")
    # A form that is half filled outlasts Refresh, and is empty once it was sent.
    unfold = lambda:None if save.is_visible() else page.get_by_text("Add usage from a real session").click()
    section(page,"Usage"); unfold(); page.get_by_label("Task ID").fill("half"); page.get_by_label("Output tokens").fill("7"); section(page,"Network"); domain = page.get_by_label("Domain",exact=True); domain.fill("half.example")
    section(page,"Settings"); page.get_by_text("Add a limited sign-in").click(); page.get_by_label("Name",exact=True).fill("half-tablet"); page.get_by_label("read: see status and records").check(); page.click("#connect"); page.locator("#ws-message").get_by_text("Updated").wait_for()
    typed = lambda:page.evaluate("['Task ID','Output tokens','Domain','Name'].map(t=>[...ws.querySelectorAll('label')].find(l=>l.firstChild.data===t)?.querySelector('input').value)")
    expect(typed()==["half","7","half.example","half-tablet"] and page.get_by_label("Name",exact=True).is_visible() and page.get_by_label("read: see status and records").is_checked(),f"Refresh empties a form: {typed()}")
    if page.get_by_label("Name",exact=True).is_visible(): page.get_by_text("Create sign-in").click(); page.get_by_text("Credential for half-tablet",exact=False).wait_for(); page.get_by_text("Hide it").click(); page.get_by_text("Credential for half-tablet",exact=False).wait_for(state="detached")
    section(page,"Network"); domain.fill("half.example"); page.get_by_text("Add to block list").click(); page.get_by_text("half.example",exact=True).wait_for(); page.get_by_text("Take off both lists").click(); page.locator("#ws-message").get_by_text("Not accepted",exact=False).or_(page.locator("#ws-message").get_by_text("domain",exact=False)).first.wait_for(); domain.fill("half.example"); page.get_by_text("Take off both lists").click(); page.locator(".item",has_text="half.example").wait_for(state="detached")
    section(page,"Usage")
    for n in range(2):
        unfold(); page.get_by_label("Task ID").fill("half"); save.click(); comes(lambda:page.evaluate("overview.usage_log.entries.filter(e=>e.task==='half').length"),n+1)
    expect(page.evaluate("new Set(overview.usage_log.entries.filter(e=>e.task==='half').map(e=>e.observed_at)).size")==2,"a second entry has the time of the first"); expect(typed()[:3]==["","",""] and typed()[3]=="","a form keeps what was sent: "+str(typed())); section(page,"Work")
    page.evaluate("Promise.all([refresh(),refresh(),refresh()])"); page.wait_for_timeout(500); expect(lines(page).count("Scripted worker")==1,"overlapping refreshes draw a list twice")
    page.route("**/v1/**",lambda r:r.abort()); page.evaluate("checkStatus()"); bar.wait_for(); page.click("#disconnect"); expect(not bar.is_visible(),"the bar stays after signing out")
    expect(not errors,str(errors))
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("A failed refresh keeps the place, marks old data and repeats nothing, at 4 widths in 2 themes")
