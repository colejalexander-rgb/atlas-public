# Timers on the Linux server

*Last edited 1 January 2027.*

*State: off. Waits for the move to the server.*

## SAFE-05 v1

1 January 2027. Requested by the owner: get Atlas off the desktop onto its own server. Refines SAFE-04. Owner acceptance is pending.

**Outcome.** The server has a timer for each program that a Windows task runs on the desktop and that has none yet: the check-in, the updater, the pull request reader and the allowance reader.

**Starting point.** Code: ce03ddbadcbf. Only the desktop's tasks run these four.

**Reuse.** The four programs as they are, run by systemd.

**Affected files.** New: install/server_timers.py, its test, docs/ai/setup/SERVER.md.

**Exclusions.** No change to the four programs. Nothing is switched on by writing the files. No NextDNS reading, which is not set up on the desktop.

1. TIMER-1. Each runs as the owner of the checkout, never as root, and cannot gain more rights.
2. TIMER-2. Only the updater is given Docker, for its own service and not for the user's sign-ins.
3. TIMER-3. Sign-ins and logs are in the same folders as on Windows.
4. TIMER-4. On the server any silence of the check-in is a fault, by day and by night.
5. TIMER-5. The files are written only when asked, and start nothing.

**What is not proven.** No timer has run on a real server, and the updater has not updated an Atlas outside its tests.

**Rollback target.** `systemctl disable --now` the timers.
