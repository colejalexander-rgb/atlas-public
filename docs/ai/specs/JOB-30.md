# How each score is calculated

*Last edited 1 January 2027.*

*State: development. Waits for the independent review and the update.*

## JOB-30 v1

1 January 2027. The owner asked to see how each score is calculated, on the card. Follows [JOB-09](JOB-09.md), [JOB-22](JOB-22.md) and [JOB-27](JOB-27.md). Refines G2.

**Outcome.** Pressing the score ring of the open job shows each part of the score, its weight, the points it adds and why in plain words, then everything taken off, and the total.

**Starting point.** Code: 5a0af7a. The card shows the number, and under it a few reasons that do not add up to it.

**Affected files.** New: atlas/job_score.py, atlas/test_job_score.py, atlas/smoke_jobscore.py, one page script. Changed: apps/jobs/rating.py and local.py with their copies and tests, atlas/app.py, the pages of Today and All jobs, their style, the guides.

**Exclusions.** No score, verdict, rank, setting or rule is changed. Nothing is stored. No new table, source, outside request or AI. The page of settings that says how scores work comes later.

1. SCORE-1. The ring of the open job is a button, on Today and in All jobs. It opens and closes the sum under the job, with the keyboard too.
2. SCORE-2. For a job rated by rules: each part with its score out of 100, its weight, the points it adds and why. Then each thing taken off on its own line: a stretch in years, pay under the target, the multiplier of "skip". The lines add up to the total. A local job has its own parts.
3. SCORE-3. The sum is worked out when it is asked for, from what is held and today's settings and answers. When its total differs from the saved score the card says so and gives both.
4. SCORE-4. Of a rating by the older app's AI the card says that the AI made it, shows the parts that were saved, and gives no reason of its own.
5. SCORE-5. Only the owner's sign-in reads this, and reading changes nothing. What a posting or a setting says goes in as text. At 390 and 1440 pixels in both themes nothing scrolls sideways.

**Checks.** atlas/test_job_score.py, apps/jobs/test_rating.py and test_local.py over every recorded case, atlas/smoke_jobscore.py with pictures. All with made-up records.

**Rollback target.** Code alone. Older code shows the score as before.
