# Guided Windows inventory and installation rehearsal

*Last edited 31 December 2026.*

*State: installed.*

## INSTALL-01 v1

28 December 2026. Issue #13, roadmap C1 to C8, D1 to D5 and HOME. Proposed scope. Owner acceptance is pending.

**Outcome.** At home Cole runs one command on the Windows desktop. It changes nothing and says, in order, what is ready, what blocks a Docker rehearsal, why, and what to do about it. The installation, a failure half way and a repeat are rehearsed beforehand on made-up data.

**Starting point.** Code: the head of the MEM-02 branch, 57e44ec7f170. host-readiness collects Windows metadata as JSON but does not judge it, look at ports, tools, databases or the backup share, or say what to do. laptop/backup.py is tested. No installation has been rehearsed from start to finish.

**Affected files.** A new install folder, host-readiness (only what the plan needs), HOST.md, README.md and verify.py. No change to the apps, laptop/backup.py or any Compose file.

**Rules**

- The inventory only reads. It writes no file unless asked for a private report, which is refused inside a Git checkout.
- The plan is made to be shared: no paths, computer, account, container or volume names, addresses, serials or commit messages. The private report has the details and stays on the computer.
- Unknown is never ready. A check that could not run says so.
- The rehearsal takes no path to real data. It works only in a new temporary folder it made, and stops only what it started.
- The retired controller is reported and left alone.

**Exclusions.** No installs, repairs, disk tests, firewall or share changes, elevation, migration of a real app or change to the desktop. No option that applies the plan to a real computer.

1. INSTALL-1. From a clean checkout one PowerShell command prints a plan in JSON with, for each check, a state, a reason and a next step: tools, checkout, Git state of known projects, services, port 8876, storage, Docker volumes, databases, backup folder and share, backup password, and what cannot be known from there. A made-up Windows computer with names and secrets in every field gives a plan that contains none of them. Without Python it still prints a plan, blocked by that. The source is checked for commands that change anything.
2. INSTALL-2. Each of these alone blocks the plan with its own reason, before anything is written: no Docker, port 8876 in use, under 20 GB free, E: unresolved, a dirty Atlas checkout, no saved backup password, backup folder missing or unavailable. The rehearsal refuses to install over data newer than its backup.
3. INSTALL-3. On isolated storage, an encrypted backup restores with the same counts per table and the sample workflow gives the same answer. A restore works from the copy and the saved password alone. An offline destination fails and keeps the last good date. A share open to other accounts, a copy older than 48 hours and app folders missing from the backup are reported. Seven daily and four weekly copies are kept. Everything that needs Windows itself is marked pending.
4. INSTALL-4. The rehearsal checks the Compose configuration, project name, loopback address and health check when Compose is present, and says so when it is not. A failure injected after the new version has started puts the earlier version and its data back. Two clean repeats leave one service, the same volumes and the same rows. No command that removes a volume appears in the code.
5. INSTALL-5. The README gives the command, a sample plan, exit codes, recovery steps and the checks still needed on Windows, the laptop, the Docker daemon and a real restore.

**Rollback target.** Revert this branch. The inventory and rehearsal leave nothing behind.
