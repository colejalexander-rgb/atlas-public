"""CAREER-8 in Chromium: the weekly look at the direction, off, with its yes, and with its suggestions. Every record is made up."""
import json, sys, tempfile
from browser_case import browser, comes, section, server, sign_in, sign_out
from smoke_jobdraft import EVIL, call, expect, problems, reading, records, views
from test_job_day import fit, id, many

A = "job-search-owner"
with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
    records(url,postings=many(1,2,3),ratings=[fit(n,kw_missing='["compost"]') for n in (1,2,3)]); worker = call(url,"identities",dict(name="w",scopes=["worker"]))["token"]
    for n in (1,2): call(url,"job-search/decide",dict(posting=id(n),version=call(url,"job-search/postings/"+id(n))["change"]["version"],change='{"status":"applied"}'))
    page = b.new_page(viewport=dict(width=1440,height=900)); errors = []; page.on("pageerror",lambda e:errors.append(str(e))); box = page.locator("#jobday"); text = lambda:box.inner_text(); press = lambda name:box.get_by_role("button",name=name,exact=True)
    def says(words): expect(comes(lambda:words in text(),True),f"CAREER-8 not said: {words}: {text()[-1200:]}")
    card = page.locator("#jobowner"); told = lambda words:expect(comes(lambda:words in card.inner_text(),True),f"CAREER-8 not said on the Agents page: {words}")
    def applied(): section(page,"Apps"); page.locator(".jobviews button",has_text="Applied").click()
    # Without a Product Owner nothing stands there. With one it says that it is off, and leads to what it sends.
    sign_in(page,url); section(page,"Apps"); applied(); says("What gets answers"); expect("Where your search is going" not in text(),"CAREER-8 a look that nobody set up"); call(url,"owners",dict(area="job-search")); page.evaluate("loadOwner()"); says("It is off."); press("Look at what it sends").click(); told("Once a week it reads how your applications went")
    part = card.locator(".ownerpart",has=page.locator("summary",has_text="The weekly look at your direction")); part.get_by_role("button",name="Show the exact text").click(); told("How the applications went"); expect(part.get_by_role("region",name="Text",exact=True).text_content()==call(url,f"owners/{A}/preview?kind=career")["text"],"CAREER-3 another text is shown"); views(page,"sends","CAREER-8")
    part.get_by_role("button",name="Yes, send this to Claude").click(); comes(lambda:call(url,"owners")["owners"][0]["career"]["agreed_epoch"] is not None,True); o = call(url,"owners")["owners"][0]; expect(o["career"]["agreed_epoch"] and not o["agreed_epoch"],"CAREER-1 the yes covers the daily look, or none")
    call(url,"providers/claude/switch",dict(revision=1,enabled=True)); call(url,f"crew/{A}/switch",dict(revision=o["crew_revision"],enabled=True)); reading(url); call(url,f"owners/{A}/settings",dict(revision=o["revision"],hour=0,trial=None))
    # A review: few applications, a number that Atlas did not count, and hostile text.
    r = call(url,f"owners/{A}/begin",dict(provider="claude"),worker); expect(r["kind"]=="career","CAREER-1 another run begins: "+json.dumps(r)); call(url,f"owners/runs/{r['run']}/give",dict(claim=r["claim"],outcome="answered",model="pretend",text=json.dumps(dict(note="Too early to say. "+EVIL,suggestions=[dict(kind="skill",say="Learn compost. "+"W"*200,because="3 of 77 ask for it."),dict(kind="role",say="Try zoos.",because="x")]))),worker)
    page.evaluate("loadOwner()"); applied(); says("Look at your direction on"); says("by the pretend AI. Only a try, not advice."); says("Learn compost."); says("Not in what Atlas counted: 77."); says("1 suggestion left out"); expect("Try zoos" not in text() and not page.evaluate("window.ran") and not box.locator("img").count(),"CAREER-4 or hostile text"); views(page,"review","CAREER-8")
    press("Open your resume texts").click(); says("What drafts are made from"); section(page,"Agents"); page.evaluate("loadOwner()"); card.locator("summary",has_text="Its runs").click(); told("Look at your direction on"); card.get_by_role("button",name="Read run 1",exact=True).click(); told("Too early to say.")
    sign_out(page); expect("Learn compost" not in page.content(),"what stays behind"); expect(not errors,"script errors: "+"; ".join(errors))
print("\n".join(problems) or "JOB-25 in the browser: all checks passed"); sys.exit(bool(problems))
