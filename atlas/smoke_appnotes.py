"""AREA-5 in Chromium: the owner reads an area's page and what they wrote before, and sets aside and deletes it. Every statement is made up."""
import sqlite3, sys, tempfile
from browser_case import browser, comes, looks, picture, server, sideways, sign_in, sign_out

NASTY = "<img src=x onerror=\"document.title='bad'\"> "+"W"*300
problems = []
def expect(ok,what): problems.append(what) if not ok else None
with tempfile.TemporaryDirectory() as d:
    with server(d) as url, browser() as b:
        errors = []; page = b.new_page(viewport=dict(width=1440,height=900)); page.on("pageerror",lambda e:errors.append(str(e)))
        box = page.locator("#appnotes"); head = box.locator("> summary")
        def told(text): box.get_by_text(text,exact=False).first.wait_for()
        def press(name): box.get_by_role("button",name=name,exact=True).click()
        def part(name): box.locator("summary",has_text=name).first.click()
        sign_in(page,url,to="Agents"); head.click(); told("What it is for")
        expect(box.locator(".areapage li").count()>3 and box.get_by_role("link").get_attribute("href").endswith("/docs/human/areas/Job-Search.md"),"the page or its link is missing")
        expect(not box.get_by_text("What you wrote in Atlas").count(),"statements are shown though there are none")
        c = sqlite3.connect(d+"/test.db",timeout=10)
        with c: n = c.execute("INSERT INTO app_notes(app,revision,part,text,by,locked,archived,added,changed) VALUES('job-search',1,'said',?,'owner',0,0,1,1)",(NASTY,)).lastrowid
        c.close(); page.evaluate("loadNotes()"); told("What you wrote in Atlas"); expect(box.locator("img").count()==0 and page.title()!="bad","text became part of the page")
        expect(comes(lambda:"(1 of yours)" in box.get_by_label("App").inner_text(),True),"the app does not say one is yours")
        for width,theme in looks(page,(390,1440)):
            page.wait_for_timeout(60); expect(not sideways(page),f"{width} {theme} scrolls sideways")
            small = page.evaluate("[...document.querySelectorAll('#appnotes :is(a,button,summary,.field)')].filter(n=>n.checkVisibility()&&n.getBoundingClientRect().height<43.5).map(n=>n.textContent||n.ariaLabel)"); expect(not small,f"{width} {theme}: too small {small}"); picture(page,f"appnotes-{width}-{theme}")
        page.set_viewport_size(dict(width=390,height=844))
        press(f"Set statement {n} aside"); told("Set aside (1)"); part("Set aside (1)"); press(f"Bring back statement {n}"); box.get_by_text("Set aside (1)").wait_for(state="hidden")
        part(f"Delete statement {n}"); press(f"Delete statement {n} for good"); box.get_by_text("What you wrote in Atlas").wait_for(state="hidden")
        box.get_by_label("App").select_option("finance"); told("how long the cash lasts")
        sign_out(page); expect(comes(lambda:page.evaluate("notesBox.childElementCount"),0)==0,"the pages stay after signing out")
        expect(not errors,f"page errors: {errors}")
print("\n".join(problems) if problems else "ok"); sys.exit(bool(problems))
