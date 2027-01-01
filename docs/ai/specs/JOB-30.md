# A score that means the chance of being hired, and how it is calculated

*Last edited 1 January 2027.*

*State: development. Waits for the independent review and the update.*

## JOB-30 v4

1 January 2027. The owner asked to see how each score is calculated, and then that the score says only how likely the employer is to hire, with the kind of role chosen by a filter. Follows [JOB-09](JOB-09.md), [JOB-22](JOB-22.md) and [JOB-27](JOB-27.md). Takes the place of JOB-09's verdict and rank. Refines G2. v3 adds two things: many top jobs came out exactly equal on real records, and the owner asked for a filter by industry. v4 closes what an independent review of v3 found and shows the older app's AI notes again.

**Outcome.** The main score is the chance of being hired and nothing else. Pay, growth, hours and place are facts beside it, to sort and read by. Pressing the score ring shows the sum.

**Starting point.** Code: 5a0af7a. The score mixes pay, growth, hours and place with the chance, and the card does not say how.

**Affected files.** New: atlas/job_score.py, apps/jobs/compare_order.py, atlas/test_job_score.py, atlas/smoke_jobscore.py, atlas/job_industry.py, one page script. Changed: the rating rules and their copies, atlas/job_fetch.py, atlas/job_copy.py, atlas/job_list.py, atlas/job_day.py, atlas/job_search.py, the pages of Today and All jobs, their tests, the guides.

**Exclusions.** What is kept or dropped is as before. No setting, limit or switch is changed. The score of a local job is unchanged. No new table, column, source, outside request or AI. The industry is not stored and the owner cannot yet correct it for an employer. The page of settings that says how scores work comes later.

1. SCORE-1. The main score has two parts: what they ask for (years, degree, certificates, gaps), weight 55, and similar work and skills, weight 45. The cut for a stretch in years stays, and so does the multiplier of a long shot. Pay, growth, steadiness, a front-line title and place change neither the score nor the verdict. They are still worked out and shown as facts. The sets of weights in the settings are no longer used.
2. SCORE-2. The verdicts read "Strong chance", "Possible" and "Long shot". Pay and a front-line title do not decide them. By best chance, Today and All jobs order alike: long shots stand after the others, then by score, local jobs after those, and jobs that were dropped or have no rating last. The cut of a long shot calls it by that name. A local job's score reads "Local fit".
3. SCORE-3. Stored scores are rated again once after the update and after each copy of the older app, without a fetch. A job that the older app's AI or rules rated is rated by the same rules where its text is saved, and else says that its score is old. A copy that says nothing new does not undo this. A copy that changes a posting's title or text has it rated again. Where the settings allow no rating, it is done once they do. A posting that cannot be rated is not tried again every minute, and no failure here stops the fetch.
4. SCORE-4. The ring of the open job is a button, on Today and in All jobs, by keyboard too. It shows each part with its score, weight, points and why, then each cut, and a total that the lines add up to. A local job has its own parts. Where the total differs from the saved score the card gives both. Of an old score only the saved parts are shown, with no reason made up.
5. SCORE-5. Today and All jobs sort by best chance, pay, drive or newest, and filter by type of role: the title families, the local kinds and the rest. Every row shows pay and drive in the same place. The count on the Today tab does not follow these filters.
6. SCORE-6. Only the owner's sign-in reads this, and reading changes nothing. No address holds the name of a type of role. What a posting or a setting says goes in as text. At 390 and 1440 pixels in both themes nothing scrolls sideways.
7. SCORE-7. A closer match of the resume and the posting always gives a higher part for similar work. That part is not rounded, and above 85 it rises ever more slowly towards 95, which it does not reach. The rank is kept to two decimals and the lines still add up to it. Equal scores stand newest first. Scores that were already rated again are rated once more. The older app's sums are unchanged.
8. SCORE-8. Today and All jobs filter by industry, beside the type of role: Health care, Insurance, Banking and lending, Software and IT, Government, Education, Manufacturing, Retail, Construction and property, Nonprofit, Transport and logistics, and Unknown. It is a guess by fixed words, made when read, from the employer's name and else from the posting's text, where that is clear. The open job says that it is a guess. No network and no AI is used.
9. SCORE-9. The open job shows what the older app's AI had saved as gaps and reasons against, under "Noted earlier by the older app's AI, not counted in the score". Lines about pay are left out. Where that app's rating still shows as it was, they are not shown twice.

**Checks.** atlas/test_job_score.py, apps/jobs/test_rating.py (the recorded cases are still compared with the older app's own sums, which compare_order.py and --compare-ratings ask for) and test_local.py, atlas/smoke_jobscore.py with pictures. All with made-up records.

**Rollback target.** Put the backup from before the update back together with the older code. Older code keeps the new scores of copied jobs, and refuses the next copy of the older app unless it is brought with `--update`, as its ratings then differ from what Atlas holds.
