# Notices before the server stops working

*Last edited 2 January 2027.*

*State: planned. Waits for a first notice of a new kind to be seen on the server.*

## MON-02 v1

2 January 2027. The first batch of the server health work the owner asked for: the plain rules, with no AI. The numbers below are Claude's proposals. Owner acceptance is pending. Refines MON-01, SERV-05, FUEL-03 and UPDATE-01.

**Outcome.** Atlas raises one notice when a reader goes quiet or stops getting an answer, when memory stays high or the disk is filling fast, and when the updater goes quiet. A reader that was never set up on this computer, or that the owner switched off, raises none.

**A reader is switched off** when no sign-in is named for it or its sign-in is revoked, when what it reads is removed from Atlas, or when its entry under Services is removed. A restore revokes every sign-in, so a reader counts as not set up until it reports again. This replaces the SERV-05 rule that a reader left behind by a move is told. A quiet NextDNS reader now raises a notice, which replaces "nothing rings" in NET-02 NEXT-3.

**Not included.** The health agent. Any repair. A warning before a sign-in or key ends, beyond the Google sign-in for backups, which Atlas already gives: no other end date reaches Atlas, and sending one needs a program on the computer.

**Affected.** atlas/monitor.py, metrics.py, alerts.py, follow.py, upkeep.py, resolver.py. No new table or stored field, no dependency, nothing new sent anywhere.

**Way back.** Revert the merge. Open notices of the new kinds then close by themselves.

**Checks**, each with made-up readings:

| ID | Input | Expected |
| --- | --- | --- |
| HEALTH-1 | A host reports memory at 95% for 30 minutes, then 80% | One notice, none for five minutes of it, and one recovery |
| HEALTH-2 | A disk goes from 60% to 70% in a day. Another goes from 20% to 30% | One notice for the first, which is full within a week at that pace. None for the second |
| HEALTH-3 | The updater reports, then stops. Another Atlas never heard one | One notice and one recovery when it reports again. None for the other |
| HEALTH-4 | The NextDNS reader goes quiet, or cannot read the figures. Then its entry is removed | One notice. None after removal |
| HEALTH-5 | The pull request reader reports every ten minutes that GitHub gives no list, for over an hour | One notice |
| HEALTH-6 | A reader with a good sign-in stops. A reader whose sign-in was revoked or is not named stops | One notice for the first. None for the second, and an open one closes silently |
