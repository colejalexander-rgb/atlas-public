# A rating by rules for postings Atlas finds itself

*Last edited 31 December 2026.*

*State: installed. Waits for the owner's yes to the rating settings, after a trial on a copy of them.*

## JOB-09 v1

30 December 2026. Follows [JOB-03](JOB-03.md) and [JOB-07](JOB-07.md), which left the rating for later. From the plan to finish Atlas, which the owner approved on 30 December 2026: the older Job Search app is the first to be replaced. Refines CONTINUITY-01. Owner acceptance is pending.

**Outcome.** A posting that only Atlas found shows a rating with reasons for and against, made by the same rules as the older app's rating without AI, and takes its place in the list.

**Starting point.** Code: 71539da905be. Atlas keeps or drops a posting by the older app's rules and gives no rating. Copied postings carry the older app's rating, so one that only Atlas found stands last when the best come first.

**Affected files.** jobs/rating.py, jobs/rating-cases.json, jobs/test_rating.py, jobs/posting.py, jobs/example_settings.json, jobs/README.md, their copies in atlas/adapters/jobsearch, process/copies.py, atlas/job_fetch.py, atlas/job_search.py, atlas/job_search_import.py.

**Exclusions.** No AI, no new source, no outside request, no change to what is kept or dropped, no rating of local jobs, no change to a decision. The older app is not touched. Its private words and lists are never in Git.

1. RATE-1. The same answers. For every made-up posting in jobs/rating-cases.json, recorded from the older app's own code with the example settings, Atlas gives the same score, verdict, reasons and order.
2. RATE-2. Only settings know the owner. Words, weights and preferences are one part of the settings. Without that part nothing is rated, the page says why, and settings saved before stay valid.
3. RATE-3. In the list. A newly fetched posting has its rating at once. Those fetched before get one once. "Best rating first" puts them among the others, and each says that it was rated by rules.
4. RATE-4. The copy wins. When the older app brings the same posting, its rating is shown. A later fetch does not change it.
5. RATE-5. Only from what is given. The rating depends on the posting, the settings and the given time. It opens no file or connection, and hostile or very long text cannot hold it up.

**Rollback target.** Revert the implementation commit. Ratings already stored stay and do no harm.

## JOB-09 v2

30 December 2026. The older app's rules were read, and what its own code answers was recorded for 47 made-up postings. This showed that a rating also depends on how rare each word is among all postings, on what the owner's resumes say and on the owner's answers "Needs experience I don't have". Nothing of version 1 was built, and this version takes its place. Outcome, starting point and exclusions are those of version 1.

**Affected files.** Those of version 1, and atlas/job_records.py, atlas/index.html, atlas/smoke_jobfetch.py, atlas/smoke_jobsearch.py and the tests of the files named.

1. RATE-1. The same answers. For every made-up posting in jobs/rating-cases.json, recorded from the older app's own code with the example settings, Atlas gives the same five parts, verdict, reasons, gaps, keyword score and rank. There, how rare a word is was counted over exactly those postings.
2. RATE-2. Only settings know the owner. What the rules have to know about the owner is one optional part of the private settings, which the owner's computer writes and the importer checks and saves. Settings saved before stay valid. Without that part, or when a saved one no longer fits, nothing is rated and the page says why, and fetching, keeping and dropping go on as before.
3. RATE-3. In the list. A posting has its rating by the end of the run that brought it. Those fetched before get one in the next run. After a change of the settings or of an answer "Needs experience I don't have", the next run rates Atlas's own postings again. "Best rating first" puts them among the others, and each says that Atlas rated it by the older app's rules.
4. RATE-4. The copy wins. When the older app brings the same posting, its rating is shown. A later fetch does not change it.
5. RATE-5. Only from what is given. The rating depends on the posting, the settings, those answers, the word counts and the given time. It opens no file or connection, and hostile or very long text cannot hold it up.
6. RATE-6. No resume in Atlas. Atlas keeps at most which words a resume has and how often, never its text. A command makes these counts on the owner's computer. It leaves out links, addresses with @ and every word the owner names. Without the counts, closeness to a resume, experience gaps and missing skills are left out of the rating, and the posting says so.
7. RATE-7. The difference is known. A command rates the copied postings by the same rules beside the rating by rules that came with them. It prints only counts: how many have the same verdict, and how far each of the five parts is apart. It saves nothing.

**Different from the older app, on purpose.** The older app counts how rare a word is over every posting it read. Atlas counts over the postings it holds, which are those that were kept. RATE-7 shows what that changes on the owner's records.

**Rollback target.** As version 1.

## JOB-09 v3

31 December 2026. RATE-7 ran on the owner's records after version 2 was installed. Of the postings that the older app calls "apply", Atlas called only about half "apply". The cause was measured there too: the older app counts how rare a word is over every active posting it knows, many more than Atlas holds. Among the kept ones the words of the owner's trade are common, so they weigh less and every posting looks less close to a resume. With the older app's counts, nine of ten stay "apply". This version adds those counts to the private settings. All else of version 2 holds, and its paragraph "Different from the older app, on purpose" now describes only settings without them.

**Affected files.** jobs/rating.py and its copy in atlas/adapters/jobsearch, atlas/job_fetch.py, atlas/job_search_import.py, jobs/README.md and the tests of these.

**Exclusions.** No change to a rule, a weight or a limit of the rating. No new table, route or outside request. No counts of real postings in Git.

8. RATE-8. As rare as in the older app. The rating part may hold in how many postings of the older app each word stands, and of how many. With it, Atlas and RATE-7 weigh words by it and not by the postings Atlas holds. Without it, all is as in version 2. One that does not fit is refused with the reason, as the rest of the part is.
9. RATE-9. Made on the owner's computer. A command counts the words in a finished copy of the older app, over every active posting that repeats no other, and writes them into the private settings file, in one step or not at all. It keeps the 20,000 words that stand in the most postings, and one figure for all others, so that the settings stay small enough to save. It prints only how many postings and words it counted.
10. RATE-10. The older app's limits fit. The two limits of the rating's tiers may have a fraction.

**Checks.** jobs/test_rating.py, atlas/test_job_search_import.py and atlas/test_job_rating.py. Before an update of the installed Atlas, RATE-7 runs on the owner's computer with the new counts, and at least 85 of 100 "apply" verdicts have to stay.

**Rollback target.** Revert the implementation commit, then save the settings without the counts and with whole numbers in the tiers: an earlier version refuses a rating part that has either, and rates nothing until then.

## JOB-09 v4

31 December 2026. RATE-7 ran again on the owner's computer with the counts of version 3. Of 100 "apply" verdicts 95 stay. But of 100 "maybe" verdicts two become "apply", and skill fit is 1.9 points too high on average. The cause was measured there: the words that RATE-6 leaves out of a resume, such as names and places. They are rare, so they weigh much, and without them every posting looks closer to the resume. With whole resumes the average is 0.1 points apart, but those words must not be in Atlas. This version adds one number for each resume in their place. All else of version 3 holds.

**Affected files.** As version 3.

**Exclusions.** As version 3. No word that was left out, and no count of one, is kept, shown or printed.

11. RATE-11. As close as with the whole resume. The rating part may hold for each resume what share of its squared length the words left out hold, from 0 to less than 1. With it, a posting that has none of those words is as close to the resume as with the whole one. Without it, all is as in version 3. One that does not fit is refused with the reason.
12. RATE-12. Made with the word counts. The command of RATE-6 writes the share beside the counts of a resume, with three decimals, when the settings file has the counts of RATE-9. When it has not, it says so and leaves no older share of that resume behind.

**Checks.** As version 3. In RATE-7 before the update, at least 85 of 100 "apply" verdicts have to stay, and at most 1 of 100 "maybe" may become "apply".

**Rollback target.** Revert the implementation commit of this version, then save the settings without the shares: version 3 refuses them, and rates nothing until then. It keeps the counts of RATE-9. For a version before 3, its own paragraph holds as well.
