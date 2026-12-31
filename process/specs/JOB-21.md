# Employers can be picked from a public list

*Last edited 31 December 2026.*

*State: installed. Waits for the public list, fetched once by the installed copy.*

## JOB-21 v1

31 December 2026. The second half of the fifth part of the plan for Job Search, which the owner accepted on 30 December 2026. Follows [JOB-20](JOB-20.md). Refines G2 and CONTINUITY-01. Owner acceptance is pending.

**Outcome.** The owner types a part of an employer's name, sees which of about 36,000 employers have it and picks one. The link of its jobs page is then filled in and looked up as in JOB-20, so nobody has to search for that page first.

**Starting point.** Code: 3a516cb. An employer is added by the link of its jobs page only. The employer registry of [career-ops](https://github.com/career-ops-hq/career-ops) lists employers with those links, under CC BY 4.0, which asks for its name to be shown.

**Affected files.** New: atlas/job_known.py, atlas/test_job_known.py. Changed: atlas/app.py (one more module), the page of JOB-20 with its browser check, the guides.

**Exclusions.** The list is not in this repository, because it names real employers, and none of them may point at the owner's. No fetch by itself, no reading of any employer before the owner looks it up, no table, permission or AI, and nothing is sent to the project. Employers at sites that Atlas cannot read are left out.

1. KNOWN-1. Atlas gets the list only when the owner presses for it, and only while fetching is switched on. It is one download of about 35 MB from a fixed address at GitHub, without a redirect, a sign-in or anything about the owner. The page says so before the press.
2. KNOWN-2. Of that download only the files of the sites Atlas reads are looked at, as they pass. Nothing of it is run or written to disk but the names and links that Atlas keeps. A download that is too large, takes too long, is cut off, or holds few employers or fewer than half of those held, changes nothing, and the list from before stays.
3. KNOWN-3. A row is kept when its link names an employer as in PLACE-3 and it is not marked as retired. The link that is kept is written by Atlas from what it recognized.
4. KNOWN-4. The list is one file beside the database. It is not part of a backup or of the owner's records, as it can be got again. Without it, or with a damaged one, the page offers to get it.
5. KNOWN-5. A search finds the employers whose name holds every word that was typed, whatever the capitals. Names that start with what was typed come first, then shorter ones. At most 30 are shown, and the page says how many there are. Each shows its site, and one whose jobs are on the owner's list already says so.
6. KNOWN-6. Picking one fills in the link and the name and looks it up as PLACE-4 says. It is added only when the owner presses for it.
7. KNOWN-7. The page names the project and the license, and links to both. It says on which day the list was got.
8. KNOWN-8. Only the owner's sign-in gets or searches the list. No address, log, request record or browser storage holds what was searched for.
9. KNOWN-9. The page keeps to PLACE-12.

**Checks.** atlas/test_job_known.py for KNOWN-1 to 5 and 8, with a pretend download. atlas/smoke_jobplaces.py for KNOWN-5 to 9. All with made-up employers.

**Rollback target.** Revert the implementation commit. The file with the list can be deleted, and employers that were picked stay on the owner's list.
