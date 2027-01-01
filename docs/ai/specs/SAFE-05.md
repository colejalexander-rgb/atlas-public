# Timers on the Linux server

*Last edited 1 January 2027.*

*State: installed. Waits for automatic updates to be switched on there.*

## SAFE-05 v1

1 January 2027. Requested by the owner: get Atlas off the desktop onto its own server. Refines SAFE-04. Owner acceptance is pending.

**Outcome.** The server has a timer for each program that a Windows task runs on the desktop and that has none yet: the check-in, the updater, the pull request reader and the allowance reader. The updater gets Docker without the person's own account gaining any right.

**Starting point.** Code: ce03ddbadcbf. Only the desktop's tasks run these four.

**Decision.** The updater runs as an account of its own that nobody signs in to. Chosen on 1 January 2027 by Claude as coordinator, on the builder's recommendation and not by the owner. It can be changed later.

**Reuse.** The four programs as they are, run by systemd.

**Affected files.** New: install/server_timers.py, its test, docs/ai/setup/SERVER.md.

**Exclusions.** No change to the four programs. Nothing is switched on by writing the files. No NextDNS reading, which is not set up on the desktop. No setting up of agents on the server.

1. TIMER-1. The check-in and the two readers run as the person, never as root or as the updater's account, without Docker.
2. TIMER-2. Only the updater is given Docker, and it runs as atlas-updater.
3. TIMER-3. Its file is written only when that account alone can change the checkout it runs from.
4. TIMER-4. On the server any silence of the check-in is a fault, by day and by night.
5. TIMER-5. The files are written only when asked, and start nothing.
6. TIMER-6. The guide says how the folder changes owner and the way back.

**What is not proven.** No timer has run on a real server, the updater has not updated an Atlas outside its tests, and the allowance reader has not read a real account from Linux.

**Rollback target.** `systemctl disable --now` the timers.
