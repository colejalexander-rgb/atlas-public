# The Job Search screen

*Last edited 31 December 2026.*

*State: installed.*

## JOB-05 v2

30 December 2026. Part of CONTINUITY-01, for roadmap G2. The owner asked on 30 December 2026 to see their own records in Atlas, even old ones. Owner acceptance is pending. Version 2, of the same day, also links an http address, because a posting's address is kept as it was given, and names two more tests that need the made-up page.

**Outcome.** Under Apps > Job Search the owner finds and reads the postings brought over from the older app, with the saved rating, the reason and what they decided about each. It is for reading only.

**Starting point.** Code: 4503964. JOB-04 keeps the records. The page shows made-up postings. In a real copy there are many more postings, and most have a rating by the older app's rules.

**Affected files.** atlas/index.html, atlas/job_search.py, atlas/test_job_search.py, atlas/test_page.py, atlas/render.cjs, atlas/smoke_jobsearch.py, atlas/smoke_browser.py, atlas/smoke_states.py, atlas/smoke_followups.py, verify.py.

**Exclusions.** No change to a decision, no fetching, no new rating, no AI, no schedule, no new sign-in or scope. The older app keeps running. Finance stays as it is.

1. LIST-1. Each posting shows its title, employer, place, pay, rating with a reason, the date it was found and the owner's own status. The list starts with the best rating and can start with the newest. Search looks in title, employer and place. A filter picks one status and gives the count of each. An unknown value is called unknown.
2. LIST-2. A posting opens to its text, the reasons for and against, the owner's notes and answers, and a link to the original. The link is offered only for an http or https address without a name or password in it, names the site it goes to, opens apart from Atlas and tells that site nothing about Atlas. Any other address is shown as text. A posting whose text is missing says so.
3. LIST-3. The page always says that this is a copy that does not update by itself, with the date of the copy and the date the newest posting was found. It never says that a posting is open. It says when it was last seen listed and that it may be gone. A rating carries its date and who made it, the older app's rules or its AI.
4. LIST-4. What a posting says is shown as text and never run. Example: a title of `<img src=x onerror=...>` shows those characters.
5. LIST-5. Only the owner's sign-in sees the records. Another sign-in sees the made-up page, marked as such. What is searched for and what is found reach no log, audit text, address bar or browser storage. Signing out removes them from the page.
6. LIST-6. The list comes 25 at a time. When Atlas does not answer, the page says so and keeps what it showed and what was typed.
7. LIST-7. At 320, 390, 768 and 1440 pixels in both themes nothing scrolls sideways, every control has a label and is at least 44 pixels high, and the keyboard reaches all of it.

**Rollback target.** Revert the implementation commit. The records stay in Atlas.
