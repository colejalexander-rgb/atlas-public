# Disk and network use of each service

*Last edited 2 January 2027.*

*State: planned. Waits for the program to be copied on the server and its figures compared there.*

## SERV-06 v2

2 January 2027. Stage 2 of issue 227, batch S3 of issue 242. Owner acceptance is pending.

**Outcome.** The table also shows disk and network per second, with history.

**Left out.** Disk space, which needs an administrator program and the owner's yes.

**How.** reporter.py sends each unit's bytes on real drives (io.stat) and, of a container with its own network, its counters from /proc. Totals count real drives and cards. Anything else is unknown, as is disk per unit behind encryption. Containers also count local traffic: where rows pass a total by 5%, Everything else is unknown.

**Affected.** reporter.py, hostuse.py, monitor.py, recovery.py, the page. One new table, no dependency.

**Way back.** Revert the merge. The new table stays unused.

| ID | Input, made up | Expected |
| --- | --- | --- |
| FLOW-1 | Two readings a minute apart | Bytes a second. Rows with Everything else equal the totals |
| FLOW-2 | A unit not counted, a lower total, an old program | Unknown, never zero |
| FLOW-3 | Containers above the cards | Everything else unknown for network |
| FLOW-4 | Drive partitions and layers, a host network container, an unreadable one | Counted once; unknown; unknown |
| FLOW-5 | Another account, 500 days, the computer removed | Nothing shown; bounded; gone |
