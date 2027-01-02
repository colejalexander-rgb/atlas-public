# What Status and Services show

*Last edited 2 January 2027.*

How readings, graphs, services and notices work in Atlas, and what every change to them must keep. The programs that send readings are in [HOST.md](../HOST.md#9-show-this-computer-on-status).

## What is always true

- **Unknown is never zero and never fine.** A figure that cannot be read, was not sent or is too old reads unknown. A silent source gives no all-clear, and an old successful copy does not prove a restore.
- **Atlas only reads.** It starts, stops and restarts nothing, and calls no service. Something outside sends the readings, with a sign-in that can only report. One bad or silent source holds up no other.
- **Sample and real readings never mix.** Real ones are refused until `ATLAS_LIVE_STATUS=on`.
- **A reading counts once.** A repeat changes nothing, an older one is refused, and only the reporter that started a service may continue it.
- **No names leave.** Readings hold no serial number, device name, file name, address, amount or error text. Only services and containers' programs are named, to the owner. A reason is one of a few fixed sentences.
- **After a restore** the history stays and the current state is forgotten.

## The computer

| Part | Where it comes from | Kept |
|---|---|---|
| Live figures, four times a second | Atlas's own container, which sees the computer's processor, memory, temperature and drives (atlas/live.py) | In memory for one hour, for the views of 10 minutes and 1 hour |
| Network | linux/network_reader.py, once a second. Real cards only, so nothing counts twice | The same hour |
| The longer graphs | linux/reporter.py, once a minute | Five-minute figures for two days, hourly ones for 400 days |
| Each service and container | linux/reporter.py, from the kernel's groups. Memory without file cache | Two days by five minutes, 31 by hour, 400 by day |
| The drive | linux/drive_reader.py, a program of its own, because it needs the administrator | With the reading |

The short views exist only for the computer Atlas runs on, which the two starting times prove. Network speeds come from two readings of the same cards. A count that started over or a pause of more than three seconds gives unknown. A time without a reading is a gap in a graph. Planned shutdowns do not count against the share of time up.

A notice comes when the drive says it is failing, its error count rose within a day, it is hotter than 65 °C, or the computer runs on battery. A count that stays the same raises nothing.

## The live stream

The open page holds one stream, which tells it what the computer does and which tables were written.

- The sign-in goes in the request, never in the address. The stream ends within seconds of the sign-in ending.
- Only the owner's page is told the tables, because their names show what the owner does.
- At most 12 streams, 4 of them for other sign-ins. Streams do not hold back an update or a stop of Atlas.
- A new app names its own tables, so that a change made elsewhere shows. The page reads again at most once a second, never for more than a quarter of the time, and not under a finger or selected words. What is typed, the keyboard's place and what is folded open stay.
- A regular check must write only what it changes, or every open page reads again for nothing.
- No outside source is asked more often because the page is live.

## Services

The owner adds, changes and retires services. Retiring keeps the history. An address with a sign-in in it is refused.

- A reading older than five minutes is unknown. Hours without a check count apart and never as up. Totals are running totals, and the first one adds nothing.
- Atlas lists its own timed jobs by itself: the bank sync, job fetching, the daily copy from the older Job Search while there is one, the pull request reader and the allowance reader. One failed try is not enough for a notice. For 30 minutes after a start, a job that is only late counts as running.
- A job the owner retired stays retired.
- A job that is not set up or is switched off raises nothing. A reader is set up only while its sign-in works. The pull request reader is also told after an hour with no list from GitHub.

[SERVICES.md](SERVICES.md) adds another app.

## Notices

- A stopped or unhealthy service is told at once, a silent one after two minutes. One cause gives one line, and services that go silent together share one.
- It is over once the source was seen running and ten minutes passed without another failure. Silence never ends a problem.
- A service on a host that is down or planned to be off raises nothing of its own. That needs its "Runs on" to be the host's exact name.
- A silence that began before Atlas started is told only after 15 minutes.
- Retiring ends a line without calling it a recovery.
- Memory is told at 90% or more on average over half an hour, and is over below 85%. A disk under 90% is told when it rose 5 points in a day and would be full within a week.
- An updater or NextDNS reader that goes quiet is told.

## Watching from outside

A computer cannot report its own silence. Healthchecks.io does that ([HOST.md section 11](../HOST.md#11-an-email-when-this-computer-is-off)), and drive_watch.gs watches the copies. `home/monitoring/watch.py` can do it from a second computer, every five minutes. It reads the public health address, holds no sign-in and is not set up:

    python watch.py --base https://name.tailnet.ts.net --state watch.json

It prints a line only after three checks in a row agree, and exits with code 1 while Atlas is unreachable. `--planned-until` covers a planned shutdown.

## The old prototype

home/monitoring/dashboard.html is a made-up first draft of Status. Before its power and weather cards become real: one signed-in writer for each source, no all-clear while a source is silent, regional grid news never shown as the power at the house, and never the only way to hear of a weather warning. `node --test test.mjs` in that folder checks it.

## Phone alerts (ALERT-01)

The owner adds a phone under **Settings** (atlas/push.py, atlas/alerts.py).

- Words are encrypted so that only the phone reads them, go only to Apple's push service over https without following redirects, and never name money, postings or places.
- Only the owner adds, removes or tests a device, five at most. Keys and devices are in no backup, log or answer, and a restored copy or second Atlas sends nothing.
- A notice goes once to each device. One older than six hours is not sent, nor any from before alerts were turned on. A failed send is retried for six hours and never holds up a check or another device.
- If Apple refuses the contact address in atlas/push.py, choose another neutral one.
