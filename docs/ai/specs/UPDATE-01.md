# Atlas keeps itself on main

*Last edited 1 January 2027.*

*State: installed. Waits for a look at the first update it makes by itself.*

## UPDATE-01 v1

30 December 2026. Requested by the owner on 30 December 2026: main should always run live, updating only while no client is open, or at the press of a "Pull from main" button in the page. The owner accepts that a bad merge can reach the installed copy, because there are backups. Refines DESKTOP-01. Installing it and switching it on each need the owner's yes. Owner acceptance is pending.

**Outcome.** What is merged reaches the installed Atlas without anybody typing a command. A version that does not work is taken back by itself, with the data as it was.

**Starting point.** Code: bb1a16f0e7d4. An update is made by hand, step by step, after a yes for each. GitHub checks each pull request, but not the commit that a merge makes.

**Affected files.** install/updater.py, atlas/follow.py, atlas/trial.py, atlas/app.py, atlas/alerts.py, atlas/recovery.py, atlas/Dockerfile, .github/workflows/verify.yml, their tests, HOST.md, install/README.md. The button is a second pull request.

**Exclusions.** GitHub never gets a way into the computer: the updater only asks. It has no GitHub key, merges nothing and is no runner. No change to .env, Windows, scheduled tasks or Tailscale. No new dependency. No going back to an older version from the page.

1. FRESH-1. Which version. Only the newest commit of main that GitHub names for this repository, and only when the check workflow ran on exactly that commit for main and the jobs portable, docker and browser all succeeded there. Skipped, cancelled, missing or unreadable counts as not passed. The installed version must be an earlier commit of the same line, without local changes.
2. FRESH-2. By itself. Off until the owner switches it on in Atlas. Then it updates only while no page of Atlas is in use and nothing runs: no agent, answer, bank sync, job fetch or import, no game or Gaming, and no Stop all work. A page is in use while it is visible, and for five minutes after. This is asked again right before Atlas stops. At most one automatic update an hour.
3. FRESH-3. The button. Only the owner can press it. It works while pages are open and while FRESH-2 is off, waits for running work, and lapses after an hour. It never skips FRESH-1, FRESH-4 or the backup.
4. FRESH-4. What waits for the owner. Never by itself: a version that changes how data is stored or any stored row when it starts, one that changes the container settings, and one that changes programs that run outside the container. The page names which of these it is. A press that accepts them counts for that one commit.
5. FRESH-5. Before Atlas stops. A backup as always, the new image, and a trial start on a copy of the data without any network. If one fails, the running Atlas was never touched.
6. FRESH-6. The switch. With Atlas stopped, its database is copied beside itself. Then the new version starts and is checked: healthy, the right version, sign-in still required, database whole, and no app's records gone. If a check fails, the old version comes back with exactly that database, sign-ins included. What the failed version wrote is kept in a file of its own.
7. FRESH-7. Cut short. If the computer goes off in the middle, the next run finishes the update when the new version works, and otherwise goes back. More than 30 minutes later it no longer puts old data back by itself, and says that a person is needed.
8. FRESH-8. Told. Atlas shows the installed and the newest version, what is new, what it waits for and how the last update went. Going back rings the owner's phone like any other problem. A version that was taken back is not tried again by itself.
9. FRESH-9. Little trust. Atlas can only say "you may" or "please". The updater decides what to install from GitHub's answers alone. Its sign-in can only send readings. A restored backup never updates by itself.

**Rollback target.** Switch it off in Atlas, remove the scheduled task and revoke the sign-in. The older way to update in HOST.md section 6 keeps working.

## UPDATE-01 v2

31 December 2026. Refines v1 after the first press on the real computer, which stopped on a false alarm: the trial ran without the installed settings, so passkeys counted as off, and the start then ends every saved sign-in on the copy.

**Outcome.** A saved sign-in no longer makes a version wait. One that really changes stored data still waits. The owner notices when a press has installed nothing.

1. FRESH-4 and FRESH-5, refined. The trial gets the installed settings ATLAS_PASSKEYS, ATLAS_TS_HOST and ATLAS_PRACTICE, as Docker works them out for the start itself. Today only the first two decide what a start clears. No table is left out of the comparison. The trial gets no key, no network and no switch for a timed job. A setting that comes to decide what a start changes must be added to NEEDED in install/updater.py in the same pull request. Left out, it can cause a false alarm or hide a real change. That edit changes a program on the computer, so such a version waits for a yes in any case.
2. FRESH-8, refined. When a press ends without an update because the version needs a yes that the press did not give, the page says so in plain words, and one alert goes out like for any other problem. Each such press is told once. Both end when something else is installed, the updater has tried, or the owner takes a later press back.

## UPDATE-01 v3

31 December 2026. Refines v2. Requested by the owner on 31 December 2026: one press for an update, not two.

**Outcome.** A press installs a version that changes stored data without a second question, and the page says afterwards what changed.

1. FRESH-3 and FRESH-4, refined. Any press covers a change to stored data, also when only the trial finds it and when main has moved on since the page was drawn. The page says beside the button that this can happen, and that going back later would lose what was recorded since. Changes to the container settings or to programs on the computer are known before the press, so they are still named first and need a yes for that one commit. Without a press such a version and one that changes stored data still wait.
2. FRESH-8, refined. After an update that changed stored data the page names the tables, and never a record.
3. Unchanged: the backup, the trial on a copy, the copy of the database at the switch, the checks afterwards and going back by itself.

## UPDATE-01 v4

1 January 2027. Refines v3. Requested by the owner on 1 January 2027: updates install without asking.

**Outcome.** A version that changes settings or stored data installs like any other. One that removes stored data still asks. Every merge to main is therefore a deployment.

1. FRESH-3, replaced for settings and data. The Dockerfile and a change to stored data that removes nothing no longer wait. Compose files arrive by themselves when, worked out with the installed settings file, only these keys of the service atlas differ: HARMLESS in install/updater.py (environment, labels, health check, limits and the like). Any other difference waits for a yes, as does a file in place of `.env`. The trial gets the settings that the start will have.
2. FRESH-4, refined. The trial also says what a start removed: a table, a column, or rows from a table that does not empty itself by design (PASSING in atlas/trial.py). Such a version waits for a yes that names it, for that one commit. A press alone no longer covers it. A trial that does not say is taken to have removed something.
3. Programs on the computer wait as before, until they have a way back of their own.
4. Unchanged: GitHub's checks, no page in view, the fresh backup, the copy of the database at the switch, the checks afterwards and going back by itself.
5. GitHub's Docker job also rehearses each change: it installs the version before, with made-up records, and updates it.

**Known limits.** The trial lasts two seconds on a copy. It does not see values written over in place, or data that the new version removes later. Rows that are deleted while as many are added do not show. An environment setting can pass a value from the installed settings file to Atlas.

## UPDATE-01 v5

1 January 2027. Refines v4. Requested by the owner on 1 January 2027, as for v4: program changes install without asking once they have a tested way back.

**Outcome.** A new updater or backup program installs by itself, and a broken one is taken back without anybody.

1. install/guard.py, copied once outside the checkout and run by its own task, takes the checkout back when the new programs have not looked at main, reached Atlas and made a backup after six of its runs. The version is not tried again by itself, and a later one installs.
2. Only the files in FREE in install/updater.py arrive by themselves, and only while the guard was seen within the hour. Reporters, agent programs, the guard itself and everything else still wait, as they have no such check.
3. No further update starts while one is on trial.
4. The copy made just before each of the last five updates stays (UPDATES in install/desktop_backup.py), as several updates a day would otherwise leave only the last copy of that day.

**Known limits.** The way back is for programs that do not work, not for harmful ones: a merged updater can do on the computer whatever its user can. Containers and data stay at the new version when the files go back. Not yet tried on Windows.

**Between a harmful merge and the computer,** once FREE files arrive by themselves. As read on 1 January 2027:

- Stands: only the owner's account and the agents working through it merge. Main takes changes by pull request only, with no rewriting, and only after the portable, docker and browser checks passed. The updater takes only a commit whose own checks passed on main. Large changes get a second reader and a security read.
- Does not stand: GitHub requires no approval, the reads are a rule that agents follow and nothing enforces, and the checks run as the merged version defines them.
- Would strengthen it: keep updater.py waiting and free only the backup; or require the owner's approval on GitHub for install/ and .github/, which only works if agents merge with an account other than the owner's; or have the updater ask for a yes whenever .github/ or install/ changed.

The owner decides this in plain words before v5 merges.
