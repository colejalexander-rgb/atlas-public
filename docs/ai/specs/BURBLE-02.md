# Burble's settings and weather in Atlas

*Last edited 1 January 2027.*

*State: installed.*

## BURBLE-02 v1

30 December 2026. Follows [BURBLE-01](BURBLE-01.md), which scores weather it is handed. Part of CONTINUITY-01, for roadmap G7. Requested by the owner on 30 December 2026. Owner acceptance is pending.

**Outcome.** Atlas keeps the owner's Burble settings and list of drop zones, takes both over from the older app, and can fetch the weather that `board()` in burble/weather.js needs. Fetching is built and tested but switched off. This is the part behind the screen.

**Starting point.** Code: 591a00f. Atlas asks nothing outside itself today, and its own description says so. Its container is on Docker's ordinary network, so nothing there would stop a request. It holds no Burble setting.

**Affected files.** atlas/burble.py, atlas/burble_weather.py, atlas/burble_import.py, their tests, atlas/app.py, atlas/recovery.py, burble/weather.js and burble/test.js for one more doubt, burble/README.md.

**Exclusions.** No screen, no load board, no timer. No scoring rule changes. No change to a compose file, the container or its network. The older app is not stopped, changed or read. No real setting or place in Git. None of this is a safety decision.

1. SKY-1. Only the owner's sign-in reads or changes the settings and the list. They last in the database, and a change made from an old view is refused. The home position has no default.
2. SKY-2. Home, boards, hidden drop zones, corrected positions and wishes never appear in the audit list, the request record, a refusal or a log. Example: a wrong latitude is refused with the name of the field, not its value.
3. SKY-3. The import reads two finished files and changes neither. It takes both whole or nothing. A second run changes nothing. What was changed in Atlas stays unless the import is told to replace it. Afterwards both are read back and compared. It prints counts only.
4. SKY-4. Off, Atlas sends nothing. On, it asks three fixed hosts over https, follows no redirect and uses no address from a request or an answer. It sends a drop zone's position to four decimals, or a square of the map for stations. It never sends the home position, a name, a number or a setting. The client name is generic.
5. SKY-5. An answer is kept in memory for 20 minutes and shared, a failure for one minute. At most six requests run at once and 60 drop zones are asked about, boards first. Each request has a limit on time and size, and so has the whole.
6. SKY-6. A service that fails is named with a reason in plain words, and the rest still arrives. When the reports of stations near a drop zone are missing, its row is Not known, because a low cloud there would not be seen.
7. SKY-7. The same drop zones are chosen as by the older app, and what Atlas returns goes into `board()` as it is.

**Rollback target.** Revert the implementation commit. The two new tables can stay unused.

## BURBLE-02 v2

30 December 2026. An independent review of version 1 found that unreadable station reports read as a clear sky, that a slow service could get past the time limits, and that the places asked about gave the home's region away. Nothing was published. Outcome, starting point, files, exclusions and rollback are those of version 1. Where version 1 names three services, there are now two.

1. SKY-1. As version 1. A home position needs both numbers, and neither may be exactly 0, which is what an empty box was saved as.
2. SKY-2. As version 1.
3. SKY-3. As version 1. It takes what the older page can hold: 500 boards and any distance up to 100,000 miles. A refusal names the field and its limit.
4. SKY-4. Off, Atlas sends nothing. Only `ATLAS_BURBLE_WEATHER=on` switches it on, not the older name of that setting. On, it asks two fixed hosts over https, follows no redirect, keeps no cookie and uses no address from a request or an answer. Every refresh asks for the whole list of drop zones, to two decimals and in order of position, and for one file with the stations of the whole world. Example: two owners with other homes, boards, distances, wishes and hidden drop zones, but the same list and corrections, send the same requests.
5. SKY-5. An answer is kept in memory for 20 minutes and shared, a failure for one minute, and all of them together stay under 12 MB. At most three requests run at once. A request ends after 15 seconds and all of them after 30, however slowly a service sends and also while its name is looked up. One reader may wait for another. Any more are refused at once.
6. SKY-6. A service that fails is named with a reason in plain words, and the rest still arrives. A station file with other column names, fewer than 1,000 stations or more than one unusable line in fifty counts as missing, and every row is Not known. A station that does not say what its sky is like makes the drop zones that depend on it Not known.
7. SKY-7. As version 1, for the drop zones on the page.

**How a clear sky is written.** Read from the real file on 30 December 2026: 5,112 stations, 2,386 without a cloud layer. Its cloud columns are empty both for a clear sky and for a sensor that is out. The report's own text tells them apart. 2,007 say CLR, SKC, NSC, NCD or CAVOK, 1,236 of them in the United States, and those count as clear. 379 say nothing, 67 of them in the United States, and those are doubted. In 26 lines the position was missing or a stand-in, so nobody can say which drop zone they belong to. They are left out.

**What is given up.** The National Weather Service was the second source when Open-Meteo failed. It takes two requests for each drop zone, so it can only be asked about a few, and which few gives the region away. Its visibility also reaches about one day ahead. Without it, a day when Open-Meteo is down reads No data. burble/weather.js can still read its answers.

## BURBLE-02 v3

30 December 2026. A second review accepted the way version 2 asks and found gaps around it. Nothing was published. What is not named here is as version 2.

1. SKY-1, SKY-2 and SKY-4. As version 2.
2. SKY-3. As version 2, except the distance. It has to be from 25 to 1,000 miles, and Atlas refuses any other by naming the limit. For any other the older app used 250, so the import takes 250 and says so.
3. SKY-5. As version 2, and:
   - Atlas asks Open-Meteo about at most 9,000 places a day, counted in world time. After that, and for an hour after a service answers with status 429, it asks nothing more there and says daily limit reached. The count is in memory, so a restart begins it again. The service's own refusal is then what stops it.
   - What the page gets is built once and then handed out ready. Example: 45 refreshes at once with 217 places build it once, and other pages keep answering.
4. SKY-6. As version 2, and:
   - The station file needs 4,000 stations. It had 5,112. It also counts as missing when it has over 15 percent fewer than the last good one of the past day. A smaller loss is not noticed.
   - A report whose text names both a clear sky and a cloud layer, with empty cloud columns, makes the drop zones that depend on it Not known.
   - A station across the date line counts as near.
   - The number of stations left out for want of a position goes to the page as `stations_left_out`. **A low cloud over such a station goes unseen**, because nobody can say which drop zone it is near.
5. SKY-7. As version 2.

## BURBLE-02 v4

30 December 2026. The owner prefers to enter the settings again by hand on the page of BURBLE-03, but the list of drop zones came over only together with the older app's settings. What is not named here is as version 3. Affected files: atlas/burble_import.py, atlas/test_burble.py, atlas/index.html. No route changes.

1. SKY-1, SKY-2 and SKY-4 to SKY-7. As version 3.
2. SKY-3. As version 3, and the importer also takes the list alone. It then leaves the settings in Atlas as they are, also with `--replace`, and says so. Settings that came over or were typed in earlier stay. Example: an empty Atlas gets a list of 4 drop zones. It has the 4, still no home position, and the usual wishes. A settings export can still be imported later, as long as nothing was typed in.

## How the owner takes the settings over

1. In the browser that holds the settings, open the older app at the address you always use. Each browser and each address has its own.
2. Press Manage dropzones, then Export settings. The browser saves burble-settings.json.
3. Copy dropzones.json from the older app's web folder to the same place.
4. Run `python atlas/burble_import.py --settings burble-settings.json --places dropzones.json` to check both. Add `--url ADDRESS` to import.
5. Delete both copies afterwards. They say where the owner jumps.

If the older page has no Export settings button, it is an older copy. Its settings are then typed in again, as below.

To type the settings in again instead, bring only the list: `python atlas/burble_import.py --places dropzones.json --url ADDRESS`. Then open Apps, Burble, Settings and enter the home position, the distance and the wishes.

## Decisions for the owner

- **May Atlas ask weather services outside the home?** This is new access for Atlas. Until the owner says yes, the switch stays off and no compose file passes it on. To allow it, set `ATLAS_BURBLE_WEATHER=on` for the container and add that line to atlas/compose.yaml.
- **Whose rules apply.** Open-Meteo is free for non-commercial use, up to 10,000 places a day and 300,000 a month. With Atlas's own limit of 9,000, a list of 217 allows 41 refreshes a day. They happen only while someone looks.
- **Should the National Weather Service come back as a second source?** Asking it about nearby drop zones only would show the region again.

## What still leaks

- Both services see the home's internet address, as any website does. That alone often gives away the town or region, and nothing here hides it.
- They see when Atlas asks, and so roughly when the owner thinks of jumping.
- Open-Meteo sees the list. A drop zone that the owner added, or whose position the owner corrected, differs from a public list and stands out. Its position is then known to about a kilometre.
- The station service learns nothing about places.

Other ways, and why not: only drop zones near home, as the older app does, shows the region. Fixed map areas around home show it more coarsely, and need more requests than the station file. Spreading the list over 20 minutes needs a timer that asks all day. A relay in between would hide the internet address, but is another service to trust.

## The services

| Service | Host | Asked for |
|---|---|---|
| Open-Meteo | api.open-meteo.com | Ten days of hourly forecast for every drop zone on the list, 50 in one request |
| Aviation Weather Center | aviationweather.gov | Its ready-made file with the last report of every station, about 0.3 MB |

The names of the labels were read on 30 December 2026 from real answers for the public example position in the National Weather Service's own guide and for one place in the ocean, and from the station file. They are as BURBLE-01 expects. One request for several places gives a list in the same order.

## BURBLE-02 v4

1 January 2027. With BURBLE-01 v3 a station counts for today only. Version 3 otherwise stands.

1. SKY-6. A row is Not known for a missing or unclear station report today. A later day goes by its forecast.
