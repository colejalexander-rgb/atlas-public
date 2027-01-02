# Job Search: postings, sources and ratings

*Last edited 2 January 2027.*

How postings are fetched, judged, rated and kept. The page, decisions and applying are in [jobs-screen.md](jobs-screen.md). The IDs (JOB-07 and so on) name the features. Atlas sends no application. Real preferences, resumes, employer lists and settings stay in private files outside this repository. The example files are made up and are refused as the owner's.

## Rules for raw postings (JOB-03)

posting.py and gate.py in apps/jobs (copied into atlas/adapters/jobsearch) say which job a posting is, where it is worked from, and whether it is kept and why.

- One job has one key however a site writes it. Remote jobs limited to different states stay apart.
- A remote job counts only if a person in the home state can take it now, a local one only within the longest drive.
- Every drop says why. A missing fact is a label, never a pass or a guess.
- Everything about the owner is a setting. A file with a missing or unknown part or a wrong value is refused by name.
- The answer depends only on the posting, the settings and the given time. The rules open no connection and write nothing.
- The picks and the search rules keep the posting list, its facts and each title's answer in memory until a job table or a setting they come from changes (SPEED-05). Code that changes what they are read from keeps them never old.
- rule-cases.json and rating-cases.json hold the older app's answers, so a change of a rule is on purpose. Long text is cut at a whole sentence and the posting kept with a label.

Kept as the older app had it: a listed town inside a longer name matches the longer one, and `not_followed_by` words match the start of a word.

## The offline screen

jobsearch.py judges facts a person checked against dated evidence. Unknown data is held for review. `python jobsearch.py screen synthetic_jobs.json` (add `--config preferences.json`) screens, and `import`, `event` and `summary` record facts locally. A second "applied" for the same company and requisition ID (or title and place) is refused. Tests: `python -B -m unittest -v`.

## Fetching (JOB-07, JOB-11)

Off until `ATLAS_JOB_FETCH=on`, and without the owner's lists and rules nothing is asked outside. Sources: Greenhouse, Lever, Ashby, SmartRecruiters, Workable, Workday, iCIMS, UKG (`ultipro`), Oracle, ADP, Paylocity, Rippling, NEOGOV, Taleo, PeopleSoft, employers' own careers sites, four remote boards, and the [paid service](../specs/JOB-28.md), which stays off.

- Runs every 12 hours, or on Fetch now (at most once in 15 minutes and 8 times a day). One run and one request at a time, with pauses. A remote board at most once in 6 hours.
- Fixed hosts over https, no redirects, no address taken from an answer unless it is on the employer's own board at the same host. No sign-in, key or cookie (the paid service and PeopleSoft aside). A list entry must be that system's own address.
- A source that fails changes no record and the page says so. An unreadable posting is left out and counted. Only https links are kept. Pages are parsed in linear time. Title and place are judged first, and the full posting is read only for those kept (40 a run, the rest wait). Pay is counted by the year, and an unknown unit or another currency gives no pay. A dropped posting is judged again after 7 days.
- One source gets 7.5 minutes of a run, and a slow one goes last in the next. What was read is kept if its list was, else nothing changes.
- One ID rule holds for fetch and import, so one posting has one decision. No fetch or import changes what the owner decided.

**PeopleSoft** is on the employer's own host. Only that host over https, public addresses only, checked before connecting, at most 5 redirects on it, cookies for one reading. Its `ats` name may not be another site's.

**Careers sites** (JOB-29): only where robots.txt allows it and the terms, read by whoever adds the site, do not forbid it. Never a job search site or a system with its own reader. robots.txt rules and pauses are kept (over 15 seconds: not read). A 401, 403, 202 or a check for automated visitors leaves the host alone 30 days. Public https only, no redirect, port or home address.

**Workday** shares one limit. Each employer about once a day (not within 20 hours), at most 13 a run, longest waiting first, within 600 requests and 15 minutes, over one kept connection without cookies. A slow-down is waited out (as named, else 5, 10, 20, 30 seconds, 4 tries). A wait over 60 seconds or a last refusal ends Workday for the run and for at least 6 hours. A check for automated visitors ends it for 30 days, then one request looks. Never change name, connection or cookies to get past it. The older app is off, so those employers are missed unless a careers site or the service brings them. Partly read employers keep what was read and close nothing. An employer not asked is not counted as failed, and the page says how many and why.

## LinkedIn and Indeed (JOB-10)

Both forbid automated reading in their terms, and JobSpy (pinned) presents itself as a browser and as Indeed's app. Only the owner switches it on, by adding atlas/compose.words.yaml with `ATLAS_JOB_FETCH=on`.

- JobSpy runs only in its own container: another user, read-only, no network, settings, sign-ins or data. Atlas opens the one connection to the one site and treats the answer as a stranger's. Without the container Atlas never runs JobSpy itself.
- No proxy, sign-in or way past a refusal, no other site. Per run at most 80 LinkedIn and 60 Indeed requests, 5 and 3 seconds apart, 12 minutes each, 50 and 100 postings a search. Each site about once a day.
- At the first refusal or sign-in page the site is left for a day. No message repeats an address or search.

The lists, shaped as example_searches.json, then take a part like this made-up one:

```json
"jobspy": {
  "sites": ["linkedin", "indeed"], "hours_old": 72, "results_wanted": 30,
  "searches": [
    {"term": "seed packer", "remote": true},
    {"term": "plant care", "location": "Exampleton, OH", "distance": 25, "sites": ["indeed"]}
  ]
}
```

## Open, closed and listed again (JOB-15, JOB-17)

`gone` in job_store.py is the one answer to whether a posting is open. Nothing is deleted.

- A board read whole closes what it no longer lists. Otherwise, and on remote boards, LinkedIn and Indeed, 30 days unseen closes (only days with a real reading count on a board). An empty answer closes nothing, nor do two employers that cannot be told apart.
- A posting that a newer copy no longer holds leaves the list, unless decided about or seen by a fetch in the two days before it. If at least 5 and more than a third of them, or all of them, would go, none is marked without `--accept-missing`.
- Closed stays closed although a copy calls it active, unless the older app saw it later. A fetch that finds it opens it.
- Same employer, title and place is one job. A repost is offered again as "Listed again" only if nothing was decided, and never twice. Decisions hold across all its postings, and the application leads to the one that was decided on.

## Rating (JOB-09, JOB-30)

Without AI or an outside request. Without a `rating` part in the settings nothing is rated.

- The score is the chance of being hired: what the posting asks for (weight 55) and similar work and skills (45), with a cut for a stretch in years and a multiplier for a long shot. Pay, growth, steadiness, a front-line title and place never change score or verdict ("Strong chance", "Possible", "Long shot"). A local job has its own "Local fit".
- A closer resume match always scores higher, rising ever slower towards 95 above 85. The lines shown add up to the total, and an old score gets no made-up reasons.
- Stored scores are redone after an update, each copy and a change of settings or answers, without a fetch, and a failure never stops the fetch. The older app's AI notes show apart, not counted. The industry filter is a guess by fixed words, made when read and never stored.
- The rating part holds only counts of each resume's words, never its text or the words left out. `job_search_import.py COPY.db --rarity FILE.json`, then `--resume KIND=RESUME.txt... --leave-out WORD...`, makes them. `--compare-ratings` prints counts only.

Save settings with `--settings FILE.json --url ADDRESS --replace-settings`. [Drafts](../specs/JOB-24.md) and the [weekly look](../specs/JOB-25.md) have specs of their own.

## The older app's records (JOB-04, JOB-06)

The older app is switched off. atlas/job_search_import.py takes a finished copy made by its backup command, never a running app's file. Run in atlas/: `python job_search_import.py COPY.db` checks, `--url ADDRESS` imports (sign-in in ATLAS_OWNER_TOKEN), `--check` compares, `--settings FILE.json` saves settings.

- Only the owner's sign-in; audit and request records hold counts. The copy is only read. Resumes, contact details, keys and tokens are never taken, and a note that looks like a secret is replaced.
- All or nothing. The same copy adds nothing, a differing later one needs `--update`, an older one is refused. Nothing is removed because a copy lacks it.
- A posting changed in Atlas keeps the owner's decision, with and without `--update`. The copy's waits beside it until the Atlas changes are undone.
- `--check` ends well only if every decision and "not interested" answer is in Atlas. Keep the last copy, since postings not taken are only there.

The card comparing both apps (JOB-08) counts a job on a board Atlas did not read as not read, never missed, and says under three days is too early.

## Local jobs (JOB-22)

apps/jobs/local.py keeps a second list: work near home that pays soon and is not the owner's own kind.

- Only the optional `local` part of the private settings knows the owner (words, hourly floor, drive, weights). Without it, or when it does not fit, no local list is made and everything else goes on. A part that does not fit is refused on saving.
- A posting the main rules keep is never local, and the main list is read and picked first. A local one is not remote, its town is within the drive limit and its known pay is not below the floor. The rules for age, excluded words and employers hold.
- The rules open no file or connection, use only the given time and cannot be stalled by hostile text.
- After a settings change Atlas rates its own local jobs again. One that would now be dropped keeps its last rating.
