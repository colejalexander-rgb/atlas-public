"""NEWS-01 in a real browser: the list after an update, one tap to close it, and the history under Settings. Everything here is made up."""
import os, tempfile
from browser_case import TOKEN, browser, looks, server, sign_in, tab

problems = []
def expect(ok,what): problems.append(what) if not ok else None

if __name__=="__main__":
    with tempfile.TemporaryDirectory() as d, server(d) as url, browser() as b:
        page = b.new_page(viewport=dict(width=1440,height=900)); errors = []; page.on("pageerror",lambda e:errors.append(str(e)))
        sign_in(page,url,to=None,news=True); box = page.locator("#whatsnew"); box.wait_for()
        got = box.get_by_role("button",name="Got it")
        expect("Atlas says what is new" in box.inner_text(),"NEWS-1 not listed: "+box.inner_text())
        for width,theme in looks(page,(360,1440)):
            expect(page.evaluate("document.documentElement.scrollWidth<=innerWidth"),f"{width} {theme} scrolls sideways")
            expect(got.bounding_box()["height"]>=43.5,f"{width} {theme}: Got it is too small")
            if folder := os.getenv("ATLAS_SHOTS"): page.screenshot(path=f"{folder}/news-{width}-{theme}.png")
        page.set_viewport_size(dict(width=1440,height=900))
        page.click("#disconnect"); expect(not page.get_by_text("Atlas says what is new").count(),"NEWS-5 left on the page after sign-out")
        page.reload(); page.locator("#token").wait_for(); expect(not box.is_visible(),"NEWS-5 opened over the sign-in")
        sign_in(page,url,to=None,news=True); box.wait_for()
        tab(page,"Status").click(); expect(not box.is_visible(),"NEWS-1 in the way outside Today"); tab(page,"Today").click()
        got.click(); box.wait_for(state="hidden")
        other = b.new_page(); sign_in(other,url,to="Settings",news=True); past = other.locator("#settings .host",has=other.get_by_role("heading",name="What’s new",exact=True))
        past.get_by_text("Atlas says what is new").wait_for(); expect(not other.locator("#whatsnew").is_visible(),"NEWS-2 it came back")
        if folder := os.getenv("ATLAS_SHOTS"): other.screenshot(path=f"{folder}/news-settings.png",full_page=True)
        expect(not errors,f"page errors: {errors}")
    print("\n".join(problems) or "What is new: passed"); raise SystemExit(bool(problems))
