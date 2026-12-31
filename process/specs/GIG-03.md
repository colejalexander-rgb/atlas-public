# The GigCheck screen

*Last edited 31 December 2026.*

*State: aside.*

## GIG-03 v1

30 December 2026. Part of CONTINUITY-01, for roadmap G3. The owner asked on 30 December 2026 for the imported apps to follow [DESIGN.md](../../DESIGN.md). Owner acceptance is pending.

**Outcome.** Under Apps > GigCheck the owner checks an offer, logs a shift, sees the week against its goal and changes the costs, on Atlas's own records and in Atlas's design. Nothing the older app's screen did is missing.

**Starting point.** Code: 354c844. GIG-02 keeps the records. The page shows made-up shifts and an offer form with its own fixed goal and cost.

**Affected files.** atlas/index.html, atlas/gig.py, atlas/test_gig.py, atlas/test_ui.cjs, atlas/test_page.py, atlas/render.cjs, atlas/smoke_gig.py, atlas/smoke_apps.py, atlas/smoke_browser.py, atlas/smoke_states.py, verify.py.

**Exclusions.** The older app keeps running. No phone shortcut, no import button, no new sign-in or scope. Job Search and Finance stay sample pages.

1. SCREEN-1. One offer check with the saved goal and costs. $12.00 for 6 miles gives a time budget of 31 minutes at $20 an hour and $0.25 a mile. Miles back, tolls, total minutes and a Spark bonus are optional. With minutes it also gives the hourly figure and the least pay to ask. For $12.50, 6.4 miles there and back, 38 minutes, a $1.25 toll, $25 an hour and $0.35 a mile that is $10.69 an hour and $21.57. Changing a field clears the old answer.
2. SCREEN-2. A shift is logged, shown with how it adds up, removed and put back. After a lost answer, pressing again saves it once. A refused shift keeps what was typed and says what to correct.
3. SCREEN-3. The first thing on the page is what is left of the weekly goal, with the hours it takes. Below it are the week, weekdays, times of day and platforms. With no shifts it says so and shows no made-up zero rate.
4. SCREEN-4. Settings set the goal, the hourly target, the cost per mile or a vehicle to work it out from, and the extra miles. A change made elsewhere in the meantime is not overwritten.
5. SCREEN-5. The owner's records are never called sample data, and sample data is never called theirs. Another sign-in sees the made-up page, marked as such. Signing out removes the records from the page. When Atlas does not answer, the page says so and keeps what was typed.
6. SCREEN-6. At 320, 390, 430, 768 and 1440 pixels in both themes nothing scrolls sideways, every control has a label and is at least 44 pixels high, and the keyboard reaches all of it.

**Rollback target.** Revert the implementation commit. The records stay in Atlas.
