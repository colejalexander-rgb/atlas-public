"""RECORD-8 in Chromium: the record, a version and its files, and the files kept with an application. Every person and record is made up."""
import base64, json, sys, tempfile, urllib.request
from browser_case import CUT, NAMELESS, SMALL, TOKEN, browser, comes, looks, picture, section, server, sideways, sign_in, sign_out
from smoke_jobdraft import call, records
from test_job_day import fit, many
from test_job_record import PASTED

problems = []
def expect(ok,what): problems.append(what) if not ok else None
def views(page,name):
    size = page.viewport_size
    for width,theme in looks(page,(320,390,768,1440)):
        where = f"RECORD-8 {name} {width} {theme}"; expect(not sideways(page),where+" scrolls sideways")
        for what,look in (("too small",SMALL.replace("#jobday button","#jobday .jobrecord button")),("cut off",CUT),("no name",NAMELESS)): found = page.evaluate(look); expect(not found,f"{where}: {what} {found}")
        picture(page,f"record-{name}-{width}-{theme}")
    page.set_viewport_size(size)

def main():
    with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
        records(url,postings=many(1,2,description="Reconciled claim payments. Test cases."),ratings=[fit(1,90),fit(2)])
        context = b.new_context(viewport=dict(width=1440,height=900),accept_downloads=True); page = context.new_page(); errors = []; page.on("pageerror",lambda e:errors.append(str(e)))
        box = page.locator("#jobday"); text = lambda:box.inner_text(); press = lambda name:box.get_by_role("button",name=name,exact=True); field = lambda name:box.get_by_label(name,exact=True)
        def says(words): expect(comes(lambda:words in text(),True),f"not said: {words}: {text()[-1500:]}")
        tab = lambda name:box.locator(".jobviews button",has_text=name).click()
        sign_in(page,url); section(page,"Apps"); tab("Resumes"); says("Bring in a resume")
        field("Paste the text of a resume").fill(PASTED); page.evaluate("loadRecord()"); page.wait_for_timeout(300); expect(field("Paste the text of a resume").input_value()==PASTED,"RECORD-8 a reading takes the pasted text")
        press("Bring it in").click(); says("All of it is to check."); says("Lines to check"); says("Your files need your name and contact details."); expect("Not used from what you brought in" in text() and "Robin Sample" in text(),"RECORD-2 what was left over")
        views(page,"imported")
        press("Add name and contact").click(); field("Your name").fill("Robin Sample"); field("Contact details, one on each line").fill("robin@example.com"); page.evaluate("loadRecord()"); page.wait_for_timeout(300); expect(field("Your name").input_value()=="Robin Sample","RECORD-8 a reading takes the typed name"); press("Save").click(); says("Nothing was sent."); says("Robin Sample · robin@example.com")
        while press("All of it is right").count():
            n = press("All of it is right").count(); press("All of it is right").first.click(); expect(comes(lambda:press("All of it is right").count(),n-1)==n-1,"RECORD-8 marking an entry")
        says("All of it is checked.")
        press("Close the source document").click(); expect(not box.locator(".day-card",has_text="Operations Analyst").count(),"RECORD-9 a closed document shows its entries")
        # One press from another tab shows the source document and the versions (RECORD-9).
        tab("Today"); tab("Resumes"); says("Source document"); says("Resume versions"); views(page,"closed")
        tab("Today"); press("Source document and resumes").click(); says("All of it is checked."); press("Open the source document").click(); says("The source document"); expect(not box.locator(".recordopen input[type=checkbox]").count(),"RECORD-9 a checked line has a box")
        # A change of one entry, typed words kept over a reading.
        box.locator(".day-card",has_text="Operations Analyst").get_by_role("button",name="Change",exact=True).click(); field("Lines, one fact on each").fill("Reconciled 450 claim payments a week\nWrote the test cases"); page.evaluate("loadRecord()"); page.wait_for_timeout(300); expect(field("Lines, one fact on each").input_value().startswith("Reconciled 450"),"RECORD-8 a reading takes what is typed"); press("Save").click(); says("Saved."); says("Reconciled 450 claim payments a week")
        # Another tab saved this entry meanwhile, and another one is opened over typed words.
        clerk = box.locator(".day-card",has_text="Inventory Clerk"); clerk.get_by_role("button",name="Change",exact=True).click(); field("Place").fill("Aisle 2")
        box.locator(".day-card",has_text="Lakeside College").get_by_role("button",name="Change",exact=True).click(); says("is not saved"); expect(field("Place").input_value()=="Aisle 2","RECORD-8 typed words are thrown away")
        d = call(url,"job-search/record"); d["entries"][1]["lines"].append(dict(id="",text="Added elsewhere",checked=True,ask="")); call(url,"job-search/record",dict(revision=d["revision"],entries=json.dumps(dict(entries=d["entries"])))); page.evaluate("loadRecord()"); page.wait_for_timeout(300)
        press("Save").click(); says("changed elsewhere"); expect("Added elsewhere" in json.dumps(call(url,"job-search/record")["entries"]),"RECORD-1 another tab's line is lost"); press("Cancel").click(); says("Added elsewhere")
        box.locator(".day-card",has_text="Inventory Clerk").get_by_role("button",name="Change",exact=True).click(); field("Place").fill("Aisle 3")
        d = call(url,"job-search/record"); call(url,"job-search/record",dict(revision=d["revision"],entries=json.dumps(dict(entries=[x for x in d["entries"] if x["title"]!="Inventory Clerk"])))); page.evaluate("loadRecord()"); says("An entry that was removed elsewhere")
        press("Save").click(); says("changed elsewhere"); press("Save").click(); says("Saved."); says("Aisle 3")
        field("Name of a new version").fill("Analyst"); press("Add it").click(); says("Added with everything in it.")
        with page.expect_download() as got: press("Download PDF: Analyst").click()
        expect(got.value.suggested_filename=="Resume - Analyst.pdf","RECORD-9 a file from the list"); press("Open Analyst").click(); says("The PDF is one page."); views(page,"version")
        box.get_by_label("Counted stock",exact=True).uncheck(); says("Save the version to see"); press("Save the version").click(); says("The PDF is one page."); expect("Counted stock" not in box.get_by_role("region",name="The text of this version",exact=True).text_content(),"RECORD-3 an unticked line stays")
        for name,start in (("Download PDF",b"%PDF"),("Download Word",b"PK")):
            with page.expect_download() as got: press(name).click()
            with open(got.value.path(),"rb") as f: expect(f.read(4).startswith(start) and got.value.suggested_filename.startswith("Resume - Analyst."),"RECORD-5 the file "+name)
        # On the page for applying, and kept with the application.
        tab("Today"); box.locator(".jobline-pick").first.click(); press("Get ready to apply").click(); says("Made from your record."); expect(box.locator("select").first.input_value()=="Analyst","RECORD-8 the version is chosen")
        with page.expect_download(): press("Download PDF").click()
        views(page,"apply"); page.wait_for_timeout(700); press("I sent it").click(); says("marked as applied"); tab("Applied"); box.locator("button",has_text="Garden").first.click(); page.get_by_role("button",name="Your application",exact=True).click(); says("that you downloaded for this job.")
        with page.expect_download() as got: press("Download Word").click()
        expect(got.value.suggested_filename=="Resume - Analyst.docx","RECORD-6 the kept file")
        views(page,"kept"); sign_out(page); expect(page.evaluate("!record.data&&!record.box") and "Robin" not in page.content(),"RECORD-1 what stays behind"); expect(not errors,"script errors: "+"; ".join(errors))
    print("\n".join(problems) or "JOB-31 in the browser: all checks passed"); sys.exit(bool(problems))
if __name__=="__main__": main()
