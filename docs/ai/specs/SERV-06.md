# Disk and network use of each service

*Last edited 2 January 2027.*

*State: planned. Waits for the program to be copied on the server and its figures compared there.*

## SERV-06 v2

2 January 2027. Stage 2 of issue 227, batch S3 of issue 242. Owner acceptance is pending. Extends the processor and memory table.

**Outcome.** The table also shows disk (read and written) and network (received and sent) per second, with history.

**Left out.** Disk space, which needs a program run as administrator and the owner's yes.

**How.** linux/reporter.py sends each unit's bytes on real drives (io.stat) and, of a container with its own network, its counters from /proc. Totals count real drives and cards. A service on the computer's network is unknown. Containers also count local traffic, and readings are a moment apart, so where rows pass the total by 5% Everything else is unknown. Behind disk encryption a service's disk is unknown.

**Affected.** reporter.py, atlas/hostuse.py, monitor.py, recovery.py and the page. One new table, no dependency.

**Way back.** Revert the merge. An older Atlas gets the other figures and ignores the table.

| ID | Input, made up | Expected |
| --- | --- | --- |
| FLOW-1 | Two readings a minute apart | Bytes a second. Rows with Everything else equal the totals |
| FLOW-2 | A unit not counted, a lower total, an old program | Unknown, never zero |
| FLOW-3 | Containers above the cards | Everything else unknown for network |
| FLOW-4 | Drive partitions and layers, a host network container, an unreadable one | Counted once; unknown; unknown |
| FLOW-5 | Another account, 500 days, the computer removed | Nothing shown; bounded; gone |
