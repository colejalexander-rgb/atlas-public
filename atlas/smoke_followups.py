"""JOB-02 criterion JOB-3 in Chromium: late, due today and nothing due, at four widths in both themes."""
import json, tempfile, urllib.request
from browser_case import TOKEN, browser, looks, picture, section, server, sideways, sign_in

def facts(page): return dict(zip(page.locator("#ws-content .facts dt").all_inner_texts(),page.locator("#ws-content .facts dd").all_inner_texts()))

def check(page,day,late,today):
    for width,theme in looks(page):
        section(page,"Apps","Job Search")
        where,seen = f"{day} {width} {theme}",facts(page)
        assert (seen[f"Overdue on {day}"],seen["Due today"])==(str(late),str(today)),(where,seen)
        rows = [page.locator("#ws-content .item span",has_text=t).count() for t in ("Overdue: ","Due today: ")]
        assert rows==[late,today],(where,rows)
        nothing = page.get_by_text(f"No follow-ups are due by {day}.")
        assert nothing.is_visible()==(late+today==0),where
        for row in page.locator("#ws-content .item span",has_text=": ").all(): assert row.is_visible(),where
        assert not sideways(page),where+" scrolls sideways"
        picture(page,f"followups-{day}-{width}-{theme}")
    print(f"As of {day}: expected and saw {late} overdue and {today} due today at 4 widths in 2 themes")

with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    print("Chromium",b.version)
    # The owner's Job Search holds their own records. Another sign-in sees the made-up ones.
    ask = urllib.request.Request(url+"/v1/identities",json.dumps(dict(request_id="p",name="phone",scopes=["read"])).encode(),{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
    with urllib.request.urlopen(ask,timeout=10) as r: phone = json.load(r)["token"]
    page = b.new_page(); sign_in(page,url,phone); check(page,"2027-01-04",1,1); page.close()
    # The portal has no date picker, so the empty day is asked for on the way to the server, which still works it out.
    page = b.new_page(); page.route("**/v1/apps",lambda r:r.continue_(url=r.request.url+"?as_of=2027-01-02"))
    sign_in(page,url,phone); check(page,"2027-01-02",0,0)
    page.click("#disconnect"); assert page.locator("#ws-content").inner_text()==""
