"""Offline file:// smoke test using locally installed Chromium + Playwright."""
from pathlib import Path
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser=p.chromium.launch(executable_path="/usr/bin/chromium",args=["--no-sandbox","--disable-dev-shm-usage"])
    page=browser.new_page(viewport={"width":390,"height":844},is_mobile=True,has_touch=True)
    errors=[]; network=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.on("request",lambda req:network.append(req.url) if req.url.startswith(("http://","https://")) else None)
    page.goto((Path(__file__).resolve().parent/"dashboard.html").as_uri())
    assert page.get_by_text("Synthetic · no live watches",exact=True).is_visible()
    assert page.locator("#hosts .card").count()==2
    assert page.locator("#local .card").count()==3
    assert page.locator("#watches .card").count()==4
    assert "Feed: paused" in page.locator("#hosts").inner_text()
    assert "Current condition unverified" in page.locator("#local").inner_text()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.select_option("#scenario","fresh")
    assert "No active alerts in complete sample" in page.locator("#local").inner_text()
    page.select_option("#scenario","outage")
    assert "Host outage" in page.locator("#hosts").inner_text()
    assert page.get_by_text("1 active sample alert(s)",exact=True).count()==1
    page.select_option("#scenario","recovery")
    assert "RECOVERY" in page.locator("#events").inner_text()
    page.select_option("#scenario","paused")
    assert "No current report" in page.locator("#watches").inner_text()
    assert "No active alerts" not in page.locator("#local").inner_text()
    page.select_option("#scenario","failed")
    assert "Feed: error" in page.locator("#local").inner_text()
    page.click("#theme");assert page.locator("html").get_attribute("class")=="light"
    page.set_viewport_size({"width":1200,"height":900})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert not errors, errors
    assert not network, network
    print("PASS: Chromium file:// mobile and desktop rendering; six scenarios, light/dark, no page errors, no HTTP requests.")
    browser.close()
