# What each service uses

*Last edited 2 January 2027.*

*State: planned. Waits for the program to be copied on the server and its figures compared there.*

## SERV-06 v1

2 January 2027. Stage 1 of issue 227, batch S2 of issue 242, which the owner queued to build. Owner acceptance is pending.

**Outcome.** On Status the owner sees the processor and memory each service and container uses, largest first, with Everything else so that the rows add up to the computer, and each row's history.

**Left out.** Network, disk and disk space, and containers' names, which need the owner's yes to a program run as administrator. Apps inside Atlas are not told apart.

**How.** linux/reporter.py, still without rights, adds the kernel's running totals to its reading, and of a container the short name of its largest program. The part of a name after @ is left out. History takes at most 200 names a day. Atlas works out shares between two readings. History is kept five-minutely for two days, hourly for 31 and daily for 400.

**Affected.** linux/reporter.py, atlas/hostuse.py, monitor.py, recovery.py and the page. Two new tables and no dependency. The names are in the database, and so in its backup copies.

**Way back.** Revert the merge. An older Atlas refuses the new figures and the program sends the rest.

| ID | Input, made up | Expected |
| --- | --- | --- |
| UNITS-1 | Two readings a minute apart | Shares of the whole computer. Rows with Everything else equal its totals |
| UNITS-2 | A unit restarted, a new one, one not read, readings an hour apart | What was used since; all of its total; unknown; a gap |
| UNITS-3 | An old program, a stale reading, an account that is not the owner's | Unknown, never zero. The others see nothing |
| UNITS-4 | A container with a new ID after an update | Atlas keeps one history |
| UNITS-5 | 500 days later, then the computer removed | History stays bounded, then goes |
