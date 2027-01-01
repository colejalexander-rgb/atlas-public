"""NOTE-6 in Chromium: the owner reads, adds, changes, checks, sets aside and deletes what a Product Owner knows. Every record is made up."""
import json, os, sqlite3, sys, tempfile, urllib.request
from pathlib import Path
from browser_case import TOKEN, browser, comes, looks, picture, server, sideways, sign_in, sign_out

NASTY = "<img src=x onerror=\"document.title='bad'\"> "+"W"*300
problems = []
def expect(ok,what): problems.append(what) if not ok else None
with tempfile.TemporaryDirectory() as d:
    words = Path(d)/"words.txt"; words.write_text("# made up\nZebracorp\n",encoding="utf-8")
    with server(d,settings=dict(ATLAS_PRIVATE_WORDS=str(words))) as url, browser() as b:
        def notes(): return json.load(urllib.request.urlopen(urllib.request.Request(url+"/v1/app-notes/job-search",headers={"Authorization":"Bearer "+TOKEN})))["notes"]
        def call(path,body): call.n += 1; urllib.request.urlopen(urllib.request.Request(url+"/v1/"+path,data=json.dumps(dict(body,request_id=f"s{call.n}")).encode(),headers={"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"}))
        call.n = 0
        errors = []; page = b.new_page(viewport=dict(width=1440,height=900)); page.on("pageerror",lambda e:errors.append(str(e)))
        box = page.locator("#appnotes"); head = box.locator("> summary")
        def told(text): box.get_by_text(text,exact=False).first.wait_for()
        def press(name): box.get_by_role("button",name=name,exact=True).click()
        def part(name): box.locator("summary",has_text=name).first.click()
        def add(text,file=""):
            if not box.get_by_label("New statement, one line").is_visible(): part("Add a statement")
            box.get_by_label("New statement, one line").fill(text); box.get_by_label("File the new statement is about (optional)").fill(file); press("Add statement")
        sign_in(page,url,to="Agents"); head.click(); told("written by atlas")
        for x in notes(): call(f"app-notes/line/{x['id']}/delete",dict(revision=x["revision"]))
        page.evaluate("loadNotes()"); told("Nothing is written about this app yet.")
        add(NASTY[:500],"atlas/app_notes.py"); told("written by you"); expect(box.locator("img").count()==0 and page.title()!="bad","text became part of the page")
        add("Made for Zebracorp"); box.locator(".wrong").first.wait_for(); expect(len(notes())==1,"a private word was kept")
        expect(box.get_by_label("New statement, one line").input_value()=="Made for Zebracorp","a refusal wipes what was typed")
        page.evaluate("checkStatus()"); page.wait_for_timeout(300); expect(box.get_by_label("New statement, one line").input_value()=="Made for Zebracorp","a check wipes what is typed")
        n = notes()[0]["id"]
        c = sqlite3.connect(d+"/test.db",timeout=10)
        with c: c.execute("UPDATE app_notes SET mark='0000000000000000'")
        c.close(); page.evaluate("loadNotes()"); told("Unchecked: the file changed since"); expect(comes(lambda:"(1 unchecked)" in box.get_by_label("App").inner_text(),True),"the app does not say one is unchecked")
        press(f"Statement {n} is still right"); expect(comes(lambda:notes()[0]["state"],"checked")=="checked","not checked")
        box.get_by_text("Unchecked: the file changed",exact=False).wait_for(state="hidden")      # the row is drawn anew, which shuts its form
        part(f"Change statement {n}"); box.get_by_label("Statement",exact=True).fill("The list is read newest first"); press(f"Save statement {n}"); told("The list is read newest first")
        for width,theme in looks(page,(320,390,768,1440)):
            page.wait_for_timeout(60); expect(not sideways(page),f"{width} {theme} scrolls sideways")
            small = page.evaluate("[...document.querySelectorAll('#appnotes :is(button,summary,.field)')].filter(n=>n.checkVisibility()&&n.getBoundingClientRect().height<43.5).map(n=>n.textContent||n.ariaLabel)"); expect(not small,f"{width} {theme}: too small {small}"); picture(page,f"appnotes-{width}-{theme}")
        page.set_viewport_size(dict(width=390,height=844))
        press(f"Set statement {n} aside"); told("Set aside (1)"); part("Set aside (1)"); press(f"Bring back statement {n}"); expect(comes(lambda:notes()[0]["archived"],False) is False,"not brought back")
        part(f"Change statement {n}") if not box.get_by_label("Statement",exact=True).is_visible() else None
        part(f"Delete statement {n}"); press(f"Delete statement {n} for good"); told("Nothing is written about this app yet."); expect(notes()==[],"not deleted")
        box.get_by_label("App").select_option("finance"); told("of 8,000 characters used")
        sign_out(page); expect(comes(lambda:page.evaluate("notesBox.childElementCount"),0)==0,"notes stay after signing out")
        expect(not errors,f"page errors: {errors}")
print("\n".join(problems) if problems else "ok"); sys.exit(bool(problems))
