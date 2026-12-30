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
    page.get_by_text("Create sample task").click(); bar.wait_for(state="hidden"); expect(lost==[1] and tasks()==1,f"a retry made {tasks()} tasks")
    # The action was done and only the refresh failed. That is not a failed action.
    page.route("**/v1/overview",lambda r:r.abort()); page.get_by_text("Record sample failure").click(); bar.get_by_text("That went through.",exact=False).wait_for(); page.unroute("**/v1/overview")
    bar.get_by_text("Refresh",exact=True).click(); page.get_by_text("1 of 5 attempts used",exact=False).wait_for(); expect(not bar.is_visible(),"the bar stays after a refresh")
    # Work that changed elsewhere is not shown as current, and a check does not redraw under the reader.
    other = b.new_page(); sign_in(other,url); section(other,"Work"); other.get_by_text("Cancel task").click(); other.get_by_text("cancelled",exact=True).wait_for()
    page.evaluate("checkStatus()"); bar.get_by_text("Work has changed since",exact=False).wait_for(); section(page,"Apps"); expect(not bar.is_visible(),"a change in Work is announced elsewhere"); section(page,"Work")
    bar.get_by_text("Refresh",exact=True).click(); page.get_by_text("cancelled",exact=True).wait_for(); expect(not bar.is_visible(),"the change stays announced")
    page.evaluate("Promise.all([refresh(),refresh(),refresh()])"); page.wait_for_timeout(500); expect(lines(page).count("Scripted worker")==1,"overlapping refreshes draw a list twice")
    page.route("**/v1/**",lambda r:r.abort()); page.evaluate("checkStatus()"); bar.wait_for(); page.click("#disconnect"); expect(not bar.is_visible(),"the bar stays after signing out")
    expect(not errors,str(errors))
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("A failed refresh keeps the place, marks old data and repeats nothing, at 4 widths in 2 themes")
