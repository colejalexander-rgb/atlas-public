# Roles worth adding, and gaps that keep coming back

*Last edited 2 January 2027.*

*State: built. Waits for the owner's look.*

## JOB-33 v1

2 January 2027. Issue 233 section 3, batch J5 of issue 242, the sprint the owner queued. Large: what a fetch keeps of a dropped posting changes.

**Outcome.** The job page suggests titles the owner does not search for, with the reasons. Results say what keeps being asked and how each kind of work and source did.

**Starting point.** Code: ede112eb. Of a title that is not looked for only a number is kept. Results (JOB-19) count answers without saying which were a no or still waiting, and name no example of a gap.

**Reuse.** The gate and rating rules (JOB-03, JOB-30), the fetch's own text, the master record (JOB-31), Results (JOB-19) and the limits form (JOB-13). No new package, table, source or request outside.

**Affected files.** atlas/job_roles.py (new), job_fetch.py, job_results.py, app.py, their page scripts and tests.

**Exclusions.** What is fetched, picked, rated and dropped stays. No setting changes without the owner's Save. No AI. The fit of a title is judged only from text the site's list already gave.

**What makes a suggestion.** A title that no searched phrase, general word or leave-out rule covers, whose text names at least 3 listed skills that a resume has, and that the other rules and the rating would not turn away. One title needs 2 different postings.

1. ROLE-1. With made-up postings, such a title in 2 postings is suggested once with its count, examples and skills. One posting, the same posting twice or 2 skills suggest nothing.
2. ROLE-2. Not suggested: a general title, a leave-out word, a license, a far town, pay under the floor, experience the owner said they lack, work they refused as not wanted, a closed posting.
3. ROLE-3. Each skill shows the checked record line that says it, or says that none does. What the postings ask and the resumes lack is listed apart.
4. ROLE-4. A press puts the title into the limits form, unsaved. Settings change only on Save, Undo takes it back, and a saved title is no longer suggested.
5. ROLE-5. A dropped posting that does not qualify keeps nothing new. No request is added and the same postings are added as before.
6. ROLE-6. Results count for each line: sent, answered, said no, still waiting, and from when. Under 8 sent, a line says it is too few to compare.
7. ROLE-7. A skill or kind of experience that 3 different good postings ask and no resume shows is listed with up to 3 of them. Under 3 good postings, results say there is too little to tell.
8. ROLE-8. Only the owner reads. Phone and desktop in both themes, no sideways scroll, a failed read says so and keeps what was shown.

**Rollback target.** Revert the merge commit. Kept suggestions are dropped postings' notes and go after 7 days.
