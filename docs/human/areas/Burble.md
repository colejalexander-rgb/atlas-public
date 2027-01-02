# Burble

*Last edited 2 January 2027.*

## What it is for

Score the weather at the drop zones you keep, with the reasons, and show their load boards. It is weather arithmetic, not a safety decision.

**What good looks like**

- Nothing missing, old or doubtful ever gets a good word or a score.

## What works today

- Scores each kept drop zone and says why.
- Opens a drop zone's load board on Burble's page.
- Lets you add a board from a public directory.

**Built and switched off until your press:** load boards inside Atlas.

**Not proven yet:** that real load boards show inside Atlas.

## What is next, in order

1. You compare a board in Atlas with Burble's own page.

## What you decided

| Date | Decision |
|---|---|
| 1 Jan 2027 | Load boards show inside Atlas, on the permission of Burble's owner |
| 31 Dec 2026 | Add the public directory of load boards |

**Always yours:** no scoring rule changes without your decision.

## What bothers you

Nothing is on record.

## Open questions

- What annoys you when you use it?

## For whoever builds it

**Which file does what**

- `atlas/burble.py` keeps the settings and drop zones and answers the page.
- `atlas/burble_weather.py` asks two public weather services.
- `apps/burble/weather.js` does the scoring, with its safety gates. It makes no request and reads no file or clock.
- `atlas/page/script/230-burble.js` draws the screen and scores there.
- `atlas/burble_directory.py` reads the public directory of load boards when asked.
- `atlas/burble_loads.py` reads boards to show inside Atlas.
- `atlas/burble_import.py` brings in the older app's settings and drop zones.
- `atlas/test_burble.py` holds the main tests, with files of their own for weather, directory and boards. `atlas/smoke_burble.py` checks the screen.

**What must stay true**

- Settings and drop zones show where the owner goes, so only the owner's sign-in reads or changes them. No log or audit entry holds a setting or a place.
- Weather is off unless switched on. Hosts are fixed, and what is sent does not depend on where the owner lives or which boards are kept.
- A tripped safety gate scores a drop zone as No-Go. The owner cannot adjust the gates.
- Boards are off until the switch is pressed, read only for kept boards while a visible page shows them, and nothing of a board is stored or logged.
- The directory's names were written by a stranger: text only, and no copy in the repository.

**Open problems**

- Some older scoring rules can flatter poor weather. They are listed on the technical page.

For the technical side, see [scoring, weather and load boards](../../ai/apps/burble.md).
