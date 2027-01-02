# The Orbit redesign

*Last edited 1 January 2027.*

*State: installed. Waits for a look on the real iPhone.*

## ORBIT-01 v1

30 December 2026. Requested by the owner on 30 December 2026: take the Orbit redesign from its handoff through implementation and verification, keep the selected look, and put the visibility of AI agents and development progress first. Refines DASH-01, UI-01, CREW-01, MAP-02, DEV-02, FIN-05 and PAGE-01. The full wishes are [PRODUCT.md](https://github.com/colejalexander-rgb/atlas-public/blob/773ab7da2a91/docs/ai/orbit/PRODUCT.md) and the order of work is [DELIVERY.md](https://github.com/colejalexander-rgb/atlas-public/blob/773ab7da2a91/docs/ai/orbit/DELIVERY.md).

**Outcome.** The owner opens Atlas on a phone or a desktop and sees at once what needs them, what the agents are doing and how far development is. One or two taps lead to the cause, the evidence and who acts next. The apps open inside the same frame.

**Starting point.** Code: 30c125479cb1. The page opens on Status. Agents, features and pull requests are each on a page of their own, and nothing joins them. Finance has no picture of the balance over time.

**Affected files.** atlas/orbit.js, atlas/index.html, atlas/sections.py, atlas/crew.py, atlas/features.py, atlas/job_search.py, atlas/app.py, atlas/Dockerfile, .dockerignore, verify.py, the browser checks, DESIGN.md and the guides.

**Exclusions.** No provider is switched on and no real agent is started. No new permission. Nothing external is changed. No live view of Claude or Codex sessions outside Atlas: Atlas cannot see them, and the page says so. GigCheck stays set aside. Nothing is installed on the owner's computer before the owner says yes.

### Where each fact comes from

Nothing may be shown that has no source here. The stage, blockers and next actor of a feature are worked out by features.py alone. The page never works them out a second time.

| Shown | Source | State |
|---|---|---|
| Who works now | `pool.leases` in the overview: task, worker, attempt, start, end | Available. Active only while the lease runs and the overview is current |
| Role, provider wanted, second choice, may start and why | `crew` in the overview | Available |
| Provider and model that ran | attempts | Available. Model is often unknown |
| Topic of an agent | A new column in `crew`, set by the owner | Missing today. Never guessed from a name |
| Tasks of a feature | `tasks` in the agreed record | Available |
| Agent of a feature | feature, its tasks, then the agent named on the task, attempt or lease | Derived by ID |
| What a try was made from, and whether that is still current | `inputs` of a task: source, attempt, current | Available |
| Stage, blockers, next actor, criteria proven | features | Available |
| Which task proves which criterion | Not recorded | Unsupported. Criteria are shown for the feature, not for a task |
| Branch, pull request, checks | features, and the pull request list for the owner | Available, two sources, shown apart |
| Merged is deployed | Not recorded together | Unsupported. Deployment is its own line and reads unknown without a record |
| Roadmap line of a feature | Not recorded | Unsupported. No line is drawn |
| Private reasoning, raw prompts, credentials | Never read | Never shown |
| Balance over time | Dated balance records in the finance data | Available on the days a balance was read. Other days are gaps |

### Acceptance

The parts are built in this order. Each part is a pull request of its own that leaves Atlas usable.

**Look and frame**

1. ORB-1. Look. The Orbit colors, type and spacing hold on every page, dark, light and following the system. Text keeps a contrast of 4.5 to 1 and every control on a phone is 44 pixels high.
2. ORB-2. Frame. On a desktop the sections stand at the left with a symbol and a name. Opening an app folds them to a narrow rail, and Today, the other apps and search stay one press away. On a phone the main sections are at the bottom, and in an app a bar at the top leads back. There is no second window and no app that is open twice.
3. ORB-3. Safety stays. The state of the computers, Stop all work and waiting approvals are on the first screen of every section, as before.

**Today**

4. ORB-4. First screen. Atlas opens on Today. On a phone of 390 by 844 the first screen shows the most pressing decision, how many agents work, what is blocked in development, and how old this is. On a desktop development progress and the agents stand side by side.
5. ORB-5. Order and counts. What needs the owner comes first, then failures, then the rest. The same thing never appears twice. Each count opens the list it counts. When nothing needs the owner, the last proven outcome and its time are shown.
6. ORB-6. Unknown stays unknown. A part that could not be read says so and is never counted as zero. After a failed refresh, nothing reads as working now.
7. ORB-7. The orbit. The drawing moves only as decoration, can be paused, rests when it is out of sight, and stands still when the system asks for less motion, also when that changes later. No drawing suggests activity.

**Agents and development**

8. ORB-8. Agents by topic. Every app has a place for its agents, and Development too. An agent belongs to the topic the owner chose. One without a topic is Unassigned. A topic without an agent reads Not configured. A name never decides.
9. ORB-9. One agent. Its role, what it does now, the app or feature, the last event with its time, the next step, the blocker and who resolves it are shown without opening anything. The run history, inputs, results, messages, provider wanted and used, usage and limits open below. Filters by state and topic, and a search by agent, feature and task.
10. ORB-10. Progress. Each feature shows its outcome, stage, criteria proven out of all, last change, active agent, blocker and who acts next. There is no percentage without a known total.
11. ORB-11. The chain. Opening a feature shows its stages and tasks as they depend on each other, with work side by side, joins and returned work, each with actor, tries, outcome, evidence and next step. What was made from an outdated result is marked. A list in reading order says the same without the drawing.
12. ORB-12. The walkthrough. A made-up feature, Add recipe filters, marked as sample data, can be traced from the agreed plan, through a failed check and its correction, to the review, the owner's decision and an unknown deployment. Proof for the first revision does not count for the second. Its blocker, evidence and next actor are at most two presses from Today.

**Apps**

13. ORB-13. Finance. The balance over 7, 30 and 90 days, with opening, lowest and highest, dates, gaps and source. It can be read by pointer, touch and keyboard. A missing day is a gap and never a guess.
14. ORB-14. Side by side. From an app its agents open in place: beside it from 1150 pixels, as a sheet over it below that. The app keeps its place, its selection and what is typed. Recipes has an agent place that reads Not configured, although no Recipes app exists.
15. ORB-15. Way back. Back, Escape and the keyboard close the topmost thing first and return to where the owner was.

**Everywhere**

16. ORB-16. Signing out or losing access removes everything shown, also from panels, drawings and lists. No private text is in an address.
17. ORB-17. Checked in Chromium at 320, 390, 768, 840, 1024, 1150 and 1440 pixels, dark and light, by keyboard and with less motion. A real iPhone is checked by the owner and is not claimed before.

**Changes to earlier agreements.** PAGE-01 REAL-2 and REAL-6: an installed Atlas also shows Today and Agents, and the phone's bar holds Today, Apps, Development and Agents. Services and Status are behind More, and the state of the computers stays at the top of every section. DESIGN.md: Orbit replaces its first palette, and allows one large heading, a serif accent and one moving drawing, on Today alone.

**Stored data.** One new column, the topic of an agent. Older databases get it empty, and an older Atlas ignores it. No other record changes.

**Rollback target.** Revert the pull requests, newest first. The topic column can stay: nothing older reads it.

Upcoming follow-ups and the cash review follow the attention section before Development and Agents. The Finance action opens the runway and focuses the relevant section. On a failed read, the money card reports the failure beside any last known figures.
