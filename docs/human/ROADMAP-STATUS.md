# Roadmap

*Last edited 2 January 2027.*

What comes next, in the order that matters. `python tools/status.py` lists the state of each feature.

## Milestones

The [goals](GOALS.md) say what Atlas is for and when it is finished. The owner approved these seven milestones on 30 December 2026. One is done only when the owner can see the result. 4, 5 and 6 do not depend on each other. There are no dates.

| Milestone | Done when |
|---|---|
| 1. Safe to rely on | Atlas has been rebuilt in a clean place from the copy away from the computer alone, and counts and Finance totals match. A late or failed backup shows a warning. After a night with the computer off, every missed job has caught up within an hour. Sleep and wake have been tried |
| 2. Useful every day | Job Search and Finance have replaced the older apps for one normal week, and the owner has accepted them. Balances are right. Atlas finds postings itself and misses nothing wanted that the older app found. Practice screens are hidden, Apps is on the phone's bottom bar and the guides are correct |
| 3. Tells you when something breaks | Status shows the computer, the backup, the bank sync and job fetching, with history. Stopping one on purpose brings a phone alert within 15 minutes. A check from outside covers the computer going off, and stays quiet about a normal night |
| 4. Older apps retired | Every older app is marked moved, replaced or dropped. Job Search goes through the whole change first, with a rehearsed way back. Burble's load boards and job scores are in Atlas, or the owner does not need them. Nothing in use runs from a disk that has not passed its health check |
| 5. Agents do real work | One job by a real AI ends in a change the owner would accept. Then a week of daily jobs stays inside the share that was set, and the stop button is tested. Then the share grows until little of the week goes unused |
| 6. Home and network | One lamp works from Atlas, and from its wall switch when the computer is off. Ad blocking runs on one device, then the rest, and the internet never depends on Atlas |
| 7. Income experiment | The first income experiment, retail arbitrage on paper, ends in keep going or stop. Others come after it, on paper first. The budget stays at zero until the owner changes it |

## What each goal has to show

The five [goals](GOALS.md), each by what you can see ([issue 233](https://github.com/colejalexander-rgb/atlas-public/issues/233)).

| Goal | Shows itself when |
|---|---|
| Replace the older apps | One role leads to its effect on cash, without retyping |
| Home services | Home works with Atlas off, and a restore brings Atlas back |
| Agents | A suggestion names its evidence, what is uncertain and how to correct it |
| Income experiments | A cheap test ends in keep going or stop. Hoped-for money stays out of your cash |
| Building software | One page shows the agreed scope, a preview, the open decision and the version running |

## What is next

**A week of normal use** on the server decides milestone 2: Job Search and Finance with the owner's own records. The older apps are already switched off.

Then, each with the owner's yes:

1. A tried way to run the real Claude on the server.
2. Drafts for applications ([JOB-24](../ai/specs/JOB-24.md)), which need it.
3. The other switches that are still off.

When two are equally ready, take the one that removes a recurring chore, protects income or prevents data loss.

## Open checks for the owner

Built, and not yet seen working for real.

| Area | To do |
|---|---|
| Server | See a real stop send an email. Rehearse bringing back one app. See a late backup on Status. The steps left in [HOME.md](HOME.md) |
| iPhone | Look at an open app, the redesigned screens, the screen fixes and the pull requests with real data. Try the keyboard, date pickers, notch and Home Screen |
| Job Search | A week on your own records: limits, picks, applying, interviews and what gets answers. Say yes to the rating settings. Look at each job source, the first LinkedIn and Indeed run, Rippling, iCIMS and one added link. Fetch the public employer list |
| Finance | Use the changes, loans, balances and subscriptions. Check the speed of a save and a real break at a bank. Say whether an old account is closed. A bank that stays stuck on old rows is not noticed yet |
| Other apps | Check that real load boards show inside Atlas, try Food with your kitchen, look up 20 real resale items and use the income experiments and What's new |
| Agents and Development | More real jobs, and one sent back. Record a first real feature. Compare AI use with the providers' records |
| Assistants | Try the shared memory in the phone apps |

## Later

- **Development platform** ([DEV-01](../ai/specs/DEV-01.md)): Atlas's own checks for private projects, agents on real projects, then releases with a way back.
- **Home and media.** Lights, TV, voice, Jellyfin, radio and Pi-hole wait for devices ([HOME.md](HOME.md)).
- **Page gaps:** section addresses, trend lines, one date style, undo for a cancelled task or revoked sign-in, compact view and saved filters.

## Still to build

- **Advisors** ([ADVISE-01](../ai/specs/ADVISE-01.md)). No worker asks Fable yet, and the loop does not yet cause a question from a project's files.
- **Product Owner** ([OWNER-01](../ai/specs/OWNER-01.md)). After the first real run, read its notes with the owner. Then a second area, Finance, with its own spec.
- **Job Search settings.** The weights and the rules that are patterns have no page.

## Waiting on a decision

Nothing here changes until Cole says. Each keeps its current behaviour.

| Question | Today |
|---|---|
| May a second reviewer's approval replace another's "changes requested" on the same commit? | It does. Both stay in the history |
| Should new check results on an already approved commit reopen the approval? | They do not |
| Should an old demo or handoff still count after a new commit? | It does |
| Should a feature's history have a size limit? | It has none |
| How long may a removed service stay listed as missing before its alert is dropped? | 24 hours |
| How long are the answers kept that Atlas saves for repeated requests? | For ever |

## Never shown yet

- A review by a different AI than the one that wrote the code. So far a second Claude session reads each large change.
- The browser checks on a real phone.
- The owner's acceptance of a feature, recorded in Atlas.
