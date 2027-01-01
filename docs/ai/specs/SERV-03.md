# Readings from the listed apps

*Last edited 31 December 2026.*

*State: practice. Waits for a list of real apps. Its schedule is for Linux only.*

## SERV-03 v1

29 December 2026. From Cole's first goal for Atlas, running the services Cole has built, and the item "Readings from the real apps" in [ROADMAP-STATUS.md](../../human/ROADMAP-STATUS.md). Cole asked for development to continue overnight. Owner acceptance is pending.

**Outcome.** A small program at home asks each listed app's address whether it answers, and tells Atlas. Atlas's Services list then follows the real apps without Atlas calling any of them.

**Starting point.** Code: 05fa16f. Atlas accepts a reading per service from an identity that can only report. Nothing sends one except the samples and the tests.

**Affected files.** New laptop/service_reporter.py, laptop/test_service_reporter.py and laptop/SERVICES.md. Changed: laptop/reporter.py, verify.py, the guides and status pages. Atlas does not change.

**Exclusions.** Not run at home and no real app is contacted. The list of real apps waits for Cole's inventory. It does not count opens, errors, memory or storage, and leaves them out. It does not start, stop or sign in to an app.

1. SREAD-1. One web request goes to each address in the owner's file. An answer that is not an error, or that asks for a sign-in, is running. A server error, a missing page, a broken answer or a reply that does not come in time is unhealthy. A refused connection is stopped. A machine or name that cannot be reached is unknown, because the fault may be the network. A bad answer is asked for twice before it counts. Test: laptop/test_service_reporter.py.
2. SREAD-2. One app that hangs, or one that Atlas does not list, does not stop or hold up the readings of the others. The whole check ends within a minute. The program ends with an error if any reading was refused, so the schedule shows it. Test: laptop/test_service_reporter.py.
3. SREAD-3. It only reads: a GET, no redirect followed, no proxy, no sign-in and no part of the answer kept. An address with a sign-in in it is refused, and no address is printed or sent to Atlas. The credential goes only to Atlas over https or on the same machine. Readings are sample data unless the owner adds --live and Atlas allows it. Test: laptop/test_service_reporter.py.
4. SREAD-4. A mistake in the file is explained in one line that names the entry and not its address, and nothing is sent. The schedule files are written on request and never installed. Test: laptop/test_service_reporter.py.

**Rollback target.** Revert the implementation commit. At home, disable the timer. Atlas then shows the services as unknown after five minutes.
