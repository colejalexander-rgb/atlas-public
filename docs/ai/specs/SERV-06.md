# Disk and network use of each service

*Last edited 2 January 2027.*

*State: planned. Waits for the program to be copied on the server and its figures compared there.*

## SERV-06 v2

2 January 2027. Stage 2 of issue 227, batch S3 of issue 242. Owner acceptance is pending. Extends the processor and memory table.

**Outcome.** On Status the table also shows disk activity (read and written together) and network activity (received and sent together) per second, with history.

**Left out.** Disk space, which needs a program run as administrator and waits for the owner's yes. No new right, key or sign-in.

**How.** linux/reporter.py sends each unit's bytes on real drives from its group (io.stat) and, of a container with a network of its own, its counters from /proc. The computer's totals count real drives and network cards only. A service on the computer's own network is unknown. A container also counts what it sends to programs on this computer, so where containers exceed the cards by more than 5%, Everything else is unknown.

**Affected.** linux/reporter.py, atlas/hostuse.py, monitor.py, recovery.py and the page. One new table and no dependency.

**Way back.** Revert the merge. An older Atlas gets the other figures, and the new table stays unused.

| ID | Input, made up | Expected |
| --- | --- | --- |
| FLOW-1 | Two readings a minute apart | Bytes a second. Rows with Everything else equal the totals |
| FLOW-2 | A unit not counted, a lower total, an old program | Unknown, never zero |
| FLOW-3 | Containers above the cards | Everything else unknown for network |
| FLOW-4 | Drive partitions and layers, a host network container, an unreadable one | Counted once; unknown; unknown |
| FLOW-5 | Another account, 500 days, the computer removed | Nothing shown; bounded; gone |
