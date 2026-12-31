# Job Search — overnight standalone reference implementation

*Last edited 31 December 2026.*

27 December 2026. Synthetic fixtures only; no live app or original source changes.
Run with Python 3.10+ standard library: `python -B -m unittest -v`; `python jobsearch.py screen synthetic_jobs.json`; or pass `--config preferences.json` after the screen file. Inspect output by lanes, evidence, warnings and component score (decision aid, not offer odds).
Defaults are made up: current OH eligibility, possible TX relocation, $60k target / $50k floor, ≤40-minute one-way actual-site commute, remote preferred but not required, sales roles left out (`avoid_roles`). Put real preferences in a private file outside this repository and pass it with `--config`. An employer's hiring rule needs dated evidence, never a guess. Unknown data is held for review. Configure relocation approval separately.
Workflow: `python jobsearch.py import synthetic_jobs.json --date 2026-12-27`, then `python jobsearch.py event "fictionalworks|req|p1" synthetic-request-1 applied 2026-12-27 --resume-version DEMO --next-action 2027-01-04`; `python jobsearch.py summary 2027-01-04`. Commands only record local facts; never submit applications. A follow-up stays due when the stage changes. Give a new --next-action date to move it, or --next-action done to clear it. A second applied event is blocked for the same canonical company+req. Without req ID title/location fallback may need human merge. Import does not infer applied status. Synthetic sample uses example.invalid; no live openings, files or applications.
Source: private planning notes kept outside this repository. No resumes or personal identifying data stored.
Integration next: inspect existing Job Search application API and DB; map fields, use backup and test duplicate reconciliation on a disposable copy, resolve historical application receipts before adding real rows. Verify live links, work-state approvals, salary and commutes with dated employer evidence before setting statuses. Missing sources/credentials and app source aren't blockers for this isolated prototype but block deployment. No scraping, remote outreach, data sync, purchases or network calls.

**Use the screen to decide what deserves a closer read.** Compare two similar titles using their actual day-to-day duties. Check location eligibility, required systems, schedule and pay separately. Keep missing evidence visible. A promising title alone cannot settle fit. The useful output is a reason, a question to verify and the next follow-up. Keep personal filters outside Git.

## Rules for raw postings

posting.py and gate.py hold the rules of the older Job Search app, agreed in [JOB-03](../process/specs/JOB-03.md). They read a posting as a site gives it, and say which job it is, where it is worked from, and whether it is kept or dropped and why. The screen in jobsearch.py comes later: it judges facts a person has already checked against dated evidence. Nothing in this folder fetches postings. Atlas does ([JOB-07](../process/specs/JOB-07.md)), with these rules and with lists shaped as example_searches.json, and keeps them, see below.

```python
from datetime import datetime, timezone
import gate, posting
s = posting.example()   # made up. For real use: posting.settings(json.loads(private_file.read_text(encoding="utf-8")))
j = posting.Job("greenhouse","1","Acme","Seed Packer","https://example.invalid/1",location="Remote - OH")
gate.gate(j,s,posting.where(j,s),datetime.now(timezone.utc))
```

For real use copy example_settings.json to a private place outside this repository and change every part. posting.settings refuses a file with a missing or unknown part, no towns, no job families, an empty entry, a stray space, or a pattern that matches any title, and names the part. Drive times and limits are whole minutes. Rules that can be switched off: an empty `conflict.name` (an employer to watch for), an empty list of licenses, excluded titles, aliases or places to move to, and 0 for `max_age_days`. With `senior_max_years` 0 every senior title is dropped.

rule-cases.json holds made-up postings and what the older app's own code answers, after only the names and lists written into that code were replaced by the example ones. What was changed on purpose:

- The owner's facts are settings, and names that held the home state say "home".
- The pay range in the "compromise pay" label follows the settings, and a few reasons are worded for any employer.
- The time is given instead of read from the clock.
- Context terms are found in any case. Before, a term with a capital letter was never found.
- A phrase that begins or ends with a sign, such as "c++", is found.
- Since 30 December 2026 a short list of states is read whole. In "These states: OH, TX, FL." the older app missed the first one, because only a colon was before it. Now it counts when the list names at least two, so "State: OH" changes nothing. This only ever keeps more: a home state listed first is no longer dropped. Where the whole list speaks against the home state and the older app kept the posting, it is still kept, with eligibility "unstated" and the label "seems not open to" that state.
- Hostile text can no longer hold the rules up. A gap of more than eight spaces is shortened. Text far longer than a real posting is cut after a whole sentence: 1,000 characters of a title or employer, 20,000 of a place, 200,000 of a description. Years are read from the first 200 mentions, with 5,000 characters on each side. When anything was left out, the posting is always kept with "text was cut, read the original" first, followed by what the rules found, and one with a cut place, title or employer is never taken for another job.
- Taking a town from the title, when a board gives no place, belongs to fetching and is not here yet. Neither is skipping the list of states when the title already fails, which only saved time.

Kept as it was, and worth knowing:

- A listed town whose name is part of a longer one also matches the longer one, so the shorter drive wins.
- The `not_followed_by` words match the start of a word, so "corner" also covers "corners".

## The older app's records in Atlas

atlas/job_store.py keeps them, atlas/job_search_import.py sends them from the copy and atlas/job_copy.py takes them in, agreed in [JOB-04](../process/specs/JOB-04.md). Make a finished copy with the older app's own backup command. Then, in atlas/:

```
python job_search_import.py COPY.db                  check every row and say what would be taken and left out
python job_search_import.py COPY.db --url ADDRESS    import, with the owner's sign-in in ATLAS_OWNER_TOKEN
python job_search_import.py COPY.db --check --url ADDRESS   only compare: is everything you decided in Atlas?
python job_search_import.py --settings FILE.json --url ADDRESS
```

Taken are the postings the older app kept that are active and repeat no other, those its second list of local jobs accepted, and every posting with a decision or a "not interested" answer. Decisions and answers all come. The command counts the rest by reason. Contact details on a decision, the older app's other files and any resume stay where they are.

- The import is all or nothing. Until its last step Atlas shows what it showed before.
- Run it again at any time. The same copy adds nothing. A later copy that differs is refused until --update is given, and an older one always.
- Decisions and answers are taken only for postings the owner has not touched in Atlas, with and without --update. The command counts and names those it kept ([JOB-06](../process/specs/JOB-06.md)). If the older app changed it too, the page shows both. Undoing the changes in Atlas takes the older app's.
- A posting that a later copy no longer brings was closed or screened out in the older app. Atlas keeps it with its history and stops offering it, unless you decided about it ([JOB-15](../process/specs/JOB-15.md)). The filter "Left the older app's copy" and the search still find it. It returns by itself when a later copy or a fetch has it again. One that a fetch found in the two days before the copy, or since, stays.
- When a copy lacks more than a third of the open postings you have not decided about, and at least five, or all of them, it may be incomplete. Then all of them stay and the command says so. If the copy is right, give the same command with --accept-missing.
- Before the older app is switched off: stop deciding in it, make a last copy, back Atlas up, import with --update, then run --check with the same copy. It changes nothing. It ends well only when every decision and answer is in Atlas, and names what is not. Keep that copy, because the postings Atlas leaves out are only there. The way back is Atlas's backup and the older app, which stays as it was. Drafts, resumes and contact details are not looked at.
- Texts inside a posting's `extra` and the saved AI reading keep the older app's own names.

## When a posting is no longer listed

A company board that was read whole closes what it no longer lists at once. One that is searched by words, or was not read whole, proves nothing with one reading. A posting that a fetch once found there is closed after 30 different days on which the board was read without it. Days without a reading do not count, so a week with the computer off closes nothing. If the older app saw it meanwhile, that counts as seen. On the remote boards, LinkedIn and Indeed it is 30 days since it was last seen.

What a fetch closed stays closed when a copy still calls it active, unless the older app saw it later. A fetch that finds it again opens it.

## When Workday says to slow down

All Workday employers answer behind one front door, so they share one limit ([JOB-07](../process/specs/JOB-07.md), version 4). They are asked over one kept connection, about once a day each and at most 13 in one fetch. The one asked longest ago goes first, however it went then.

- Atlas waits as long as Workday says, or 5, 10, 20 and 30 seconds when it says nothing, and asks again, at most 4 times. After that it leaves Workday alone for 6 hours.
- A wait of more than a minute is not sat out. Workday is then left alone for 6 hours, or for as long as it said when that is longer.
- When Workday answers with a check for automated visitors, Atlas does not try to get past it. It leaves Workday alone for 30 days and then looks once whether the check is gone. The older app goes on reading those employers, so it cannot retire yet.
- After the first warning there are at least 3 seconds between two Workday requests.
- Workday gets at most 600 requests or 15 minutes of a run, so the other sources are still read.
- Postings read before a refusal or a limit are kept. The rest come next time, and nothing of that employer is marked as closed.
- Employers that were not asked are not counted as failed. The page says how many, and why.

## Compared with the older app

While Atlas fetches, a card under New postings says what each app found, agreed in [JOB-08](../process/specs/JOB-08.md). It decides when the older app can go.

- It counts jobs first seen after Atlas's first finished fetch and up to the older app's last copy. A job found under two IDs, or listed twice, counts once. An opening last seen before Atlas began to look does not hold a later one out.
- Found by both, only by Atlas, or only by the older app. A posting of the older app that a fetch marked as no longer listed, without ever seeing it, was not found by Atlas.
- A job on a board that Atlas reads is compared only if Atlas read that board while the older app listed it, from the first time to the last time that app saw it. Otherwise, as when a site refused Atlas, it is counted apart as not read, never as missed. The same holds while the lists are missing.
- Only by Atlas can hold postings that the older app found and screened out, as its copy leaves those out. It can also hold some that were there before Atlas began, where a source failed in the first fetch or had more postings than one run reads.
- Atlas keeps the first and last time of each day that it read a board. A posting listed for only part of a day can move from missed back to not read.
- Each job that only the older app found has one reason: Atlas does not read that site, the employer is not on the owner's list, it is only on the older app's list of local jobs while Atlas's settings have no `local` part, or it is on the owner's list and Atlas did not bring it. The last one is the one worth looking into. It can also mean that Atlas's rules dropped it.
- Under three days of cover it is too early to tell.

## Searches for LinkedIn and Indeed

LinkedIn and Indeed are searched by words, once the owner switches that on ([JOB-10](../process/specs/JOB-10.md)). The lists then have a third part, with the older app's own names. This one is made up:

```json
"jobspy": {
  "sites": ["linkedin", "indeed"], "hours_old": 72, "results_wanted": 30,
  "searches": [
    {"term": "seed packer", "remote": true},
    {"term": "plant care", "location": "Exampleton, OH", "distance": 25, "sites": ["indeed"]}
  ]
}
```

A search gives at most 50 postings from LinkedIn and 100 from Indeed, whatever the list says. A search for remote jobs placed in the home state marks what it finds as likely open to that state, unless another search found the same posting first.

## A rating for what Atlas finds

Atlas rates the postings its fetch added, by the rules the older app uses without AI, agreed in [JOB-09](../process/specs/JOB-09.md). Nothing is asked outside.

- The settings need a `rating` part. Make it from the one in example_settings.json, change every value, and save it with `python job_search_import.py --settings FILE.json --url ADDRESS --replace-settings`. Without it Atlas rates nothing, and the card under New postings says so.
- Add `--resume KIND=RESUME.txt... --leave-out WORD...` to that command to put into FILE which words each resume has and how often, never its text. Without these counts a rating leaves out closeness to a resume, experience gaps and missing skills, and the posting says so.
- `python job_search_import.py COPY.db --rarity FILE.json` puts into FILE in how many of the older app's active postings each word stands. Atlas then weighs words as that app does. Without these counts it weighs them by the postings it holds, which were all kept for being near the owner's trade, so closeness to a resume comes out too low. Then run the `--resume` line again. With these counts in FILE it also notes in one number how much of each resume was left out. Without that number every posting reads a little too close. Save FILE afterwards as above.
- A posting is rated by the end of the run that brought it, and one without a rating in the next run. After a change of the settings or of an answer "Needs experience I don't have", the next run rates all of Atlas's own again. What is kept or dropped does not change.
- When a copy of the older app brings the same posting, that app's rating takes the place of Atlas's. Where the copy has none, the posting has none.
- `python job_search_import.py COPY.db --compare-ratings FILE.json` rates the copy's postings beside the older app's rating by rules and prints counts only. It sends and saves nothing.

## Local jobs

local.py keeps a second list, agreed in [JOB-22](../process/specs/JOB-22.md): jobs near home that would bring in money soon, by the rules of the older app's list of local jobs. local-cases.json holds what that app's own code answers for 47 made-up postings, and test_local.py compares.

- The settings need a `local` part. The page starts and changes one, under Settings, Local jobs (JOB-24). `python job_search_import.py --settings FILE.json --local PROFILE.yaml...` takes it from the older app's own profile files: its config/profile.example.yaml first, then the owner's profile. It needs PyYAML, prints counts only and sends nothing. Then save FILE as usual. Without the part Atlas makes no such list.
- A posting that the main rules keep is never on it. The rest come on it by title, drive, hourly pay and hours. "Local jobs" in the status filter shows them, and among the day's picks they stand last. The picks keep to the main limits for them too.
- A drive longer than the main limit is not local either, whatever the part says. The command says so when the part allows more.
- The older app's own searches for such jobs on Indeed are not taken over. Add the words in Job Search, under Settings, Searches.
