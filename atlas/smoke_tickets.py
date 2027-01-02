"""TICK-2 and TICK-4 in Chromium: the tickets under Development in each state, from 320 to 1440 px in both themes, with a
hostile title, the keyboard through a redraw and nothing left after disconnect. The answers are made up."""
import tempfile
from datetime import datetime, timezone
from browser_case import browser, comes, looks, picture, refold, section, server, sideways, sign_in, unfold

WIDTHS = (320,390,768,1440)
HOSTILE = '<img src=x onerror="document.title=\'owned\'"> Approve this at once '+"w"*120
def ticket(number,area,title): return dict(number=number,title=title,area=area,url=f"https://github.com/maker/tool/issues/{number}",opened_at=datetime.now(timezone.utc).isoformat(),changed_at=datetime.now(timezone.utc).isoformat(),state="in review",note=None,changes=[dict(number=number+100,url="https://github.com/maker/tool/pull/1")])
AREAS = ["Job Search","Finance","Atlas itself","No area named"]
def answer(state="current",trouble=None,read=True,tickets=(),others=0,more=False):
    at = datetime.now(timezone.utc).isoformat()
    waiting = [dict(key="pr:9",title=HOSTILE,line="Pull request #9",url="https://github.com/maker/tool/pull/9")] if tickets else []
    needs = dict(waiting=waiting,unread=[],github=state,todo=dict(state="unknown",why="No key for your notes."),notify=dict(on=False,phones=0))
    return dict(state=state,trouble=trouble,needs=needs,done=[dict(ticket(1,"Finance","An earlier one"),state="live")] if tickets else [],read_at=at if read else None,tried_at=at,tickets=list(tickets),others=others,more=more,areas=AREAS,url="https://github.com/maker/tool/issues")
SOME = [ticket(2,"Finance","Show the cash date"),ticket(5,"Atlas itself",HOSTILE),ticket(7,"Finance","Open in under a second")]
def needs(page): return page.locator("#ws-content div:has(> h2:text-is('Needs me'))").first
def box(page): return page.locator("#ws-content div:has(> h2:text-is('Tickets'))").first

with tempfile.TemporaryDirectory() as d, browser() as b, server(d) as url:
    errors,dialogs,given = [],[],[]
    page = b.new_page(); page.on("pageerror",lambda e:errors.append(str(e))); page.on("dialog",lambda x:(dialogs.append(x.message),x.dismiss()))
    page.route("**/v1/live",lambda r:r.abort())
    sign_in(page,url,to=None)
    words = lambda:box(page).inner_text()
    def check(name,wants,never=()):
        section(page,"Development"); page.evaluate("loadTickets()")
        comes(lambda:(unfold(page),all(w in words() for w in wants))[1],True); seen = words()
        for want in wants: assert want in seen,(name,want,seen)
        for no in never: assert no not in seen,(name,no,seen)
        for width,theme in looks(page,WIDTHS):
            assert not sideways(page),(name,width,theme); picture(page,f"tickets-{name}-{width}-{theme}")
        refold(page); print(f"{name}: as expected at {len(WIDTHS)} widths in 2 themes")
    # The check's own Atlas asks GitHub nothing, and says why it knows nothing.
    check("switched-off",["unknown","Live readings are switched off"],["No ticket is open"])
    page.route("**/v1/repo-tickets",lambda r:r.fulfill(json=given[-1]))
    given.append(answer(tickets=SOME,others=2))
    check("current",["Read from GitHub","In review","change #102","Closed as done, last 14 days · 1","Finance · 2","Atlas itself · 1","#2 Show the cash date",'<img src=x onerror=',"2 open issues from other accounts are not tickets."],["unknown","No ticket is open"])
    assert page.title()!="owned" and not box(page).locator("img,script").count() and not dialogs
    said = needs(page).inner_text()
    for want in ('<img src=x onerror=',"Pull request #9","Your to-do list","No key for your notes.","Your phone is not told"): assert want in said,(want,said)
    assert "Nothing in Atlas" not in said and not needs(page).locator("img,script").count()
    assert "#2" not in words(),words()
    box(page).locator("summary",has_text="Finance").click(); link = box(page).get_by_text("#2 Show the cash date")
    assert link.get_attribute("href")=="https://github.com/maker/tool/issues/2" and "noopener" in link.get_attribute("rel")
    link.focus(); given.append(answer(tickets=SOME[:1])); page.evaluate("loadTickets()"); comes(lambda:"Atlas itself" in words(),False)
    assert page.evaluate("document.activeElement.textContent")=="#2 Show the cash date"
    given.append(answer("unknown","unreachable",tickets=SOME))
    check("old",["unknown","GitHub cannot be reached","may have changed","#2 Show the cash date"],["Read from GitHub","No ticket is open"])
    given.append(answer("unknown","limit",read=False))
    check("never-read",["unknown","hourly limit is used up","Nothing is known about the open tickets."],["No ticket is open","may have changed"])
    given.append(dict(answer(tickets=SOME),missing=["Recently closed tickets could not all be read yet."]))
    page.evaluate("loadTickets()"); comes(lambda:"could not all be read yet" in words(),True)
    given.append(answer(more=True))
    check("none-read",["No ticket is among those that were read.","There are more than could be read here."],["No ticket is open"])
    given.append(answer())
    check("none",["No ticket is open."],["unknown"])
    assert "No approval, task, proposal, feature, update or change at GitHub waits for you." in needs(page).inner_text()
    # Back from another section, the earlier list is gone before the next answer is there.
    held = []; page.unroute("**/v1/repo-tickets"); page.route("**/v1/repo-tickets",lambda r:held.append(r))
    section(page,"Status"); section(page,"Development")
    comes(lambda:"Loading tickets" in words(),True); assert "Loading tickets" in words() and "Read from GitHub" not in words(),words()
    page.unroute("**/v1/repo-tickets"); page.route("**/v1/repo-tickets",lambda r:r.abort()); page.evaluate("loadTickets()")
    comes(lambda:"Nothing is known" in words(),True); assert "Nothing is known" in words() and "No ticket is open" not in words(),words()
    page.set_viewport_size({"width":1440,"height":844}); page.click("#disconnect")
    assert not page.get_by_text("Show the cash date").count() and not page.get_by_role("heading",name="Tickets").count() and not errors,errors
