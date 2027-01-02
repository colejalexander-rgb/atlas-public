# Server monitoring on Status

*Last edited 1 January 2027.*

*State: installed. Waits for the owner's look at the page.*

## MON-01 v1

1 January 2027. Requested by the owner: now that Atlas has a permanent home, show its state and graphs of uptime, processor, memory, temperatures and drives, and tie the services list into that. Follows [SERV-01](SERV-01.md) and [SERV-05](SERV-05.md). The owner saw pictures of the page before it was built. Owner acceptance is pending.

**Outcome.** One page says how the server is now and how it has been over a day, a week, a month and a year, with the services under it.

**Starting point.** Code: 94ede4b5a5d6. The reporter sends one reading a minute. Atlas keeps the latest, and hourly tallies for five weeks that no graph draws. Temperature has no history, and nothing reads a drive's health.

**Reuse.** The hourly tallies of metrics.py, the chart drawing the page already has, the services list and smartmontools for the drive. No monitoring program and no chart library is added. A program such as Netdata or Grafana would need its own sign-in, storage and memory for figures Atlas already receives.

**Affected files.** atlas/metrics.py, atlas/monitor.py, atlas/recovery.py, linux/reporter.py, a new linux/drive_reader.py, their tests, the Status and Services page parts and styles, and the guides.

**Exclusions.** No change to how a service reports or how its history is kept. Atlas starts, stops and restarts nothing. No fan control, no reading of other computers and no new notice channel.

1. MON-1. Each healthy reading counts into a five-minute tally kept two days and an hourly one kept 400 days: processor, memory, disk and temperature, as an average and the highest. A figure that was not sent stays unknown and never becomes zero. Test: atlas/test_metrics.py.
2. MON-2. The owner can ask for one host over 24 hours, 7, 30 or 365 days. Times without a reading come as gaps. The share of time up leaves planned shutdowns out, and restarts are counted from an uptime that starts over. Test: atlas/test_metrics.py.
3. MON-3. A reading may carry a drive's temperature, whether the drive says it is healthy, its error counts, and whether the computer runs on mains or battery. A reading without them is taken as before. Test: atlas/test_monitor.py.
4. MON-4. A notice is raised when the drive says it is failing, when an error count has risen within a day, when the drive is hotter than 65 °C and when the computer runs on battery. A count that stays the same raises nothing. Test: atlas/test_monitor.py.
5. MON-5. The drive is read by a program of its own that runs as the administrator, reads only, and writes numbers to a file with no serial number or name of a device. The reporter stays without rights. It is switched on by hand with the owner's yes. Test: linux/test_drive_reader.py.
6. MON-6. Status shows the state now, four graphs with their ranges, the uptime of the last 30 days, the drive, the copies and the services, whose history opens as before. It fits at four widths in both themes, and what cannot be loaded says so. Tests: atlas/test_page.py, atlas/smoke_monitor.py and atlas/smoke_layout.py.

**Rollback target.** Revert the implementation commits. The added columns and table stay unused, and the drive reader's timer is switched off.

**What is not proven.** Nothing has run on the server, and no real drive has been read by the new program.

## MON-01 v2

1 January 2027. Requested by the owner: chart scales that are useful, and a view of 12 hours (issue 210, part one). Follows v1, whose requirements stay.

1. MON-7. Every graph on Status, live ones included, has figures at its foot, middle and top, faint lines at them and times underneath. A graph is fitted to its line, which is averages. A single reading above the top is said in words over the graph. A share starts at zero and its top is at least 10%. A temperature's foot and top are fitted to what is shown, at least 10 degrees apart, so its foot is not zero. Test: atlas/smoke_monitor.py and atlas/smoke_live.py.
2. MON-8. The owner can choose 12 hours, made of the five-minute tallies already kept. Nothing more is stored. Test: atlas/test_metrics.py and atlas/smoke_monitor.py.

**Rollback target.** Revert the implementation commits. No data or table is added.

## MON-01 v3

2 January 2027. Requested by the owner: views of 1 hour and 10 minutes, and disk reads and writes (issue 210, parts two and three, without network). Follows v2, whose requirements stay.

1. MON-9. The owner can choose 10 minutes and 1 hour. They are made of what Atlas reads inside its own container every five seconds and holds in memory for one hour. Nothing is stored, and the hour starts over with Atlas. A time without a reading is a gap. Only the computer Atlas runs on has these views, told by its reporter and Atlas agreeing on when it started. Another computer says it has none. Test: atlas/test_live.py and atlas/smoke_monitor.py.
2. MON-10. Disk reads and writes are bytes a second over whole drives, so partitions and volumes are not counted again. They are shown live and in those two views, in place of how full the disk is. A figure that cannot be read is unknown and never zero. Longer views do not have them. Test: atlas/test_live.py and atlas/smoke_monitor.py.

**Not yet checked.** Nothing has run on the server, so its drives have not been read from inside the container.

**Rollback target.** Revert the implementation commits. No data or table is added.
