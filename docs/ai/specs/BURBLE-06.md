# Load boards inside Atlas

*Last edited 1 January 2027.*

*State: off. Waits for the owner to switch it on and check a real board.*

## BURBLE-06 v1

1 January 2027. Follows [BURBLE-04](BURBLE-04.md) and [BURBLE-05](BURBLE-05.md). Part of CONTINUITY-01, for roadmap G7. Requested by the owner on 1 January 2027 (issue 215, batch C4 of issue 216). Owner acceptance is pending.

**Permission.** The owner reports explicit permission from Burble's owner, given by 1 January 2027, which covers what the [terms](https://www.burblesoftware.com/terms-of-use/) ask written consent for. No further limits were passed on. The limits below are Atlas's own. This replaces what BURBLE-04 says about reading the provider, for this switch alone.

**Outcome.** The owner sees the next loads of each kept drop zone inside Atlas, on a phone and on a computer, without leaving the page.

**Starting point.** Code: f8f5325. A kept board is a link that opens Burble's page in a new tab.

**What Burble serves, as read on 1 January 2027.** The public page is at dzm.burblesoft.com, which hands on to us-displays.burblesoft.com and sets a session cookie for one drop zone. The page carries the board's own settings. It then asks us-displays for its loads, every 5 seconds, and shows for each the name and number, status, minutes left, open places and the people on it. This is not a documented interface and Burble may change it. Only a sample drop zone with no loads was read, so the fields of a load are taken from the board's own code, and no real load has been seen by Atlas.

**Affected files.** atlas/burble_loads.py (new), atlas/app.py, atlas/burble.py, the Burble part of the page and its style, their tests, .gitignore and the pages that describe them.

**Exclusions.** No frame and no proxy of Burble's pages, no change to the security headers, no reading in the background or by a timer on the computer, no history of loads, no alert from a load, no booking or sign-in at Burble, no table change.

1. LOADS-1. A switch under Apps, Burble, Load boards turns it on. It is off until the owner presses it, and off again after the database is brought back from a copy. Switching it off stops a reading under way and drops what was read. While it is off Atlas asks Burble nothing and the tab is as in BURBLE-04. Only the owner's sign-in may switch it, ask or see a board.
2. LOADS-2. Atlas contacts only dzm.burblesoft.com and us-displays.burblesoft.com, over https, and follows no redirect elsewhere. It asks only for kept boards, each with its own session held in memory. One reading ends within 20 seconds and each answer is at most 1 MB.
3. LOADS-3. A board is read only when a page showing it asks: Atlas, Apps, Burble, on Load boards or Drop zones, while the page is visible. At most once a minute for each board, shared by all open pages, and one request to Burble at a time. One reading is the loads, and also the page itself when there is no session yet. After a failure Atlas waits 2, then 5, then 10 minutes. After a refusal (403 or 429) it stops asking for every board until the owner presses Try again, which keeps the minute. A restart also ends the stop. Switching off and on keeps the minute, the waits and the stop. The board's page is read again after an hour, for its settings.
4. LOADS-4. A phone shows one card for each kept board in the saved order, with the next load that has not left, its status, the minutes to take-off and how old the reading is. Later loads opens the rest. A wide screen puts the cards side by side in the owner's columns, each with three loads. A kept drop zone in the list also says its next load. Each card keeps the link to Burble's own page. Minutes count down on the page with no request.
5. LOADS-5. Names show only in an opened load, cut and grouped as Burble's board does. Atlas holds them in memory for at most a minute. A page that shows them keeps them until its next reading, at most 90 seconds, and drops them when hidden or when Burble is left. Nothing of a board is stored, logged or backed up, and it is only text on the page.
6. LOADS-6. An unknown board never shows as empty. One failing board does not affect the others.

| Case | What the card says |
|---|---|
| A reading failed | The last one, marked "as of" its time |
| Older than 5 minutes | Marked old, countdown hidden |
| Older than 30 minutes, or none | Burble is not answering, no loads |
| Data Atlas no longer understands | Atlas can't read this board |
| No public board | Burble shows no public board for it |
| A good reading with nothing on it | No loads on the board |
| Refused | Burble refused Atlas, so Atlas has stopped asking |

7. LOADS-7. At 320, 390, 768 and 1440 pixels in both themes nothing scrolls sideways and every control is at least 44 pixels high.

**Rollback target.** Revert the implementation commit. The empty file `burble-loads.on` beside the database may stay, and only this feature reads it.
