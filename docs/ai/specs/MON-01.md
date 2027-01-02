# Server monitoring on Status

*Last edited 1 January 2027.*

*State: installed. Waits for the network program's install and the owner's look at the page.*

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

## MON-01 v4

2 January 2027. Requested by the owner: live network traffic (issue 210, the rest of part three; batch C3 of issue 216, which the owner approved with this program in it). Follows v3, whose requirements stay.

**Outcome.** Status shows what the computer downloads and uploads, within two seconds.

**Design.** Atlas's container sees only its own network, so a small program runs on the computer. Once a second it reads the byte counts of the network cards and sends them to Atlas, which holds them in memory. It has no administrator rights and no new sign-in: it uses the reporter's, which can only report. Only real cards count, so a bridge, a container's link or Tailscale's own is not counted a second time. No package is added: the program is Python's own library and the reporter that is already there.

**Reuse.** The report sign-in, the way `linux/reporter.py` sends, and the live stream, held hour and charts of v3. A monitoring program was set aside for the reason in v1.

**Affected files.** New: linux/network_reader.py and its test. Changed: atlas/live.py, the Status page parts, their tests, SETUP.md and the guides.

**Exclusions.** No change to stored data: network figures are not in the graphs of 12 hours and more. Nothing is blocked, controlled or opened to another computer. Which program or device used the traffic is not read.

1. MON-11. A report sign-in, or the owner's, can send the counts. Any other sign-in, a wrong one and a computer whose start differs from Atlas's by more than 30 seconds are refused. Speeds come from two readings of the same cards. A count that started over, or a pause of more than three seconds, gives unknown. Nothing is written, and the sending does not hold back an update. Test: atlas/test_live.py.
2. MON-12. The program sends real cards only and needs no administrator. While Atlas is away or refuses, it waits and goes on, and says so once. Test: linux/test_network_reader.py.
3. MON-13. Status shows download and upload with the live figures and in the views of 10 minutes and 1 hour. Without figures they are unknown, never zero, and Status says the network program is not installed or not running. Test: atlas/smoke_live.py and atlas/smoke_monitor.py.

**Rollback target.** Turn the program off (`sudo systemctl disable --now atlas-network-reader.service`) and revert the implementation commits. No data or table is added.

**What is not proven.** Nothing has run on the server, no real network card has been read and the service has not been started by systemd there.
