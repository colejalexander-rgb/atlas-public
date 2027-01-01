# Atlas keeps the shift log

*Last edited 31 December 2026.*

*State: aside. Waits for the phone's offer reading, not specified yet.*

## GIG-02 v1

30 December 2026. Part of CONTINUITY-01, for roadmap G3. Requested by the owner on 30 December 2026: start importing the existing apps, GigCheck first. Owner acceptance is pending.

**Outcome.** Atlas does what the separate GigCheck app does with offers, shifts, the weekly goal and settings, and can take over its records without losing or changing one. This is the part behind the screen. The screen is GIG-03 and the phone's offer reading is GIG-04.

**Starting point.** Code: 6d9ef6d. The app is a small Node program with one SQLite file. Its rules were read from its source. Atlas has a different calculator in gigcheck/core.js, made for typed estimates with tolls and a tax reserve. That one stays as it is.

**Affected files.** atlas/gig.py, atlas/gig_import.py, atlas/app.py, atlas/recovery.py, atlas/test_gig.py, atlas/test_gig_import.py, gigcheck/engine-cases.json.

**Exclusions.** No real record is read, moved or kept in Git. The older app is not stopped, changed or replaced. No screen, no phone route, no new sign-in or scope.

1. SHIFT-1. The same figures as the older app. For every made-up case in gigcheck/engine-cases.json, recorded from that app's own code, Atlas gives the same total miles, cost, amount left, time budget, hourly figure, bonus scenario, vehicle rate, shift result and weekly summary. Example: $12.00, 6 miles, no minutes, $20 an hour and $0.25 a mile gives $1.50 cost, $10.50 left and 31 minutes.
2. SHIFT-2. Records last and are never counted twice. A saved shift keeps the cost rate of the day it was saved. The same request sent again saves one shift. The same shift ID with other figures is refused. A shift removed by mistake can be put back, and a removed one counts in no total.
3. SHIFT-3. Only the owner. Every other sign-in is refused, for reading as well. The audit list names the action and the shift ID, never an amount.
4. SHIFT-4. The import takes a copy of the older app's file, never the live file, and changes nothing in it. Atlas then holds the same shifts in the same order, with the same figures, and the same settings. A second run adds nothing. One bad or conflicting row stops the whole import and names the row. Settings already changed in Atlas are kept unless the import is told to replace them. Afterwards every row is read back and compared.
5. SHIFT-5. A recovery copy of Atlas keeps shifts and settings.

**Rollback target.** Revert the implementation commit. The older app and its file are untouched, so nothing has to be restored. The two new tables can stay unused.
