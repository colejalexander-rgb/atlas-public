# Job Search

*Last edited 1 January 2027.*

## What it is for

Find jobs worth applying to, help you decide, prepare each application and keep track until there is an answer. You send every application yourself.

**What good looks like**

- Atlas finds postings itself and misses nothing wanted that the older app found.
- You use it instead of the older app for a normal week, and accept it.

Both come from [milestone 2](../ROADMAP-STATUS.md#milestones), which you approved.

## What works today

- Fetches new postings every 12 hours, from employers' own job sites, remote job boards and Indeed.
- Filters and rates them by your rules, and shows pay, years and skills beside yours.
- Keeps every decision, application, follow-up, interview and offer.
- Helps you apply: the closest resume, your saved answers to copy and a follow-up note.
- Shows what gets answers, and has its settings in one tab.

**Not reliable yet**

- LinkedIn is on trial. It can ask Atlas to slow down, and then nothing comes from it for a day.
- Employers on Workday refuse Atlas. The older app still reads those, so it stays on.

**Built and switched off**

- Drafts for an application, which use the closest resume whose text Atlas has, and the weekly look at where the search is going.
- The Product Owner, an agent that proposes improvements.

[STATUS.md](../../ai/STATUS.md#job-search) has every feature and what it waits for.

## What is next, in order

1. One endless list of jobs, and your limits shown beside it with how many jobs each one hides.
2. Drafts switched on, once you have read what would be sent and said yes.
3. The weekly look switched on, with its own yes.
4. Form filling that stops before Submit, for Greenhouse, Lever and Ashby. It gets built only if the drafts help and at least a third of the jobs you pick use those three.
5. A week beside the older app with nothing wanted missed. Then you decide whether that app goes.

## What you decided

| Date | Decision |
|---|---|
| 31 Dec 2026 | The search limits stay as they are. Show them better, don't suggest new ones |
| 31 Dec 2026 | No more five jobs at a time. It should be an endless scroll |
| 31 Dec 2026 | Atlas prepares everything up to Submit. You review and send every application |
| 31 Dec 2026 | Settings live inside the app, in a tab you can see |
| 30 Dec 2026 | Search LinkedIn and Indeed, as a trial that can be switched off |

**Ruled out:** getting around a site's block or sign-in, and answering sensitive questions for you. Only an answer you saved for exactly that question is used.

## What bothers you

- "the ui and functionality overall is just lacking" (30 Dec). After a round of changes: "looks improved, but not there yet" (31 Dec).
- Five jobs at a time. Item 1 above removes it.
- The limits are hard to see. Item 1 above shows them.

## Open questions

- What would still have to change before you call it "there"?

For the technical side, see [the rules and records](../../ai/apps/jobs.md).
