# Drop zone weather scores

*Last edited 1 January 2027.*

*State: installed.*

## BURBLE-01 v1

30 December 2026. Part of CONTINUITY-01, for roadmap G7. Requested by the owner on 30 December 2026: start importing the existing apps. Owner acceptance is pending.

**Outcome.** Atlas can work out the same weather score, No-Go limits and drop zone order as the separate Burble app, from weather it is handed. Beside each older answer it says when the weather behind it was missing or old, and then never shows a good word. This is the part behind the screen. It asks no weather service anything.

**Starting point.** Code: db71499. The app is a small Node server with a page. Its rules were read from its source and its working files, not its last commit. Atlas has nothing for weather.

**Affected files.** burble/weather.js, burble/test.js, burble/weather-cases.json, burble/dropzones.sample.json, burble/README.md, verify.py, .gitignore.

**Exclusions.** No screen, no route, no table, no network call and no refresh. No load board: those are pages of another company, shown through a proxy, and need their own web address later. No real drop zone, home position or saved setting. The older app is not stopped, changed or replaced. None of this is a safety decision.

1. JUMP-1. The same answers as the older app. For every made-up case in burble/weather-cases.json, recorded from that app's own code, Atlas gives the same day summary, ceiling, score, label, limits hit, points, distance and order, to the last digit. Example: a ceiling of 5,250 ft against a wish for 8,000 ft gives 13 of 25 points and 88 in all.
2. JUMP-2. Every limit is tested on it and just either side. No-Go is a ceiling at or below 2,500 ft, effective wind at or above 28 kt, more than 0.1 mm of rain in an hour, or less than 3 miles of visibility.
3. JUMP-3. Missing, nonsense or old weather never reads as good. The older score and label stay as they were and are tested, but the word to show becomes Not known, with the reasons. No-Go stays No-Go. Example: a forecast with no values at all scores 100, Excellent, in the older app. Atlas keeps that answer and shows Not known.
4. JUMP-4. The drop zone list keeps the older shape, so the real file fits unchanged. Git holds made-up places only, and ignores the real file's name. The home position has no default.
5. JUMP-5. The same file loads in Node and in a page, and cannot reach a network, a file or the clock.

**Rollback target.** Revert the implementation commit. Nothing reads the new folder yet.

## BURBLE-01 v2

30 December 2026. Version 1 with JUMP-3 made exact, after an independent review found bad data that still read as good. Nothing was published. The owner decided on 30 December 2026 to change no scoring rule for now: gusts keep counting at 85 percent and the averages stay. Outcome, starting point, files, exclusions and rollback are those of version 1.

1. JUMP-1. As version 1. No score or label changes in this version.
2. JUMP-2. As version 1.
3. JUMP-3. `shown` is the word for a screen. It is Not known, with reasons in `doubts`, when any of these holds. No-Go stays No-Go.
   - An hour from 10:00 to 15:59 has no value, or one that is not a number or outside sensible limits. That includes the fallback source's cloud height when it is used.
   - The forecast was fetched 20 minutes ago or more, the fallback's own update is over 24 hours old, or the jump hours are over.
   - The answer does not say its units, place or time zone, or they are not the ones asked for.
   - The station's ceiling is over two hours old or from another day, its clouds cannot be read, or a report not known to be older would give another score.
   - The position is known to be wrong.
   One answer that cannot be read costs only its own row. Example: 9,000 ft from 110 minutes ago, listed before a closed sky at 300 ft from 5 minutes ago, scores 100 as in the older app and shows Not known.
4. JUMP-4. As version 1.
5. JUMP-5. As version 1. No duration in an answer can keep it busy.

Weather that is complete, fresh and labelled is shown as the older app scores it, also where a rule in burble/README.md is listed as open.

## BURBLE-01 v3

1 January 2027. The owner decided that a station's current reading blocks only today. Version 2 otherwise stands.

1. JUMP-1. For today and in `rank`, as version 1. For a later day `board` leaves every station report out and judges the cloud from the forecast.
2. JUMP-3. A later day without a forecast of low or middle cloud shows Not known. Example: fog at 300 ft this morning leaves a clear forecast for tomorrow Excellent.

## Settings the older page keeps

Each browser keeps its own, separately for each web address the page was opened from. None carries a version or a date, and a key is absent until its setting is first changed. Read from the code, for the later import. All values here are made up.

| Key | Holds | How the page reads it |
|---|---|---|
| burble-dashboard-boards-v1 | JSON list in screen order: `[{"dzId":900001,"name":"Example North"}]` | dzId is cut to a whole number above 0. The name is trimmed, 1 to 150 characters. If the text is not a list, or one entry is bad, the page uses its built-in boards for all of them. Repeats are kept. |
| burble-dashboard-columns-v1 | The bare text `1`, `2` or `3`, not JSON | Absent means 1 on a window up to 900 pixels wide, else 2. |
| burble-dashboard-weather-v1 | JSON object, below | Laid over the built-in settings, so a missing part is filled in. `preferences` and `dzOverrides` are joined key by key, `hiddenDzIds` is replaced whole. Unknown keys are kept. |

```json
{"homeLat":10,"homeLon":-30,"maxDistanceMi":250,
 "preferences":{"minimumCeilingFt":8000,"maximumWindKt":18,"maximumPrecipChance":30,"minimumVisibilitySm":5},
 "hiddenDzIds":[900003],
 "dzOverrides":{"900002":{"lat":11,"lon":-31,"label":"Example field","icaoId":null}}}
```

- Numbers are saved as typed, without a check. An empty box is saved as 0, and a number that cannot be read as null. The server puts the wishes inside their limits on each request, not in what is saved.
- `label` and `icaoId` can each be text or null. A cleared position removes its key.
- The page can also write all three to one file, burble-settings.json: `{"version":1,"boards":[...],"columns":"2","weather":{...}}`. Its own import refuses more than 262,144 characters, over 500 boards, a repeated board, a position out of range or a preference that is not a number. It drops `icaoId` and `label` when they are not text. This file is the easiest source for the later import.
- The desktop version keeps the same settings in two files, boards.json and weather-settings.json. The settings hold nothing else.
