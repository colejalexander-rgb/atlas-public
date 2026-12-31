# Drop zone weather

*Last edited 30 December 2026.*

The weather score of the older Burble app, without its requests. The page in Atlas uses it (BURBLE-03). **This is weather arithmetic, not a safety decision.** Nothing here says that jumping is safe.

`weather.js` works in Node and in a page. Hand it weather and the time, and `board()` gives the rows a screen may show. Run `node test.js` for the checks.

Show `shown`, never `label`. `label` is the older app's word and stays exactly as it was. `shown` turns into Not known when the weather is missing, old, beyond belief or not labelled as what was asked for, and `doubts` says why. JUMP-3 in [the spec](../process/specs/BURBLE-01.md) lists every reason. No-Go stays No-Go.

## Why the older JavaScript

A copy in Python would have to repeat how JavaScript rounds halves, reads text as numbers and orders equal rows. The older functions already ran without a network, so they are used unchanged and only the part that fetched was taken apart. weather-cases.json holds made-up input and what the older code answered.

## Open notes on the older rules

These are kept and tested. On 30 December 2026 the owner decided to change no scoring rule for now, the 85 percent for gusts and the averages included. The first three can still show a good word for poor weather.

| Rule | What it does |
|---|---|
| Gusts count at 85 percent | Gusts of 28 to 32.9 kt are not No-Go, though the note in the code says 28 grounds most aircraft. With good weather otherwise, 32.9 kt scores 75, Good. |
| Averages over 10:00 to 15:59 | Visibility and cloud are averaged. One hour at 200 m and five clear ones score 100, Excellent. |
| A station's ceiling today | Replaces the forecast's cloud. With a forecast of 90 percent low cloud and a station that read 9,000 ft up to two hours ago, `shown` is Excellent. test.js holds this in place, so a change has to be deliberate. |
| A station's ceiling for another day | Is used as well, and so is an old one. `shown` says Not known. |
| Missing values | Counted as 5 kt of wind, no rain, 10 miles of visibility and a clear sky. No values at all scores 100. `shown` says Not known. |
| Two reports from one station | The first in the list counts, also when it is the older one. `shown` says Not known if the other would score differently. |
| A sky hidden at 100 ft, code OVX | Is not read as a ceiling, so it is not No-Go. `shown` says Not known. |
| Rain in an hour | The forecast gives the rain of the hour before. So 10:00 holds rain from 9:00, and rain after 15:00 is not seen. |
| Hours of the second forecast source | Come from the longitude and ignore daylight saving, so in summer they are 11:00 to 16:59 on the clock. Here its day counts as over an hour sooner. |
| A station's wind and visibility | Are never used, also when they are worse than the forecast. |
| Four equal parts | Three perfect parts and one at its limit score 75, Good. |
| Low cloud over 75 percent | Is taken as 1,500 ft, 50 percent as 3,500 ft, 25 percent as 6,000 ft. A guess, marked estimated. |
| Empty settings | An empty box counts as 0, so an empty wish becomes the loosest ceiling and visibility, and an empty home position a place in the ocean. |
| A position marked low confidence | Is left out, unless the drop zone is on a board. Then it is scored for the wrong place. `shown` says Not known. |
| A station whose report gives no position | Is left out, because nobody can say which drop zone it is near. A low cloud there goes unseen. Atlas gives their number as `stations_left_out`, and a screen has to show it. |

## Load boards

The page links to the provider's own board and builds the address from the drop zone's number alone. Atlas asks the provider nothing. Why there is no frame and no proxy stands in [BURBLE-04](../process/specs/BURBLE-04.md).

## Private settings

The home position, boards, hidden drop zones, corrected positions and wishes are the owner's. None is in Git, and the home position has no default. The default wishes are the older app's general ones.

dropzones.sample.json shows the shape of the list, with made-up places in the ocean. Put a real file at burble/dropzones.json, which Git ignores. atlas/burble_import.py brings such a list into Atlas together with the settings. [BURBLE-02](../process/specs/BURBLE-02.md) says how.
