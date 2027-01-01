# The directory of load boards

*Last edited 31 December 2026.*

*State: planned. Waits for the owner's use.*

## BURBLE-05 v1

31 December 2026. Follows [BURBLE-04](BURBLE-04.md). Part of CONTINUITY-01, for roadmap G7. Requested by the owner on 31 December 2026. Owner acceptance is pending.

**Outcome.** The owner finds a drop zone's load board by typing part of its name, opens it or adds it to their boards, and never hunts for a number or an address. The names come from a public directory that somebody else keeps.

**Starting point.** Code: 5821492c4ca3. A board can be added only for a drop zone that is already on the owner's list, or by typing its number at the provider by hand.

**The directory.** "Burble Dropzone List and Links" by Fourway Solutions, at `https://www.fourway.org/dzlist.html`, read on 31 December 2026. It is one plain table of 215 names, each with a link that holds the drop zone's number, and it says which day it was made. The provider's own list of drop zones, by region, was also looked at. It leads to descriptions and not to boards, so it is not used. The page states no terms, and its site's other pages could not be read, so nothing says that it may be handed on. Therefore no copy of it is in this repository. The owner's own Atlas reads it for the owner alone, and the page credits and links it.

**Affected files.** atlas/burble_directory.py (new), atlas/app.py, the Burble part of the page and its style, their tests, .gitignore, ARCHITECTURE.md, HOST.md, burble/README.md, Human Read-Me/2-Using-Atlas.md and the Complete Guide.

**Exclusions.** No request to the provider: Atlas does not check whether a board is public, open or still there. No timer, no reading by itself, no other page of the directory. No place, state or distance: the directory has none, so an added drop zone without a known position gets no weather. No change to the address a board opens at (BOARD-2), the security headers or who may sign in.

1. DIR-1. Under Apps, Burble, Load boards, the owner presses a button and Atlas asks for that one fixed page, once. Nothing is asked before the press or by itself. The request is the same whoever asks: no name, board, position or cookie goes with it. A page younger than an hour is not asked for again, and a failed try is not repeated within a minute, also when a request is sent twice or two arrive at once.
2. DIR-2. The request goes over https to that host only, follows no redirect, ends within 20 seconds and accepts at most 1 MB. The site's certificate is checked in full. Its server leaves out the public certificate between its own and the root, as seen on 31 December 2026, so Atlas brings that one along, and nothing is trusted that was not before. The database is free while it waits. Only the owner's sign-in may ask or see the result.
3. DIR-3. Of the page Atlas keeps a name and a whole number for each row, and the day the page says it was made. A row counts only when its link is the provider's board address with one number and nothing else. Names are text, at most 150 characters. A number that comes twice counts once. No address from the page is kept or opened: a board still opens at the address Atlas makes from the number.
4. DIR-4. A page that gives fewer than 50 drop zones, or fewer than half of those Atlas holds, is refused as not whole. After any failure the list held before stays, and the page says what went wrong.
5. DIR-5. The owner types part of a name, with or without accents and capitals, and sees the drop zones it fits, at most 20, and how many there are in all. Each has its number beside it, because names come twice, its board's link, and a button that adds it to the boards or takes it off. An added one is listed in the weather too, and the page says so. Every other setting stays as it was, also when the settings changed elsewhere in between.
6. DIR-6. The page says whose list it is with a link to it, when Atlas read it and which day it is from, and that Atlas has not checked it. Before the first press it says what the button does. It works without a home position and with weather fetching off.
7. DIR-7. The list is one file beside the database, as the list of employers is ([JOB-21](JOB-21.md)). No table changes, and no backup holds it, because one press gets it again. A file that is missing or damaged counts as no list. Nothing of the list is logged.
8. DIR-8. At 320, 390, 768 and 1440 pixels in both themes nothing scrolls sideways, every control has a name that says which drop zone it is for and is at least 44 pixels high, and the keyboard keeps its place after adding or removing.

**Rollback target.** Revert the implementation commit. The file `burble-directory.json` may stay or be deleted, and only this feature reads it. Boards that were added stay ordinary boards.
