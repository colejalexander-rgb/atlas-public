"""INCOME-07 in Chromium: the strategy lab's page, off and with made-up rules. No exchange is asked."""
import glob, json, sqlite3, tempfile, time
from browser_case import browser, picture, section, server, sideways, sign_in

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    p=b.new_context(viewport=dict(width=390,height=844)).new_page(); errs=[]; p.on("pageerror",lambda e:errs.append(str(e))); sign_in(p,url)
    section(p,"Apps","Income experiments"); p.locator("#income>.tabs").get_by_text("Strategy lab",exact=True).click()
    p.get_by_text("No rule has been tried yet").wait_for()
    c=sqlite3.connect(glob.glob(d+"/*.db")[0])
    f=lambda m,n:json.dumps(dict(n=n,days=40,mean=m,t=2.0))
    for i,(st,why) in enumerate([("live",""),("locked","Did not hold up on the locked days"),("screen","No profit that stands out on the older days")]):
        c.execute("insert into income_lab_rules values(?,?,?,?,?,?,?,null)",(f"{i+2}|no|9|UHSFO",st,why,f(2.4,120),f(3.8,40),None,time.time() if st=="live" else None))
    c.commit(); c.close(); p.reload(); sign_in(p,url); section(p,"Apps","Income experiments"); p.locator("#income>.tabs").get_by_text("Strategy lab",exact=True).click()
    p.get_by_text("3 rules tried").wait_for(); picture(p,"strategy-lab"); assert not sideways(p)
    assert not sideways(p) and not errs,errs
