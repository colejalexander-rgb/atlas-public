# Job Search

*Last edited 2 January 2027.*

## What it is for

Find jobs worth applying to, help you decide, prepare each application and keep track until there is an answer. You send every application yourself.

**What good looks like**

- Atlas finds postings itself and misses nothing wanted that the older app found.
- You use it for a normal week in place of the older app, and accept it.

Both come from [milestone 2](../ROADMAP-STATUS.md#milestones), which you approved.

## What works today

- Fetches new postings every 12 hours, from employers' own job sites, remote job boards and Indeed.
- Filters and rates them by your rules, and shows pay, years and skills beside yours.
- Lists jobs in one endless list, with your limits beside it and how many jobs each one leaves out.
- Keeps every decision, application, follow-up, interview and offer. Open Saved under Jobs to resume saved and ready roles on either device.
- Helps you apply: the closest resume, your saved answers to copy and a follow-up note.
- Shows what gets answers and what keeps being asked, and has its settings in one tab.
- Suggests titles you do not search for, under **Search rules and results**. Only your Save adds one.
- Keeps your resume facts once, and makes PDF and Word versions from the ones you tick.

**Not reliable yet**

- LinkedIn is on trial. It can ask Atlas to slow down, and then nothing comes from it for a day.
- Employers on Workday refuse Atlas. Many show their jobs at a careers site of their own, which Atlas can read once it is added.

**Built and switched off**

- Drafts for an application, which use the closest resume whose text Atlas has, and the weekly look at where the search is going. No draft is made until your name is filled in, and a street address is taken out only when you list it under contact details.
- The Product Owner, an agent that proposes improvements.

**Waits for you**

- Your own use of the decisions, limits, applying, interviews, results, towns and employer pages, and a week with your own records.
- A first look at the sources and features not yet seen working on your lists: every fetch source, Rippling and iCIMS, a link added from the real sites, the public employer list, and LinkedIn and Indeed.
- A yes to the rating settings, after a look.
- A paid service for Workday employers stays off unless you say yes to paying.

[Drafts](../../ai/specs/JOB-24.md), the [weekly look](../../ai/specs/JOB-25.md) and the [paid service](../../ai/specs/JOB-28.md) say at their top what they wait for.

## What is next, in order

1. Drafts switched on, once you have read what would be sent and said yes.
2. The weekly look switched on, with its own yes.
3. Form filling that stops before Submit, for Greenhouse, Lever and Ashby. It gets built only if the drafts help and at least a third of the jobs you pick use those three.
4. A week on Atlas alone with nothing wanted missed. The older app is switched off and kept only as the way back.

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

- It takes about a second or more to open ([issue 236](https://github.com/colejalexander-rgb/atlas-public/issues/236)).
- "the ui and functionality overall is just lacking" (30 Dec). After a round of changes: "looks improved, but not there yet" (31 Dec).

## Open questions

- What would still have to change before you call it "there"?

## For whoever builds it

**Which file does what**

- `atlas/job_store.py` holds the job tables and says which copy of a posting counts and whether it is still open.
- `atlas/job_list.py` gives each posting its status, shown rating, pay and reasons. It only reads.
- `atlas/job_search.py` answers what the page reads, with sorting, filtering and settings.
- `atlas/job_decisions.py` stores what the owner changes, and undo. `atlas/job_day.py` works out today's work.
- `atlas/job_fetch.py` runs a fetch and rates what it keeps, without AI. It asks `atlas/job_sources.py`, `atlas/job_sites.py`, `atlas/job_careers.py`, `atlas/job_service.py` and `atlas/word_search.py`.
- `atlas/job_apply.py` gathers what applying needs, `atlas/job_drafts.py` writes drafts and `atlas/claims.py` marks unsupported words.
- `atlas/job_copy.py` and `atlas/job_search_import.py` move the older app's records.
- `atlas/page/script/200-jobsearch.js` draws the screen, and the other files from 201 to 212 with job in the name add its parts. `atlas/job_record.py` keeps the master record and resume versions.
- `atlas/test_job_search.py` holds the main tests. Most job modules have their own test file.

**What must stay true**

- Only the owner's sign-in reads or writes job records. A worker gets only the text of what it was asked for: a draft, or what the switched-off Product Owner and weekly look are sent, as `atlas/packs.py` lists it.
- What the owner changed in Atlas wins over an import. The older app's version is kept beside it.
- Atlas never applies or sends anything to an employer.
- Fetching is off unless switched on. Source hosts are fixed or named by the owner, and a refusal is respected. Redirects are followed only for PeopleSoft and for LinkedIn's second address of a posting, on the same host.
- The owner starts every draft. The contact details the owner lists are taken out of what goes to an AI, and an answer is stored whole or not at all.
- What a posting says was written by a stranger and goes onto the page as text only.
- Employers and searches are the owner's own list, kept in the database, never in the repository.

For the technical side, see [the postings and ratings](../../ai/apps/jobs.md) and [the page and records](../../ai/apps/jobs-screen.md).
