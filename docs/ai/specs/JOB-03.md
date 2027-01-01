# Atlas judges a posting by the older Job Search app's rules

*Last edited 1 January 2027.*

*State: installed.*

## JOB-03 v1

30 December 2026. Part of CONTINUITY-01, for roadmap G2. Requested by the owner on 30 December 2026: import the existing apps, several at once. Owner acceptance is pending.

**Outcome.** Given one job posting and the owner's settings, Atlas gives the same decision as the separate Job Search app: whether two postings are the same job, where the job is worked from, and whether it is kept or dropped and why. This is the first part of that app and it is only the rules. Nothing is fetched, saved or shown yet.

**Starting point.** Code: db71499. The older app is a Python program. Its rules were read from its source. Facts about its owner are written into that source, so the rules cannot be copied as they are. Atlas has a small jobs/ package that tracks applications and screens postings whose facts were already checked by a person. That screen stays as it is. The new rules read the raw text of a posting, which comes before it.

**Where it goes.** jobs/, because it owns decisions about postings, uses only the standard library and is tested without a server. The copy in atlas/adapters follows when a route first needs it.

**Affected files.** jobs/posting.py, jobs/gate.py, jobs/example_settings.json, jobs/rule-cases.json, jobs/test_posting.py, jobs/test_gate.py, jobs/README.md.

**Exclusions.** No storage, network, AI, schedule, route or screen. No real posting, setting or application is read or kept in Git. The older app is not stopped, changed or replaced. Its job type labels, keyword score and rating without AI come later.

1. RULE-1. The same answers as the older app. For every made-up posting in jobs/rule-cases.json, recorded from that app's own code, Atlas gives the same key, place, drive, remote eligibility, pay range, years asked, job family, conflict level, decision and reasons.
2. RULE-2. One job has one key, however a site writes it. Example: "Acme, Inc." with "Analyst (Remote)" in "Remote - United States" has the same key as "ACME" with "Analyst" in "US-Remote". Remote jobs limited to different states stay apart.
3. RULE-3. A remote job counts only if a person in the home state can take it now, and a local one only within the longest drive. Example with home state OH: "We can hire in the following states: AZ, FL, GA, TX." drops the job, and "Eligible states: Ohio, Texas." keeps it. A town with no known drive time in the home state is dropped as far, and a posting naming only the state is kept as unverified.
4. RULE-4. Every dropped posting says why, and a missing fact is a label, never a pass or a guess. Example: a top pay under the lowest acceptable figure drops the job, and no pay given keeps it with "salary unknown".
5. RULE-5. Everything about the owner is a setting: home state, drive times, employer names, job titles, pay, years, licenses, and an optional employer to watch for, with product names. The example settings are made up. A settings file that lacks a part, has an unknown part or a wrong kind of value is refused and the part is named, so a made-up value never stands in for a real one.
6. RULE-6. The answer depends only on the posting, the settings and the given time. The rules open no connection and write nothing.

**Rollback target.** Revert the implementation commit. Nothing uses the rules yet, so nothing else changes.

## After version 1

30 December 2026. RULE-1 has one deliberate exception, asked for in the review. The older app misses the first state of a short list such as "These states: OH, TX, FL.", which is a reading mistake and not a preference. Atlas counts it when the list names at least two states. The recorded cases keep the older answers. The test compares them with this one rule off, then checks that turning it on changes only postings that hold such a list, and never from kept to dropped. Where the whole list speaks against the home state, the posting the older app kept is still kept, with a label. The older app is not changed.

1 January 2027. More reading mistakes of the older app are corrected in Atlas only, found in a hunt for bugs. The recorded cases hold none of them and keep their answers. Pay with cents, with USD behind the lower end or with one k for both ends is read, and pay by the day, week, shift or visit is not taken for pay by the hour. The word nine counts as a number of years. These follow what the posting states, so a job can now be dropped for its pay or years (RULE-4) that the older app kept as unknown. A place that is only the code of the home state is kept as unverified (RULE-3), where the older app dropped it.
