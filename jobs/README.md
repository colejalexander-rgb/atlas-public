# Job Search rules and records

*Last edited 31 December 2026.*

The rules that read, rate and filter job postings, and how the older Job Search app's records come into Atlas. Nothing in this folder fetches postings or submits applications. Atlas fetches ([JOB-07](../process/specs/JOB-07.md)). Put real preferences, resumes and settings in private files outside this repository.

## The offline screen

jobsearch.py judges facts a person has already checked against dated evidence. Unknown data is held for review, and an employer's hiring rule needs dated evidence, never a guess. With Python 3.10 or newer, in this folder:

```
python -B -m unittest -v
python jobsearch.py screen synthetic_jobs.json                 add --config preferences.json for your own
python jobsearch.py import synthetic_jobs.json --date 2026-12-27
python jobsearch.py event "fictionalworks|req|p1" synthetic-request-1 applied 2026-12-27 --resume-version DEMO --next-action 2027-01-04
python jobsearch.py summary 2027-01-04
```

- The defaults are made up: eligible in OH, may move to TX, pay target $60,000 and floor $50,000, one-way commute at most 40 minutes, sales roles left out (`avoid_roles`). Approval to move is checked separately.
- Commands only record local facts. A follow-up stays due through stage changes until you give a new `--next-action` date or `done`.
- A second "applied" for the same company and requisition ID is refused. Without an ID the title and location are matched, so you may need to merge by hand.

The score helps you decide what to read closely. It is not the odds of an offer. Compare the real duties, location rules, required systems, schedule and pay, because a promising title alone settles nothing.

## Rules for raw postings

posting.py and gate.py hold the older app's rules ([JOB-03](../process/specs/JOB-03.md)). They say which job a posting is, where it is worked from, and whether it is kept or dropped and why.

```python
from datetime import datetime, timezone
import gate, posting
s = posting.example()   # made up. For real use: posting.settings(json.loads(private_file.read_text(encoding="utf-8")))
j = posting.Job("greenhouse","1","Acme","Seed Packer","https://example.invalid/1",location="Remote - OH")
gate.gate(j,s,posting.where(j,s),datetime.now(timezone.utc))
```

For real use copy example_settings.json to a private place and change every part. posting.settings refuses a bad file and names the part. Drive times and limits are whole minutes. To switch a rule off, leave `conflict.name` empty, empty the list of licenses, excluded titles, aliases or places to move to, or set `max_age_days` to 0. With `senior_max_years` 0 every senior title is dropped.

rule-cases.json holds made-up postings and the older app's answers. Changed on purpose: the owner's facts are settings, the time is given, terms and signs such as "c++" are found in any case, a list of at least two states is read whole, and very long text is cut at a whole sentence (the posting is then kept with "text was cut, read the original"). Taking a town from the title is not done here yet.

Kept as it was: a listed town whose name is part of a longer one also matches the longer one, so the shorter drive wins. `not_followed_by` words match the start of a word, so "corner" also covers "corners".

## The older app's records in Atlas

atlas/job_search_import.py sends them ([JOB-04](../process/specs/JOB-04.md)). Make a finished copy with the older app's own backup command, never use the file of a running app. Then, in atlas/:

```
python job_search_import.py COPY.db                  check every row and say what would be taken and left out
python job_search_import.py COPY.db --url ADDRESS    import, with the owner's sign-in in ATLAS_OWNER_TOKEN
python job_search_import.py COPY.db --check --url ADDRESS   only compare: is everything you decided in Atlas?
python job_search_import.py --settings FILE.json --url ADDRESS
```

Taken are the postings the older app kept that are active and repeat no other, those its list of local jobs accepted, and every posting with a decision or a "not interested" answer, with all decisions and answers. The rest are counted by reason. Contact details, resumes and other files stay where they are.

- The import is all or nothing. Run it again at any time. The same copy adds nothing. A later copy that differs is refused until `--update` is given, and an older one always.
- Decisions and answers are taken only for postings you have not touched in Atlas. The command names those it kept, and the page shows both if the older app changed one too ([JOB-06](../process/specs/JOB-06.md)). Undoing the changes in Atlas takes the older app's.
- A posting a later copy no longer brings is kept with its history and no longer offered, unless you decided about it ([JOB-15](../process/specs/JOB-15.md)). The filter "Left the older app's copy" finds it. It returns when a later copy or a fetch has it again.
- If a copy lacks more than a third of the open postings you have not decided about, and at least five, or all of them, all stay and the command says so. If the copy is right, run it again with `--accept-missing`.
- Texts inside a posting's `extra` and the saved AI reading keep the older app's own names.

**Before switching the older app off.** Stop deciding in it, make a last copy, back Atlas up, import with `--update`, then run `--check` with the same copy. It ends well only when every decision and answer is in Atlas, and names what is not. Keep that copy, because the postings Atlas leaves out are only there. Drafts, resumes and contact details are not checked. To go back, use Atlas's backup and the older app, which stays as it was.

## When a posting is no longer listed

A company board read whole closes what it no longer lists at once. After a search by words, or a partial reading, a posting is closed only after 30 different days on which the board was read without it. Days without a reading do not count, and being seen by the older app counts. On the remote boards, LinkedIn and Indeed it is 30 days since last seen. A copy that still calls it active does not reopen it unless the older app saw it later. A fetch that finds it again does.

## When Workday says to slow down

All Workday employers share one limit, so each is asked about once a day, at most 13 in one fetch ([JOB-07](../process/specs/JOB-07.md), version 4). Atlas waits as told and then leaves Workday alone for 6 hours or longer. On a check for automated visitors it does not try to get past it: it waits 30 days and looks once, and the older app keeps reading those employers, so it cannot retire yet. Postings already read are kept, nothing of that employer is closed, and the page says how many were not asked and why.

## Compared with the older app

A card under New postings shows what each app found ([JOB-08](../process/specs/JOB-08.md)), to decide when the older app can go. A job on a board Atlas did not read while the older app listed it counts as not read, never as missed. "Only by Atlas" can include postings the older app screened out. Each job only the older app found has a reason, and "Atlas did not bring it" is the one to look into. Under three days of cover it is too early to tell.

## Searches for LinkedIn and Indeed

Switched on by the owner ([JOB-10](../process/specs/JOB-10.md)). The lists, shaped as example_searches.json, then take a third part with the older app's names. A made-up one:

```json
"jobspy": {
  "sites": ["linkedin", "indeed"], "hours_old": 72, "results_wanted": 30,
  "searches": [
    {"term": "seed packer", "remote": true},
    {"term": "plant care", "location": "Exampleton, OH", "distance": 25, "sites": ["indeed"]}
  ]
}
```

A search gives at most 50 postings from LinkedIn and 100 from Indeed. A remote search placed in the home state marks its finds as likely open to that state, unless another search found them first.

## A rating for what Atlas finds

Atlas rates the postings it fetched by the older app's rules without AI ([JOB-09](../process/specs/JOB-09.md)). Nothing is asked outside.

1. Make a `rating` part from the one in example_settings.json, change every value, and save it with `python job_search_import.py --settings FILE.json --url ADDRESS --replace-settings`. Without it nothing is rated.
2. To weigh words as the older app does, run `python job_search_import.py COPY.db --rarity FILE.json`. Without it closeness to a resume comes out too low.
3. Then add `--resume KIND=RESUME.txt... --leave-out WORD...` to the command of step 1. It puts into FILE which words each resume has and how often, never its text. Name every word not to count, such as your name and town. Without these counts a rating leaves out closeness to a resume, experience gaps and missing skills. Save FILE with step 1 again.

Each posting is rated by the end of the run that brought it, or in the next one. After a change of settings or an answer "Needs experience I don't have", the next run rates Atlas's own again. Keeping and dropping do not change. The older app's rating replaces Atlas's when a copy brings the same posting, and where the copy has none, the posting has none.

`python job_search_import.py COPY.db --compare-ratings FILE.json` rates the copy beside the older app's rating and prints counts only. It sends and saves nothing.

## Local jobs

local.py keeps a second list of jobs near home that would bring money soon, by the older app's rules ([JOB-22](../process/specs/JOB-22.md)).

- The settings need a `local` part. The page starts and changes one, under **Settings**, **Local jobs** (JOB-26). `python job_search_import.py --settings FILE.json --local PROFILE.yaml...` takes it from the older app's profile files, config/profile.example.yaml first and then your profile. It needs PyYAML, prints counts only and sends nothing. Save FILE afterwards. Without the part there is no list.
- A posting the main rules keep is never on it. The rest come on by title, drive, hourly pay and hours. "Local jobs" in the status filter shows them. Among the day's picks they stand last, under the main limits.
- A drive over the main limit is not local either. The command says so when the part allows more.
- The older app's own Indeed searches for such jobs are not taken over. Add the words in Job Search under **Settings**, **Searches**.
