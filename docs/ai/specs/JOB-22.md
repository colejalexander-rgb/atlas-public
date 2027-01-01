# A second list, of local jobs

*Last edited 31 December 2026.*

*State: off. Waits for the owner's yes to add the local part to the private settings, and one fetch.*

## JOB-22 v1

31 December 2026. The last part of the fifth step of the plan for Job Search, which the owner accepted on 30 December 2026. Follows [JOB-07](JOB-07.md), [JOB-09](JOB-09.md) and [JOB-12](JOB-12.md). Refines G2 and CONTINUITY-01. Owner acceptance is pending.

**Outcome.** Jobs near home that would bring in money soon, but are not the owner's own kind of work, are found by Atlas itself and stand on a list of their own, with an hourly floor of their own. The older app did this, and it is the last list of that app that Atlas does not make.

**Starting point.** Code: c307ee5. Atlas shows the local jobs that a copy of the older app brings (JOB-05). Its own fetch drops every posting that the main rules do not keep, and counts such a job as missed because "only its list of local jobs" has it (JOB-08).

**Affected files.** New: jobs/local.py with its copy in atlas/adapters/jobsearch, jobs/local-cases.json, jobs/test_local.py, atlas/test_job_local.py. Changed: jobs/posting.py, jobs/example_settings.json, jobs/README.md, process/copies.py, atlas/job_fetch.py, atlas/job_copy.py, atlas/job_day.py, atlas/job_list.py, atlas/word_search.py, atlas/job_search.py, atlas/job_search_import.py, the filter of the list on the page, the guides.

**Exclusions.** No AI, no new source or outside request but the full text of a posting that a site's list leaves out, no new table, no permission. The main rules and their ratings do not change. The numbers of the local list are changed in the settings on the owner's computer, not on the page. No real title list, employer or town of the owner's is in Git.

1. NEAR-1. The same answers. For every made-up posting in jobs/local-cases.json, recorded from the older app's own code with the made-up settings, Atlas keeps or drops it alike and gives the same kind, hourly pay, remarks, signs and score. One thing is not carried over: a site's own field for the kind of employment, which Atlas's readers do not keep. Only the title and the text say that a job is part-time.
2. NEAR-2. Only settings know the owner. The words, the hourly pay, the drive and the weights are one optional part of the private settings, "local". Settings saved before stay valid. Without that part, or when it does not fit, no local list is made, the page says why when it does not fit, and all else goes on as before. A part that does not fit is refused when settings are saved.
3. NEAR-3. Beside the main list. A posting that the main rules keep is never on the local list, and when a job is held only as a local one, a posting of it that the main rules keep is stored and shown in its place. One that they drop is kept as a local job when its title is of a local kind that is switched on, it is not remote, its town is on the list of drives within the local limit and the main one, and its pay is not known to be below the hourly floor. The older app's rules for age, excluded words and excluded employers hold too.
4. NEAR-4. The main list goes first. Where a site gives a posting's full text only when asked, those for the main list are asked for before those for local jobs, within the same limits as before. A local job that cannot be read in full costs the source nothing it gave: after three such, or at a limit, the others wait. Among the day's picks a local job stands behind every job of the main list. The picks keep to the owner's limits (JOB-13) for local jobs too, so one that is known to pay less than the main lowest pay is on the local list and not among the picks.
5. NEAR-5. Shown. A local job says "local jobs" beside its rating, as those of the older app do, and that Atlas rated it when a fetch found it. The list can be narrowed to local jobs.
6. NEAR-6. Rated again after a change. After the settings change, the next run rates Atlas's own local jobs again. One that would now be dropped keeps its last rating.
7. NEAR-7. The copy wins. When the older app brings the same posting, what that app says of it counts, also when it says that the posting is not a local job.
8. NEAR-8. The comparison is fair. With a "local" part a local job that only the older app found is counted as missed for its true reason, and no longer because Atlas has no such list. One last seen before Atlas first looked with that part still counts as before.
9. NEAR-9. Taken from the older app. One command on the owner's computer reads the older app's profile files, in the order given, a later one over an earlier one, and writes their part for local jobs into the private settings file, in one step or not at all. It sends nothing and prints only counts, or the one entry that does not fit.
10. NEAR-10. Only from what is given. The rules open no file or connection and use no clock but the given time, and hostile or very long text cannot hold them up.

**Checks.** jobs/test_local.py for NEAR-1, 2 and 10. atlas/test_job_local.py for NEAR-2 to 9. atlas/smoke_jobsearch.py for NEAR-5. All with made-up postings.

**Rollback target.** Revert the implementation commit and save the settings without the "local" part. Local jobs already stored stay, as those of a copy do.
