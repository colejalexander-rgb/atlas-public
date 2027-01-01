# Drafts for an application the owner picks

*Last edited 1 January 2027.*

*State: off. Waits for the owner's yes.*

## JOB-24 v2

31 December 2026. Version 2 adds the loop's step (DRAFT-11), now that [TEAM-03](TEAM-03.md) gives the loop its one connection. The owner accepted a plan by which Atlas prepares everything up to Submit, and chose to have its first two parts built switched off. This is the first. Follows [JOB-09](JOB-09.md), [JOB-14](JOB-14.md), [ADVISE-01](ADVISE-01.md) and [OWNER-01](OWNER-01.md). Refines G2. Owner acceptance is pending.

**Outcome.** For a job the owner picks, Atlas shows changes to the closest resume, an answer to each question of the form and a cover letter, all made from the owner's own facts. Whatever is not in those facts is marked. The owner reads, changes and sends it.

**Starting point.** Code: ea01a5ff9fa0. Atlas knows only word counts of each resume, keeps the owner's answers to copy, and gives a text to an AI without tools for advisors and Product Owners.

**Rules**

- The owner starts every draft by a press. Atlas sends no application, fills in no form and presses nothing.
- The owner's yes stands for one list of what is sent. When that list or its rule changes, sending stops until a new yes.
- The owner's name and contact details, and questions about pay, permission to work, health, origin, service or a record, are never sent. Such a question is filled in only from an answer the owner saved for exactly that question. No draft is made while the name is not filled in, and a street address is taken out only when it is listed under contact details ([SAFE-06](SAFE-06.md)).
- A posting and a form are a stranger's text. The AI has no tools and no web, and its answer is only shown.
- It uses the one connection to Claude that advisors and Product Owners use, with no sign-in of its own.

**Affected files.** New: atlas/job_drafts.py, atlas/job_me.py, atlas/claims.py, their tests, one page part. Changed: atlas/loop.py, atlas/follow.py, atlas/job_apply.py, atlas/fuel.py, atlas/checks.py, atlas/pauses.py, atlas/fake_provider.py, atlas/recovery.py, atlas/app.py, the Job Search page.

**Exclusions.** No form filling, no sending, no reading of email. No fetching of a form's questions yet: the owner pastes them in. The pretend AI only, until the owner's own yes. Claude only for now.

1. DRAFT-1. The owner's facts. Resume texts, further facts, the name and the contact details are kept in Atlas with a revision, and never appear in a log, the audit list or a request record. What another tab saved is not overwritten. Something that looks like a password, token or key is refused. Test: atlas/test_job_drafts.py.
2. DRAFT-2. What is sent. The page shows the exact text before the yes and with every draft. It holds the posting, the lines of one resume and of the facts, the answers the owner allows, and the questions, and nothing else. Contact details, mail addresses, phone numbers and links are taken out of the owner's own texts first. Test: atlas/test_job_drafts.py.
3. DRAFT-3. Sensitive questions. One is never sent, and is filled in only word for word from an answer saved for the same question. An answer to such a question, or one that speaks of such a thing itself, cannot be allowed for sending. Test: atlas/test_job_drafts.py.
4. DRAFT-4. Limits. Three a day, ten a week and one more for the same job to begin with, which the owner can change. The count is taken when a draft is asked for, holds for two requests at once, and one that never left counts nothing. Test: atlas/test_job_drafts.py.
5. DRAFT-5. Allowance. Nothing is asked for or sent unless more than half of the week's allowance is left, or when no reading of the last hour says how much. This holds also when the fuel gauge is off. Test: atlas/test_job_drafts.py.
6. DRAFT-6. Marked claims. Each part names the lines it rests on. A number, a name, a tool, a degree or certificate, and a word that claims more, such as "led", is marked when those lines do not have it. So is "helped with" that was left out, and "a day" where the line says "a week". A part without a source is marked too. A marked part is not ready until the owner changes or confirms it. A changed line stands beside the owner's own, with the new words named. Test: atlas/test_claims.py and test_job_drafts.py.
7. DRAFT-7. A bad answer. One that is not in the agreed form, is too long or looks like it holds a secret changes nothing and is shown as failed. Test: atlas/test_job_drafts.py.
8. DRAFT-8. Stops. Taking back the yes, switching Claude off, a pause and Stop all work each keep a text that has not left from leaving. Nothing is repeated by itself after an unclear end. Test: atlas/test_job_drafts.py.
9. DRAFT-9. Copies. Facts and drafts are in the backup. When Job Search alone is brought back, the facts of the copy take the place of the present ones, also when the copy has none, and the yes and the drafts stay as they are in the live Atlas. In a restored copy drafting is off, the yes is gone and a draft that was under way is not repeated. Test: atlas/test_recovery_tables.py and test_job_drafts.py.
10. DRAFT-10. On the page. Settings and the draft work at 320, 390, 768 and 1440 pixels in both themes, and every draft says whether a real AI wrote it. A part that is not ready cannot be copied. Test: atlas/smoke_jobdraft.py.
11. DRAFT-11. In the loop. A loop that brings questions to Claude also brings a draft that was asked for, before a Product Owner's look, with exactly the text that Atlas keeps and no tool. One that is refused or cut off before it left waits on, counts nothing and keeps no other step from running. An answer that Atlas could not take is kept and brought again, and the draft is not asked for twice. A stop ends it, and an update of Atlas waits for it. A loop with a real program asks only while the allowance gauge lets it. Test: atlas/test_draft_loop.py.

The list of sensitive questions goes by words too, and one in unusual words can be missed. The page shows which questions are sent before the owner asks for a draft.

What the marks cannot do: they compare words, not meaning. A sentence made only of the owner's own words can still say something untrue, and one that helped with a thing may claim another beside it, so the owner reads every part.

**Rollback target.** Switch drafting off, then revert the implementation commits. Facts and drafts stay stored and are ignored.
