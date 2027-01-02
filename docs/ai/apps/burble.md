# Burble

*Last edited 2 January 2027.*

The weather score of the older Burble app without its requests, used by Atlas's page. **Weather arithmetic, not a safety decision.**

`board()` in weather.js gives the rows a screen may show. Checks: `node test.js` in apps/burble.

Show `shown`, never the older app's `label`. `shown` turns into Not known when the weather is missing, old, beyond belief or not labelled as asked for, and `doubts` says why. No-Go stays No-Go.

The older JavaScript is kept, without its fetching, so that rounding and order stay the same. weather-cases.json holds made-up input and the older answers.

## Open notes on the older rules

By the owner's decision no scoring rule changes. The first three can flatter poor weather.

| Rule | What it does |
|---|---|
| Gusts count at 85 percent | Gusts of 28 to 32.9 kt are not No-Go, though the code's note says 28 grounds most aircraft. In otherwise good weather 32.9 kt scores 75, Good |
| Averages over 10:00 to 15:59 | Visibility and cloud are averaged, so one hour at 200 m and five clear ones score 100, Excellent |
| A station's ceiling today | Replaces the forecast's cloud. A forecast of 90 percent low cloud and a station that read 9,000 ft up to two hours ago shows Excellent. test.js holds this, so a change must be deliberate |
| A station's ceiling for another day | A later day leaves it out and goes by the forecast. One read yesterday evening still counts today, and `shown` says Not known |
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

## Fetching the weather

atlas/burble_weather.py asks two fixed hosts, api.open-meteo.com and aviationweather.gov, only with `ATLAS_BURBLE_WEATHER=on`.

- It follows no redirect, keeps no cookie, uses no address from a request or answer, and sends no name, setting, number or home position. It always asks for the whole list, to two decimals in order of position, and for the stations of the whole world, so that requests do not show where the home is. 
- Answers stay in memory 20 minutes, failures one minute. At most three requests at once, 15 seconds each and 30 in all. At most 9,000 places a day, and nothing more there for an hour after a 429.
- A failed service is named and the rest still shows. A station file with other columns, under 4,000 stations, 15 percent fewer than the day's last good one, or more than one bad line in fifty counts as missing. A station that does not say what its sky is counts as unknown. Stations without a position are counted on the page.

## The settings and the screen

- Only the owner's sign-in reads or changes them. A change made from an old view is refused. The home position, boards, hidden and corrected drop zones and wishes never show in an audit list, request record, refusal, log, address bar or browser storage.
- A missing, old or doubtful value never gets a good word or a score, and weather that turns 20 minutes old while shown becomes Not known.
- The home position has no default. One home box filled without the other is refused. The distance is 25 to 1,000 miles.
- atlas/burble_import.py brings them over, both whole or neither, keeps what was changed in Atlas unless told to replace it, and prints counts only. In the older app press **Manage dropzones**, **Export settings**, copy its dropzones.json, run it with `--settings` and `--places` to check, add `--url ADDRESS` to import, then delete both copies.

These are never in Git. dropzones.sample.json shows the shape with made-up ocean places. A real file goes at apps/burble/dropzones.json, which Git ignores.

## Load boards

A kept board links to `https://dzm.burblesoft.com/jmp?dz_id=` and the drop zone's number, nothing else, in a new tab that cannot reach Atlas.

The names to pick from come from Fourway Solutions' public list at www.fourway.org. It states no terms, so no copy belongs in Git. Atlas reads that one page only at a press, at most once an hour, over https, without redirects, within 20 seconds and 1 MB, checking the certificate in full (the site leaves out its middle one, so Atlas brings that along). It keeps a name and a number per row, refuses a page that looks incomplete, and then holds on to the list it had. The page credits and links the source.

**Boards inside Atlas** (atlas/burble_loads.py) rest on permission from Burble's owner, reported on 1 January 2027, for what Burble's terms otherwise forbid. The limits are Atlas's own:

- Off until the owner presses the switch, and off again after a restore. Off asks Burble nothing. Only the owner's sign-in may switch it or see a board.
- Only dzm.burblesoft.com and us-displays.burblesoft.com, over https, only for kept boards, within 20 seconds and 1 MB an answer.
- Read only while a visible page shows it, at most once a minute per board, one request at a time, and never by a timer. After a failure it waits 2, 5, then 10 minutes. After a 403 or 429 it stops for every board until **Try again**.
- No frame, proxy, booking or sign-in at Burble. Nothing of a board is stored, logged or backed up. Names show only in an opened load, are held for a minute at most, and are dropped when the page is hidden.
- An unknown board never shows as empty. A reading older than 5 minutes is marked old, and older than 30 is not shown. One failing board does not affect the others.
