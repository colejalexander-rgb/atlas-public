# A backup that catches up and shows its age

*Last edited 31 December 2026.*

*State: installed. Waits for one night off, a late backup seen on Status, and sleep and wake.*

## SAFE-01 v1

30 December 2026. Requested by the owner on 30 December 2026, in the plan to finish Atlas: safe to rely on. The desktop is sometimes off at night, and that has to be allowed for. Refines DESKTOP-01 and C7. Owner acceptance is pending.

**Outcome.** Status shows the desktop's real state and the age of its backup, a missed night is caught up without anyone's help, and a rebuild from the copy away from the computer can be tried beside the running Atlas.

**Starting point.** Code: 31764ae1dfef. A nightly task copies the database. When Docker is not ready after a night off, that copy fails until the next night. The page shows no real host, and nobody is told about a late copy. A full rebuild has not been rehearsed.

**Affected files.** install/desktop_backup.py, install/desktop_reporter.py, install/rebuild_check.py, atlas/alerts.py, atlas/compose.rebuild.yaml, their tests, HOST.md, install/README.md.

**Exclusions.** No message to a phone, no outside service, no encryption, no new dependency, no change to what a copy holds or how long it is kept, no temperature reading, no control of the computer.

1. SAFE-1. Catching up. `run FOLDER --unless-newer 20` makes no copy and writes no log line while the newest finished copy is under 20 hours old. Otherwise it does what `run` does. As an hourly task it makes about one copy a day and catches up a missed one within an hour of the computer being ready.
2. SAFE-2. Reading. The reporter sends processor, memory and the fullest named drive in percent, the time since Windows started, and whether Docker, Tailscale and Google Drive for desktop run. What cannot be read is sent as missing, never as zero. For 15 minutes after Windows started, a service that does not run yet is left out.
3. SAFE-3. Backup. The reading holds the time of the newest finished copy. Its result is a failure only when the last run failed and that copy is over 30 hours old, or when there is no finished copy. The restore test is the last `drill` that matched. No file name, folder or error text is sent.
4. SAFE-4. On Status. A copy over 48 hours old, a failure as in SAFE-3 and a restore test over 30 days old each show as a problem, and go away once put right.
5. SAFE-5. After a night off. When Atlas starts, a silence that began before its start is not told as a problem for 15 minutes. A host that is still silent after that is told once. A silence that begins while Atlas runs is told as before.
6. SAFE-6. Limited sign-in. The reporter works with a sign-in that can only send readings. It refuses a token file that other people on the computer can read. Without `--live` its readings are marked as sample data. `--print` shows a reading and sends nothing.
7. SAFE-7. Rebuild. `atlas/compose.rebuild.yaml` starts a second Atlas on another port with its own project and volume and with every outside connection off. After a restore into it, `rebuild_check.py` compares finance records, finance settings, job postings with decisions, job settings, shifts and Burble settings of both, and prints same or different for each and nothing else.
8. SAFE-8. Guide. HOST.md has the exact lines for each task, the sign-in, the rebuild and its removal, and how to undo each of them.

**Rollback target.** Remove the tasks and revoke the sign-in, then revert the implementation commit. Copies stay as they are.
