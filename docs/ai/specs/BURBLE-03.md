# The Burble screen

*Last edited 1 January 2027.*

*State: installed. Waits for the owner's own use.*

## BURBLE-03 v1

30 December 2026. Follows [BURBLE-01](BURBLE-01.md), which scores weather, and [BURBLE-02](BURBLE-02.md), which keeps the settings and can fetch weather. Part of CONTINUITY-01, for roadmap G7. Requested by the owner on 30 December 2026. Owner acceptance is pending.

**Outcome.** Under Apps > Burble the owner sees the drop zones in reach with a word, a score and the reasons, and can change the settings. While fetching is off, which is the case today, the same list shows with Not known.

**Starting point.** Code: 147259e. The settings, the list, the import and the weather have routes in atlas/burble.py. burble/weather.js scores, and no page uses it. Fetching is off, and the owner has not decided about it.

**Affected files.** atlas/index.html, atlas/app.py, atlas/Dockerfile and .dockerignore, which put burble/weather.js into the page as finance/figures.js is, atlas/render.cjs, atlas/test_ui.cjs, atlas/test_page.py, atlas/smoke_burble.py, verify.py.

**Exclusions.** No scoring rule changes. The switch for fetching stays off and is not on the page. No new route, service, permission or timer that asks for weather. No load board, map or import on the page: the command of BURBLE-02 stays the way in. The older app is not touched.

1. DZVIEW-1. The list holds every drop zone that the older app would show for the chosen day, each with its word, its score, the reasons and its distance. It starts with No-Go, then Not known, then the lowest scores. It can also start with the nearest or the best. Every other drop zone on the list stands below, under the reason it is left out: too far, hidden, or its position is not known or not trusted. Example: 5 on the list, 3 in reach, 1 hidden and 1 too far gives 3 rows and 2 names below.
2. DZVIEW-2. A row opens to the figures, the points for each wish, the station and how old its report is. The No-Go limits stand on the page, with how gusts and averages count. The page says that this is weather arithmetic and not a safety decision.
3. DZVIEW-3. A missing, old or doubtful value never has a good word or a score. It reads Not known with the reason in plain words. Weather that passes 20 minutes while the page is open turns to Not known by itself.
4. DZVIEW-4. The top of the page says when the weather was fetched and how old it is, how each of the two services did, and how many stations were left out because they gave no position, with what that means.
5. DZVIEW-5. Each of these has its own words: nothing imported yet, fetching switched off, no home position, waiting, old, partly failed, wholly failed, and Atlas not answering. Off reads as a choice and not as a fault. Nothing made up is ever shown.
6. DZVIEW-6. The owner can change everything the settings route accepts: home, distance, wishes, columns, and for each drop zone whether it is always listed or hidden, and its corrected position. A refusal is shown and keeps what was typed. A change made from an old view is not saved, and says so.
7. DZVIEW-7. Only the owner's sign-in has this page. Nothing of it goes to the address bar, a log or the browser's storage, and signing out removes it.
8. DZVIEW-8. At 320, 390, 768 and 1440 pixels in both themes nothing scrolls sideways, every control has a label and is at least 44 pixels high, and the keyboard reaches all of it. A redraw keeps what is open, what is typed and where the keyboard is.

**Rollback target.** Revert the implementation commit. The settings and the list stay in Atlas.

## BURBLE-03 v2

30 December 2026. An independent review of version 1 found that a reason shared by every row could stand nowhere, that a home position could not be taken away, and that saving again after a conflict wrote over fields the owner had not touched. Nothing was published. Outcome, starting point, files, exclusions and rollback are those of version 1.

1. DZVIEW-1. As version 1.
2. DZVIEW-2. As version 1.
3. DZVIEW-3. As version 1. A reason that holds for every row stands once above the list and in each opened row. Example: the station service fails and all else is fine. Every row reads Not known, and the line above says that the reports of weather stations nearby are missing.
4. DZVIEW-4. As version 1. When the forecasts were fetched at different times, both times stand there, and what the page says about old weather holds for every row. Example: one of two forecasts is 25 minutes old. The page says that part of the weather is old, and only that drop zone has no score.
5. DZVIEW-5. As version 1. One request for the weather runs at a time from a page. Opening the page again while it runs waits for that one.
6. DZVIEW-6. As version 1, and:
   - Both home boxes empty means no home position. One filled and one empty is refused by naming the empty one. The wishes can be saved without a home position.
   - A save sends the settings as Atlas last gave them, with only what the owner changed put in. The two home numbers count as one field, and so does a corrected position with its name and code.
   - After a conflict the fields the owner did not touch show what Atlas holds now. The page names the ones that were not saved. Saving again puts only those in.
   - When Atlas already holds what the owner typed, for example because the answer to an earlier save was lost, the page says that it is saved.
7. DZVIEW-7. As version 1.
8. DZVIEW-8. As version 1. The chosen day and order can be read in full at 320 pixels.

## BURBLE-03 v3

1 January 2027. With BURBLE-01 v3 a station counts for today only. Version 2 otherwise stands.

1. DZVIEW-3. The example of a failing station service holds for today. A later day is shown from its forecast, also then.
