# Where Atlas looks for jobs can be changed on the page

*Last edited 31 December 2026.*

*State: installed. Waits for the owner's own use.*

## JOB-20 v1

31 December 2026. The first half of the fifth part of the plan for Job Search, which the owner accepted on 30 December 2026. The other half, picking employers from a public list, gets a spec of its own. Follows [JOB-07](JOB-07.md), [JOB-10](JOB-10.md), [JOB-11](JOB-11.md), [JOB-13](JOB-13.md) and [JOB-16](JOB-16.md). Refines G2 and CONTINUITY-01. Owner acceptance is pending.

**Outcome.** On one page the owner sees every employer and search that Atlas reads and how its last reading went, adds an employer by the link of its jobs page, pauses or takes one away, and changes the words that LinkedIn, Indeed and Himalayas are asked. Until now this took a file and a command on the PC.

**Starting point.** Code: bec1b9a. The lists are saved whole, as one text, with a revision. The page only counts the employers and names the sites Atlas cannot read.

**Affected files.** New: atlas/job_places.py, atlas/test_job_places.py, atlas/smoke_jobplaces.py, one page script and one style. Changed: atlas/app.py (one more module), the page of JOB-12, the guides.

**Exclusions.** No new table, permission, source or AI. Fetching and the search of LinkedIn and Indeed keep their switches on the PC, which this page names and cannot change. Not on the page: how many results a search asks for and how old they may be, the groups of Jobicy, Remotive and We Work Remotely, and a site with an address of the owner's own (the peoplesoft reader). They stay in the lists as they are. The page opens from Job Search, which shows its views once Atlas holds a posting.

1. PLACE-1. The page lists each employer with the site it hires through, whether it is read, and how the last fetch went: how many postings it listed, or why it gave none. An employer that Atlas cannot read says so. Below them stand the searches of LinkedIn and Indeed, each with its words and place, the words for Himalayas, and the groups of the other remote boards.
2. PLACE-2. A change touches only what was pressed. Every other employer, search and setting stays as it was, to the letter and in its order, also one that a check of today would refuse.
3. PLACE-3. An employer is added by the public link of its jobs page or of one job there, where that names the employer (at Paylocity it does not), at Greenhouse, Lever, Ashby, SmartRecruiters, Workable, Workday, iCIMS, UKG, Oracle, ADP, Paylocity, Rippling, NEOGOV and Taleo. The link is never asked for itself. It only says which board of a known site is meant. Any other link is refused in plain words, and so is one that seems to hold a sign-in or a key.
4. PLACE-4. Before it is added, Atlas reads that board once and says how many postings it lists, with a name for the employer that the owner can change. This happens only while fetching is switched on and no fetch is running, and none begins meanwhile, within the limits of a fetch, and never at a site that asked to be left alone. Nothing is stored, except that a site asked to be left alone. When the board cannot be read the page says why, and the owner can add the employer all the same.
5. PLACE-5. An employer whose board is on the list already is not added twice, and the page names it. Two employers at one site need two names, as the names tell them apart in what a fetch reports.
6. PLACE-6. For a Workday employer the owner can give words to search for, as Workday is read only in part. For any employer the owner can give a town and state, for a site that names no state.
7. PLACE-7. A paused employer keeps its place in the list and can be switched on again. Pausing or taking away removes no posting and no decision. The page says that postings found there stay listed as they were last seen.
8. PLACE-8. A search of LinkedIn and Indeed has words, and is either for remote work or near a place within a number of miles. A search is added or taken away. The last search of a kind stays, as an empty list is not a search. The page says when that search is switched off on the PC.
9. PLACE-9. What was changed can be undone while the page is open, the newest first. The first entry of a list cannot, and it ends what can be undone. A second press at the same spot takes nothing else away. When the lists changed elsewhere in the meantime nothing is overwritten, what was typed stays, and the page shows what Atlas holds. A press whose answer is lost counts once.
10. PLACE-10. Changes count from the next fetch. That fetch judges every posting again, as after every change of the lists (JOB-07). The page says so.
11. PLACE-11. Only the owner's sign-in reads or changes this. No address of Atlas, log, request record or browser storage holds an employer, a link or a word.
12. PLACE-12. At 320, 390, 768 and 1440 pixels in both themes nothing scrolls sideways, every control has a label and is at least 44 pixels high, and what is being typed is not lost when the page reads again.

**Checks.** atlas/test_job_places.py for PLACE-1 to 9 and 11, with pretend sites. atlas/smoke_jobplaces.py for PLACE-1, 4 and 7 to 12 and pictures at each width. All with made-up employers.

**Rollback target.** Revert the implementation commit. The lists keep the shape they have, so what was changed stays and still fits.
