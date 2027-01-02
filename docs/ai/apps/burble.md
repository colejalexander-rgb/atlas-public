# Drop zone weather

*Last edited 1 January 2027.*

The weather score of the older Burble app without its requests, used by Atlas's page (BURBLE-03). **This is weather arithmetic, not a safety decision.** Nothing here says that jumping is safe.

`weather.js` works in Node and in a page: give it weather and the time, and `board()` gives the rows a screen may show. Run `node test.js` in apps/burble for the checks.

Show `shown`, never `label`. `label` is the older app's word, unchanged. `shown` turns into Not known when the weather is missing, old, beyond belief or not labelled as asked for, and `doubts` says why ([JUMP-3](../specs/BURBLE-01.md)). No-Go stays No-Go.

The older JavaScript is used unchanged, apart from removing the fetching, because a Python copy would have to repeat how JavaScript rounds, reads numbers and orders equal rows. weather-cases.json holds made-up input and the older answers.

## Open notes on the older rules

Kept and tested. The owner decided on 30 December 2026 to change no scoring rule for now. The first three can still show a good word for poor weather.

| Rule | What it does |
|---|---|
| Gusts count at 85 percent | Gusts of 28 to 32.9 kt are not No-Go, though the code's note says 28 grounds most aircraft. In otherwise good weather 32.9 kt scores 75, Good |
| Averages over 10:00 to 15:59 | Visibility and cloud are averaged, so one hour at 200 m and five clear ones score 100, Excellent |
| A station's ceiling today | Replaces the forecast's cloud. A forecast of 90 percent low cloud and a station that read 9,000 ft up to two hours ago shows Excellent. test.js holds this, so a change must be deliberate |
| A station's ceiling for another day | A later day leaves it out and goes by the forecast (BURBLE-01 v3). One read yesterday evening still counts today, and `shown` says Not known |
| A station's old ceiling, today | Is used too. `shown` says Not known |
| Missing values | Count as 5 kt wind, no rain, 10 miles visibility and clear sky, so no values scores 100. `shown` says Not known |
| Two reports from one station | The first in the list counts, even if older. `shown` says Not known if the other would score differently |
| Sky hidden at 100 ft (OVX) | Not read as a ceiling, so not No-Go. `shown` says Not known |
| Rain | The forecast gives the hour before, so 10:00 includes 9:00 and rain after 15:00 is unseen |
| Second forecast source's hours | Come from longitude and ignore daylight saving: 11:00 to 16:59 in summer. Its day counts as over an hour sooner |
| A station's wind and visibility | Never used, even when worse than the forecast |
| Four equal parts | Three perfect and one at its limit score 75, Good |
| Low cloud over 75, 50, 25 percent | Taken as 1,500, 3,500 and 6,000 ft. A guess, marked estimated |
| Empty settings | Count as 0: an empty wish is the loosest ceiling and visibility, an empty home position a point in the ocean |
| A position marked low confidence | Left out, unless the drop zone is on a board. Then it is scored for the wrong place and `shown` says Not known |
| A station with no position | Left out, so a low cloud there is unseen. A screen must show their number, `stations_left_out` |

## Load boards and private settings

The page links to the provider's own board, built from the drop zone's number. With its switch on, Atlas also reads a kept board and draws it itself ([BURBLE-06](../specs/BURBLE-06.md)). There is no frame or proxy ([BURBLE-04](../specs/BURBLE-04.md) says why). The names to pick from come from a public directory that the owner's own Atlas reads when asked ([BURBLE-05](../specs/BURBLE-05.md)). No copy of it belongs in Git.

The home position, boards, hidden and corrected drop zones and wishes are the owner's and never in Git. The home position has no default. dropzones.sample.json shows the shape with made-up ocean places. Put a real file at apps/burble/dropzones.json, which Git ignores. atlas/burble_import.py brings it into Atlas with the settings ([BURBLE-02](../specs/BURBLE-02.md)).
