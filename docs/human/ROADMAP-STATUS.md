# Roadmap

*Last edited 1 January 2027.*

What comes next, in the order that matters. The state of each feature stands at the top of its page in the [specs folder](../ai/specs). This page repeats none of it.

## Milestones

The [goals](GOALS.md) say what Atlas is for and when it is finished. These seven milestones lead there. The owner approved them on 30 December 2026. A milestone is done only when the owner can see the result. 4, 5 and 6 do not depend on each other. No dates are set, because days of real use set the pace.

| Milestone | Done when |
|---|---|
| 1. Safe to rely on | Atlas has been rebuilt in a clean place from the copy away from the computer alone, and counts and Finance totals match. A late or failed backup shows a warning. After a night with the computer off, every missed job has caught up within an hour. Sleep and wake have been tried |
| 2. Useful every day | Job Search and Finance have replaced the older apps for one normal week, and the owner has accepted them. Balances are right. Atlas finds postings itself and misses nothing wanted that the older app found. Practice screens are hidden, Apps is on the phone's bottom bar and the guides are correct |
| 3. Tells you when something breaks | Status shows the computer, the backup, the bank sync and job fetching, with history. Stopping one on purpose brings a phone alert within 15 minutes. A check from outside covers the computer going off, and stays quiet about a normal night |
| 4. Older apps retired | Every older app is marked moved, replaced or dropped. Job Search goes through the whole change first, with a rehearsed way back. Burble's load boards and job scores are in Atlas, or the owner does not need them. Nothing in use runs from a disk that has not passed its health check |
| 5. Agents do real work | One job by a real AI ends in a change the owner would accept. Then a week of daily jobs stays inside the share that was set, and the stop button is tested. Then the share grows until little of the week goes unused |
| 6. Home and network | One lamp works from Atlas, and from its wall switch when the computer is off. Ad blocking runs on one device, then the rest, and the internet never depends on the desktop |
| 7. Income experiment | The first income experiment, retail arbitrage on paper, ends in keep going or stop. Others come after it, on paper first. The budget stays at zero until the owner changes it |

## What is next

**A week of normal use.** It decides milestone 2: Job Search and Finance with the owner's own records. Milestone 1 still needs one night with the computer off, and sleep and wake. New versions reach the desktop by themselves while nobody uses Atlas ([UPDATE-01](../ai/specs/UPDATE-01.md)). One that changes stored data, settings or a program there waits for the owner's press.

Then, each with the owner's yes:

1. Drafts for applications ([JOB-24](../ai/specs/JOB-24.md)). The loop they need runs the real Claude since 31 December 2026 ([TEAM-03](../ai/specs/TEAM-03.md)). Its first small job passed its test and its check.
2. The switches that are still off. The top of each one's [spec](../ai/specs) says what it waits for.
3. Retiring the older apps one at a time, after step 7 of [HOME.md](HOME.md).

When two are equally ready, take the one that removes a recurring chore, protects income or prevents data loss.

The open checks at home are steps 6, 7 and 9 of [HOME.md](HOME.md).

## Later

- **Development platform** ([DEV-01](../ai/specs/DEV-01.md)). Atlas's own checks for private projects need a limited GitHub key and the owner's yes. After them come agents on real projects, then releases with a way back.
- **Home and media.** Lights, TV, voice, Jellyfin and radio work on made-up data only and wait for the devices. [HOME.md](HOME.md#devices-one-line-each) has a line for each.
- **Home network.** Pi-hole waits for a computer that is always on ([docs/ai/setup/PIHOLE.md](../ai/setup/PIHOLE.md)).
- **Page gaps** found on 29 December 2026: a section has no address to return to, histories without a trend line, dates in several styles, no undo for a cancelled task or a revoked sign-in, and no compact view or saved filters. The redesign of the screens decides which stay.

## Still to build

- **Advisors** ([ADVISE-01](../ai/specs/ADVISE-01.md)). No worker asks Fable yet, and the loop does not yet cause a question from a project's files.
- **Product Owner** ([OWNER-01](../ai/specs/OWNER-01.md)). After the first real run, read its notes with the owner. Then a second area, Finance, with its own spec.
- **Job Search settings** ([JOB-26](../ai/specs/JOB-26.md)). The weights and the rules that are patterns have no page.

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
- The browser checks on Windows or a real phone. GitHub runs them on Linux, one of them in the engine of Safari.
- The owner's acceptance of a feature, recorded in Atlas.
