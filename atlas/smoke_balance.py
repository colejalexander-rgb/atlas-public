"""The balance over 7, 30 and 90 days in the Finance app (ORBIT-01, ORB-13), in a real browser. Everything here is made up."""
import contextlib, io, json, os, sys, tempfile
from datetime import date, timedelta
from pathlib import Path
from browser_case import browser, comes, looks, picture, section, server, sideways, sign_in, TOKEN
import ledger_import

problems = []
def expect(ok,what): problems.append(what) if not ok else None
SMALL = "[...document.querySelectorAll('#fin button,#fin summary')].filter(n=>n.offsetParent&&n.getBoundingClientRect().height<44).map(n=>n.textContent)"

NOW = date(2026,12,30)
GONE = {3,4,20}      # days ago without a balance
VALUE = lambda ago:10878.37-ago*10+(500 if ago==5 else 0)-(700 if ago==12 else 0)
def files(days):
    kept = [dict(date=str(NOW-timedelta(days=n)),netLiquidPosition=VALUE(n)) for n in days]
    return {"finance-data":dict(accounts={"a":dict(id="a",name="Everyday",type="depository",subtype="checking",currency="USD",ledger="10878.37",balanceDate=str(NOW),source="feed")},transactions={"t":dict(id="t",accountId="a",amount="12.50",date=str(NOW),description="Kite Shop",status="posted")},**(dict(balanceSnapshots=kept) if kept else {}))}
def bring(folder,url,data):
    for name,rows in data.items(): (folder/(name+".json")).write_text(json.dumps(rows),encoding="utf8")
    said = io.StringIO()
    with contextlib.redirect_stdout(said),contextlib.redirect_stderr(said): code = ledger_import.main([str(folder),"--url",url,"--replace"])
    expect(code==0,"the import: "+said.getvalue())

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    os.environ["ATLAS_OWNER_TOKEN"] = TOKEN; copy = Path(d)/"copy"; copy.mkdir()
    page = b.new_page(viewport=dict(width=1440,height=900)); errors = []; page.on("pageerror",lambda e:errors.append(str(e)))
    page.clock.set_fixed_time("2026-12-30T17:00:00"); card = page.locator("#fin .balance"); text = lambda:card.inner_text(); reading = lambda:card.locator(".reading").inner_text()
    # None is kept yet: the page says so and draws nothing.
    bring(copy,url,files(())); sign_in(page,url); section(page,"Apps","Finance"); card.wait_for()
    expect("No daily balance is kept yet" in text() and not card.locator("svg").count(),"ORB-13 without a balance: "+text())
    bring(copy,url,files(n for n in range(60) if n not in GONE)); page.evaluate("loadFin()"); card.locator("svg").wait_for()
    # Thirty days first. The figures by hand from VALUE.
    expect(all(w in text() for w in ("$10,878.37","Up $290.00 from Dec 1, 2026 to Dec 30, 2026.","$10,588.37 on Dec 1, 2026","$10,058.37 on Dec 18, 2026","$11,328.37 on Dec 25, 2026","3 days of 30 without a balance: Dec 10, 2026, Dec 26, 2026 to Dec 27, 2026.","last balance read from the bank","did not answer for counts at its last known balance")),"ORB-13 thirty days: "+text())
    lines = card.locator(".loc-line"); expect(lines.count()==3,"ORB-13 a line crosses a gap: "+str(lines.count()))
    pick = lambda n:card.get_by_role("button",name=f"{n} days",exact=True); expect(pick(30).get_attribute("aria-pressed")=="true","ORB-13 which span is chosen")
    pick(7).focus(); page.keyboard.press("Enter"); expect("2 days of 7 without a balance" in text() and "$10,818.37 on Dec 24, 2026" in text() and page.evaluate("document.activeElement.textContent")=="7 days","ORB-13 seven days by keyboard: "+text())
    pick(90).click(); expect("33 days of 90 without a balance" in text() and "$10,288.37 on Nov 1, 2026" in text(),"ORB-13 ninety days, of which sixty are kept: "+text())
    # Read by keyboard, by pointer and by touch. A missing day says so.
    pick(30).click(); plot = card.locator("svg"); expect(reading()=="Dec 30, 2026 · $10,878.37","ORB-13 the first reading: "+reading())
    plot.focus(); [page.keyboard.press("ArrowLeft") for _ in range(3)]; expect(reading()=="Dec 27, 2026 · no balance was kept" and plot.get_attribute("aria-valuetext")==reading(),"ORB-13 a gap by keyboard: "+reading())
    page.keyboard.press("Home"); expect(reading()=="Dec 1, 2026 · $10,588.37","ORB-13 Home: "+reading()); page.keyboard.press("ArrowLeft"); expect(reading().startswith("Dec 1,"),"ORB-13 before the first day"); page.keyboard.press("End")
    box = plot.bounding_box(); page.mouse.move(box["x"]+box["width"]*17/29,box["y"]+40); expect(reading()=="Dec 18, 2026 · $10,058.37","ORB-13 by pointer: "+reading())
    # The bank left an account out: its old balance is counted, and the card says so.
    left = files(range(10)); left["finance-data"]["accounts"]["a"]["syncMissing"] = True; bring(copy,url,left); page.evaluate("fin.keep=true;loadFin()"); comes(lambda:"did not answer for Everyday last time" in text(),True)
    expect("did not answer for Everyday last time, so an older balance is counted" in text(),"ORB-13 an account left out: "+text())
    # The day being read and the span stay after new records, and the keyboard stays where it was.
    pick(7).click(); plot.focus(); page.keyboard.press("Home"); bring(copy,url,files(n for n in range(60) if n not in GONE|{1})); page.evaluate("fin.keep=true;loadFin()")
    comes(lambda:"3 days of 7 without a balance" in text(),True); expect(reading().startswith("Dec 24, 2026"),"ORB-13 the day read after new records: "+reading())
    expect(page.evaluate("document.activeElement===document.querySelector('.balance svg')"),"ORB-13 a redraw takes the keyboard from the chart")
    # After midnight the day being read stays the same day, and today is only waiting.
    said = reading(); page.clock.set_fixed_time("2026-12-31T00:01:00"); pick(30).click(); plot.focus(); page.keyboard.press("ArrowLeft"); page.keyboard.press("ArrowLeft"); said = reading(); pick(30).focus(); page.evaluate("fin.keep=true;finDay()")
    expect("Today has none yet." in text() and reading()==said and "Dec 31" not in text().split("without a balance:")[1].split("\n")[0] and page.evaluate("document.activeElement.textContent")=="30 days",f"ORB-13 after midnight, {said}: "+text())
    plot.focus(); page.keyboard.press("End"); expect(reading()=="Dec 31, 2026 · no balance yet","ORB-13 today before the bank is read: "+reading())
    page.clock.set_fixed_time("2026-12-30T17:00:00"); page.evaluate("finDay()"); pick(30).click()
    for width,theme in looks(page,(320,390,768,840,1024,1150,1440)):
        expect(not sideways(page),f"ORB-17 finance {width} {theme} scrolls sideways"); expect(not page.evaluate(SMALL),f"ORB-17 finance {width}: too small {page.evaluate(SMALL)}")
        if width in (390,1440): picture(page,f"balance-{width}-{theme}")
    phone = b.new_context(viewport=dict(width=390,height=844),has_touch=True,is_mobile=True).new_page(); phone.clock.set_fixed_time("2026-12-30T17:00:00"); sign_in(phone,url); section(phone,"Apps","Finance"); plot = phone.locator("#fin .balance svg"); plot.wait_for(); plot.scroll_into_view_if_needed(); box = plot.bounding_box()
    phone.touchscreen.tap(box["x"]+1,box["y"]+40); expect(phone.locator("#fin .balance .reading").inner_text().startswith("Dec 1, 2026"),"ORB-13 by touch: "+phone.locator("#fin .balance .reading").inner_text())
    # Signing out leaves nothing of it (ORB-16).
    page.set_viewport_size(dict(width=1440,height=900)); page.click("#disconnect"); comes(lambda:page.locator("#fin").count() and page.locator("#fin").inner_text() or "","")
    expect("10,878" not in page.content() and not errors,f"ORB-16 after signing out: {errors}")
print("\n".join(problems) or "The balance over time reads as agreed."); sys.exit(bool(problems))
