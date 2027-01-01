# Add a job yourself

*Last edited 31 December 2026.*

*State: installed. Waits for a first link read from the real sites.*

## JOB-16 v1

31 December 2026. Of the third part of the plan for Job Search, which the owner accepted on 30 December 2026. Follows [JOB-07](JOB-07.md), [JOB-09](JOB-09.md), [JOB-12](JOB-12.md) and [JOB-14](JOB-14.md). Refines G2 and CONTINUITY-01. Owner acceptance is pending.

**Outcome.** The owner adds a job that Atlas did not find, by its link or by typing it, and goes straight on to applying for it, with the same rating, steps and follow-up as any other job.

**Starting point.** Code: addd8b2. Only a fetch or a copy of the older app can bring a posting. Three job sites (Greenhouse, Lever and Ashby) give every posting of an employer in one public answer, which the fetch already reads.

**Affected files.** New: atlas/job_add.py, atlas/test_job_add.py, atlas/smoke_jobadd.py, one page script. Changed: atlas/app.py, rating one posting alone in atlas/job_fetch.py and leaving added ones out of its comparison, atlas/recovery.py, the pages of JOB-12, the guides.

**Exclusions.** No reading of any other site, LinkedIn and Indeed among them. No AI. No new switch: a link is read only where the owner has switched fetching on. A closed job that is listed again is a spec of its own.

1. ADD-1. By its link. A link to a job at Greenhouse, Lever or Ashby fills in the title, the employer, the place, whether it is remote, the pay and the text, for the owner to check. Another link replaces what the one before it filled in, and never what the owner typed. Atlas asks only the fixed address of that site, never the link itself, once for each press and one at a time. While fetching is off nothing is asked, and the page says so.
2. ADD-2. By typing. For any other link, or none, the owner types the title and the employer, and may add the place, whether it is remote, the pay and the text of the posting.
3. ADD-3. A job that Atlas holds already is opened and not added again: by its ID at the site, by its link with the same title, or by its title, employer and place while it is listed. Nothing about it changes, and what was typed stays.
4. ADD-4. The new job is saved as Saved by the owner, with a history and Undo like any decision, and rated at once by the rules of JOB-09. The rules never drop it: what they hold against it is shown. It is none of the day's decisions. An import and a later fetch keep it and its decision.
5. ADD-5. Where the link says which posting it is at one of the three sites, a later fetch of that employer knows it as the same posting and says when it is gone.
6. ADD-6. A press whose answer is lost counts once. What was typed stays until it is saved, the owner empties the form or signs out. A link that is not https, holds a sign-in or looks like it holds a key is refused.
7. ADD-7. Only the owner's sign-in adds or reads. No log or request record holds what was typed. A job the owner added counts in the comparison with the older app (JOB-08) only once a fetch has found it too. Backups and the recovery of Job Search alone hold them.
8. ADD-8. What a posting says goes in as text. At 320, 390, 768 and 1440 pixels in both themes nothing scrolls sideways, every control has a label and is at least 44 pixels high.

**Checks.** atlas/test_job_add.py for ADD-1 to 7, with pretend sites. atlas/smoke_jobadd.py for ADD-1 to 3, 6 and 8 and pictures at each width. All with made-up records.

**Rollback target.** Revert the implementation commit. Jobs added here stay as ordinary postings. The new table stays unread.
