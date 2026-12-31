# Home network blocking and monitoring

*Last edited 31 December 2026.*

*State: aside. Waits for a computer that is always on. NextDNS took its place for now.*

## NET-01 v1

Replaced by version 2 below. Merged in pull request 44 on 29 December 2026, before anything was installed.

28 December 2026. Cole read the home network plan, approved it and asked for as much of it as possible to be built before touching any device. The plan itself is a private document. This spec covers the parts that need no router and no device. Owner acceptance of the result is pending.

**Outcome.** At home, Cole can start Pi-hole from settings that already match the plan, gets an email when the server, Atlas or home DNS goes silent, and can see in Atlas what was blocked on earlier days.

**Starting point.** Code: 01c73b0. Pi-hole's settings file names no outside DNS server and keeps lookup records for the 91 days Pi-hole chooses. Atlas keeps only the newest DNS reading. monitoring/watch.py notices a silent Atlas but sends no message and nothing runs it.

**Affected files.** New: laptop/checkin.py, network/test_network.py and their tests. Changed: network/compose.yaml, network/PIHOLE.md, atlas/resolver.py, atlas/recovery.py, atlas/index.html, their tests, verify.py and the guides.

**Exclusions.** No router change, no installation, no account. Pause and list buttons stay simulated. No list of devices on the network and no phone notification from Atlas itself.

1. NET-1. Pi-hole asks Cloudflare's malware-blocking servers, 1.1.1.2 and 1.0.0.2, and keeps lookup records for seven days. The settings page answers on the server only, DNS on its home address only, and the image is pinned. The guide tells how to add 1.1.1.2 as the router's second server and how to prove that the house stays online without Pi-hole. Test: network/test_network.py.
2. NET-2. The server checks in with an outside service every five minutes, once each for the server, Atlas and home DNS. If Atlas or DNS does not answer, its own check-in is held back and the others still go. A check-in that the outside service does not recognise fails loudly. Nothing but the bare address is sent, and the address, which is a secret, is never printed. Test: laptop/test_checkin.py.
3. NET-3. Atlas keeps, for each day and resolver, how many checks found DNS answering and the last known counts. Pi-hole's counts cover the 24 hours before a reading, so the page says so and never adds days together. A day without a reading and a count that was not sent are unknown, not zero. Sample and real days are never mixed. Days are kept for five weeks. Tests: atlas/test_resolver.py and atlas/test_page.py.
4. NET-4. A restored copy keeps the days and forgets the current reading. Forgetting a resolver removes its days. Tests: atlas/test_recovery_tables.py and atlas/test_resolver.py.

**Rollback target.** Revert the implementation commits. The new table stays unused in the database, and nothing else reads it. At home, the steps under Roll back in network/PIHOLE.md.

## NET-01 v2

29 December 2026. After version 1 was merged, Cole was asked who should see the blocking totals, and answered that only Cole should. The rest of version 1 stands. Owner acceptance of the result is pending.

**Outcome.** As in version 1. In addition, only the owner's own sign-in sees how much was looked up and blocked at home.

**Starting point.** Code: 3f05e20. Any sign-in with the read scope gets the latest counts and five weeks of daily ones, from /v1/dns and from the overview.

**Affected files.** atlas/resolver.py, atlas/core.py, atlas/index.html, their tests and the guide.

**Exclusions.** No new scope and no change to who may report, pause, change a list or forget a resolver. Whether DNS answers and whether blocking is on stay visible with the read scope, because alerts and the overall status already say so. As before, a program that reports a reading knows what it sent.

1. NET-1. Pi-hole asks Cloudflare's malware-blocking servers, 1.1.1.2 and 1.0.0.2, and keeps lookup records for seven days. The settings page answers on the server only, DNS on its home address only, and the image is pinned. The guide tells how to add 1.1.1.2 as the router's second server and how to prove that the house stays online without Pi-hole. Test: network/test_network.py.
2. NET-2. The server checks in with an outside service every five minutes, once each for the server, Atlas and home DNS. If Atlas or DNS does not answer, its own check-in is held back and the others still go. A check-in that the outside service does not recognise fails loudly. Nothing but the bare address is sent, and the address, which is a secret, is never printed. Test: laptop/test_checkin.py.
3. NET-3. Atlas keeps, for each day and resolver, how many checks found DNS answering and the last known counts. Pi-hole's counts cover the 24 hours before a reading, so the page says so and never adds days together. A day without a reading and a count that was not sent are unknown, not zero. Sample and real days are never mixed. Days are kept for five weeks. These figures are for the owner, see NET-5. Tests: atlas/test_resolver.py and atlas/test_page.py.
4. NET-4. A restored copy keeps the days and forgets the current reading. Forgetting a resolver removes its days. Tests: atlas/test_recovery_tables.py and atlas/test_resolver.py.
5. NET-5. The counts of the latest reading, the share blocked, the size of the blocklists, the number of devices and every daily figure are sent to the owner only. For any other sign-in the server leaves them out of every answer, and the page says that only the owner sees them, instead of calling them unknown. Tests: atlas/test_resolver.py and atlas/test_page.py.

**Rollback target.** Revert the implementation commit. Nothing is stored differently.
