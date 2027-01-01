# The page in Safari's engine

*Last edited 31 December 2026.*

*State: development. Waits for a real iPhone: keyboard, date pickers, notch and the Home Screen.*

## SAFARI-01 v1

30 December 2026. The owner agreed on 30 December 2026 to a list of overnight work that this belongs to. The Orbit redesign was tested at seven widths, but only in Chromium, and the owner's phone uses Safari. Refines UI-01, PAGE-01 and ORBIT-01. Owner acceptance is pending.

**Outcome.** Every section and app of Atlas opens at iPhone size in WebKit, the engine of Safari, dark and light, and looks and works as in Chromium. A small check on every pull request keeps it that way.

**Starting point.** Code: b03e249. All 35 browser checks use Chromium. Run in WebKit by hand, 30 hold, 4 stop only at a tool that Chromium alone has, and 1 fails. That one and the pictures show three faults: Safari draws a list in its own grey and 52 pixels high beside boxes of 44, the message "Saved" with its Undo can lie over the phone's bottom bar in either engine, and the search turns round what was typed when the window passes 1,150 pixels while it is open.

**Reuse.** Playwright, already used for the browser checks, brings its own WebKit. No new package.

**Affected files.** atlas/index.html, atlas/browser_case.py, atlas/smoke_layout.py, the new atlas/smoke_safari.py, verify.py, .github/workflows/verify.yml, README.md, DEVELOPMENT.md.

**Exclusions.** No change to what the page shows or does beyond the three faults. No change to a repository setting and no new required job. No claim about a real iPhone: WebKit on Linux has no iPhone keyboard, picker, notch, toolbar or font, and does not open Atlas from the Home Screen. Passkeys are not covered, because the pretend passkey exists only in Chromium.

1. SAF-1. Every page. All ten sections and five apps, with made-up records, open at 393 by 659 pixels with touch, dark and light. Nothing leaves the screen, text keeps its contrast, every control is at least 40 pixels high and has a label, and no script error is logged. The panel of agents and the search open over an app.
2. SAF-2. Lists. A list has the color and height of the boxes beside it, in both themes and both engines, with an arrow. It still opens the system's own menu.
3. SAF-3. The bottom bar. Nothing on a page lies over its buttons.
4. SAF-4. Typing. The search keeps the cursor behind what was typed. No box has letters under 16 pixels, because an iPhone zooms in on those.
5. SAF-5. Standing check. It runs on every pull request as a job of its own beside the others, and the required job named browser passes only when it passed. It adds no waiting: it takes no longer than the slowest share. Each of the three faults, put back, makes it fail.
6. SAF-6. By hand. `python verify.py --browser` runs it where WEBKIT_PATH is set and says so where it is left out.

**Rollback target.** Revert the implementation commit. No data changes.
