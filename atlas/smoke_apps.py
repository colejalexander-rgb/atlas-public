"""The walkthrough in DESIGN.md on a shift and a follow-up, in Chromium: why a shift falls short and what each follow-up needs."""
import json, sys, tempfile, urllib.request
from browser_case import TOKEN, browser, looks, picture, section, server, sideways, sign_in

problems = []
def expect(ok,what): problems.append(what) if not ok else None

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    page = b.new_page(viewport=dict(width=390,height=844)); errors = []; page.on("pageerror",lambda e:errors.append(str(e))); sign_in(page,url)
    # The owner's GigCheck shows their own records. Another sign-in sees the made-up shifts.
    ask = urllib.request.Request(url+"/v1/identities",json.dumps(dict(request_id="p",name="phone",scopes=["read"])).encode(),{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    with urllib.request.urlopen(ask,timeout=10) as r: phone = json.load(r)["token"]
    page.click("#disconnect"); sign_in(page,url,phone)
    section(page,"Apps","GigCheck"); row = lambda text:page.locator("#ws-content .item",has_text=text)
    # Worked out by hand. 240 minutes at $25 is $100, and $21.00 of driving cost makes $121.00 needed against $100.00 paid.
    seen = row("2026-12-27 · Mixed").inner_text(); expect("$21.00 short of $25.00 an hour. The pay covered the time. Then driving cost $21.00 took it below." in seen,seen)
    # 62.5 minutes is $26.05, with $35.00 and $1.25 on top $62.30 needed against $10.00 paid.
    seen = row("2026-12-29 · Example").inner_text(); expect("$52.30 short of $25.00 an hour. The pay was too low for the time, before driving cost $35.00 and tolls $1.25." in seen,seen)
    expect("Shifts below $25.00 an hour\n4 of 4" in page.locator("#ws-content").inner_text(),"the count of short shifts")
    sums = row("2026-12-27 · Mixed").locator("details"); expect(not sums.locator("p").is_visible(),"the arithmetic is open before it is asked for"); sums.locator("summary").click()
    expect("$100.00 paid, less driving cost $21.00, leaves $79.00 for 240 minutes. That is $19.75 an hour." in sums.inner_text(),sums.inner_text())
    met = page.evaluate("shiftRow({date:'d',app:'a',payCents:3000,vehicleCents:400,tollCents:100,preTaxCents:2500,spendableCents:2000,hourlyCents:2500,miles100:1000,minutes100:6000}).innerText"); expect("Met $25.00 an hour." in met and "short" not in met,"exactly the goal: "+met)
    for width,theme in looks(page,(320,390,768,1440)): expect(not sideways(page),f"GigCheck {width} {theme} scrolls sideways"); picture(page,f"shifts-{width}-{theme}")
    section(page,"Apps","Job Search"); late = row("Overdue: Specialist Analyst").inner_text(); today = row("Due today: Records Systems Analyst I").inner_text()
    expect("1 day late · Fictional Works · not applied yet" in late and "Settle first: employer hiring rule unknown" in late,late); expect("Fictional Works · applied" in today and "late" not in today,today)
    for width,theme in looks(page,(320,390,768,1440)): expect(not sideways(page),f"Job Search {width} {theme} scrolls sideways"); picture(page,f"followups-{width}-{theme}")
    section(page,"Apps","Finance"); seen = page.locator("#ws-content").inner_text(); order = [seen.find(w) for w in ("1 bill needs a look: phone.","phone · due","insurance · due","rent · due","Cash runway","Bank entries","Sample income")]
    expect(-1 not in order and order==sorted(order),f"Finance does not start with the missing bill: {order}"); expect("no payment found" in seen,"the missing bill does not say why")
    for width,theme in looks(page,(320,390,768,1440)): expect(not sideways(page),f"Finance {width} {theme} scrolls sideways"); picture(page,f"finance-{width}-{theme}")
    expect(not errors,str(errors))
if problems: print("\n".join(problems)); sys.exit(f"{len(problems)} problems")
print("Each shift says why it falls short and each follow-up what it needs, at 4 widths in 2 themes")
