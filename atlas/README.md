# Atlas • portable sandbox 0.1

*Last edited 31 December 2026.*

The portal: FastAPI and SQLite, with a page and a history of its own. Every connection to the outside, such as the chat, weather, job boards and the bank, is off until the owner switches it on. Keep the service on loopback. The practice screen is open to anyone on that computer, unless `ATLAS_PRACTICE` is off or a private address is set. Everything else needs a sign-in. Use made-up data in a practice copy. The owner's own records belong only in the installed copy, see [HOME](../HOME.md).

## Start at home

From the Atlas repository root run `docker compose up --build -d`, then open http://127.0.0.1:8876 on that host. Run `docker compose exec atlas python -m unittest -v`. Stop with `docker compose down`. Keep the state volume to retain history. The build, tests, restart and data persistence passed on Docker in a development sandbox and with sample data on the owner's Windows desktop. To keep it running there, use [HOST.md section 6](../HOST.md#6-installed-on-the-desktop).

Alternatively use Python 3.12 in an isolated virtual environment. Run `python -m pip install -r requirements.txt`, then `python -m unittest -v` and `python -m uvicorn app:app --host 127.0.0.1 --port 8876`.

## Acceptance

Open Task and run the sample failure, retry and acceptance. Usage should show two attempts and one accepted task. Copy the handoff. Refresh to confirm persistence. Reset clears the sample reminder and starts a new revision. The audit table retains prior events. The first failure and model identities are scripted. The retry exercises an actual duplicate SQLite insert. No device action exists.

## Next steps

Read [the technical brief](../process/BRIEF.md) and [GitHub handoff rules](../process/MEMORY.md). The local inbox is a review aid.

Authenticated access, scoped identities and a read-only host inventory exist. Before connecting a live app, follow [HOST.md](../HOST.md): inventory the host, back up its data and prove a restore. For the order of work at home, start with [HOME.md](../HOME.md). No paid fallback.

## Isolated work

`isolated.py` runs a command in its own worktree of a **disposable** repository, tests the result and reports the diff and log. The commands come from you, never from Atlas. `loop.py` passes a job's text on as the prompt, and as nothing else. Linux only.

Atlas leaves out each line of the diff and log that looks like it holds a password, token or key, and says so in its place. A change that adds such a line cannot pass. This catches known shapes, plainly named values of letters and digits, and private keys with their first or last line. It does not catch a long random run without a name, or a value of only letters or only digits. The commit in the disposable repository still has the line.

With `--box atlas-box` the program, its test and the check run in a throwaway container (`box.py`). It has no network, no folder of the computer, no tokens and no Docker control, and limits on memory, processor, disk and time. Files are copied in and out, and what comes out is not trusted. Build the image once with `docker build -f atlas/box.Dockerfile -t atlas-box .`. `loop.py` refuses to start without `--box`, unless `--no-box` says that this is a rehearsal. Without the sandbox a program runs as you, and a worktree is no protection.

With `--gate atlas-gate` a provider's program in that container also gets a gateway to its provider and to nothing else (`gate.py`, [GATE-01](../process/specs/GATE-01.md)). The program holds a placeholder. The gateway is a second container that puts the real sign-in on each request on its way out, and the test of the work gets none. Build its image once with `docker build -f atlas/gate.Dockerfile -t atlas-gate .`. It allows only the provider's own requests, reads each one before it goes out, and refuses one that asks the provider to reach another site. With `--stand-in` the gateway leads to a pretend provider (`fake_upstream.py`) on a Docker network that leads nowhere else, and it takes only a made-up sign-in, one that begins with `made-up-`. Every made-up program gets that.

The real Claude Code program can be rehearsed the same way, without an account ([GATE-02](../process/specs/GATE-02.md)). `docker build -f atlas/box-claude.Dockerfile -t atlas-box-claude .` puts one pinned version into a sandbox image, and `test_gate.py` then runs it through a whole turn against a stand-in that plays Anthropic. Nothing is switched on by that.

Claude's own program can also be given one job for real ([GATE-03](../process/specs/GATE-03.md)): `isolated.py` with `--box atlas-box-claude --gate atlas-gate --provider claude` and neither `--fake` nor `--stand-in`. That works only on a computer where the owner has put a subscription's sign-in into the gateway's folder and made the Docker network `atlas-gate-out` by hand. Without both, nothing starts. An ordinary paid key in the file is refused, and Codex's program cannot run at all. The loop can do it too, from a container of its own that the owner sets up ([TEAM-03](../process/specs/TEAM-03.md), `agents_home.py`), and only while the allowance gauge is on and fresh. [ACTIVATION.md](ACTIVATION.md) has the steps and what to check first.

A job may name a project and one of its tests ([TEAM-01](../process/specs/TEAM-01.md)). What the names mean stands in the file that `ATLAS_PROJECTS` names, on the worker's computer only: the folder, the test's command, the files no job may change and, for a test program other than unittest or pytest, what it prints when all went well. Without that ending a job does not pass, even with exit code 0 (`proof.py`, [PROOF-01](../process/specs/PROOF-01.md)). Code that prints a false ending on purpose gets through, and so does one that ends the last of several test runs in one command early. So still read the change. Give each job one test run, protect the settings of pytest that the project has (`conftest.py`, `pytest.ini`), and do not run it with `-qq`, which hides its ending. Tests that print between unittest's dots can be undercounted where whole classes are skipped. A lower `least` helps then. A job that adds such settings, or a file that Python could load in place of a part of its own, does not pass. Inside a package that was there before, such a name is allowed, so do not start a test from inside a package. Without that project there, the job waits and the page says on which computer it is missing. Jobs that name none use `--repo`. The Code Reviewer gets plain copies of the whole project before and after the change (`reading.py`). Instruction files that the change adds or edits stand apart there, so that they steer nobody. `loop.py --gate atlas-gate --stand-in ...` gives every step a gateway too, for a rehearsal.

The loop also brings Fable's questions to the pretend Claude (`asking.py`, [ADVISE-01](../process/specs/ADVISE-01.md)), without tools and with nothing to read but the question. It asks one by itself when a job has failed three times in a row, or when a result has a line that begins with `Question for an advisor:`. The job's next attempt gets the answer, marked as advice. While a question is out, up to 14 minutes, that loop does nothing else.

The loop also runs the Product Owner of Job Search (`owners.py`, [OWNER-01](../process/specs/OWNER-01.md)), at most once a day and only when something changed or its weekly look is due. It gets the text that `packs.py` makes from a fixed list of fields, on its input and without tools, and answers with a note, its own notes and, once a week, up to two tickets. A ticket becomes a job only when the owner approves it on the page (`tickets.py`), and only after a check against the private word list.

A large ticket can become two jobs of one workflow ([LINE-02](../process/specs/LINE-02.md)): one writes a design, and one builds from it after the owner accepted it. A design job is one whose `output` is `process/designs/ID.md` with its own ID. `isolated.py --only` then fails every result that touches anything else, by what Git recorded and whatever the test says. The owner can also send a result back with words, which the next try is told (`reviews.py`, `agents.py`).

The same agent can look at the direction of the job hunt once a week ([JOB-25](../process/specs/JOB-25.md)), which has a yes of its own. `job_drafts.py` keeps the drafts of an application ([JOB-24](../process/specs/JOB-24.md)): the owner asks for one, a worker would bring its text to the AI, and `claims.py` marks what the owner's own lines do not say. The loop does not fetch drafts yet. On the page, `210-jobdrafts.js` shows both: the draft where the owner applies, its facts and its yes under **Drafting** in Job Search's Settings, and the weekly look above what gets answers.

    python sample_work.py make /tmp/sample-repo
    ATLAS_WORKER_TOKEN=... python isolated.py TASK REVISION --repo /tmp/sample-repo --protect test_followup.py \
      --work "[\"python\", \"$PWD/sample_work.py\"]" --test '["python", "test_followup.py"]'

To try a provider adapter with the fake program, switch the provider on in Atlas and replace `--work` with `--provider claude --prompt "..." --fake "[\"python\", \"$PWD/fake_provider.py\", \"claude\", \"quota\"]"`.

The first attempt fails on purpose. Run it again with the task's new revision. Each attempt stays on its own branch in the sample repository.

## GitHub handoff staging

Use the pinned Atlas note and run `python handoff.py stage note.md 8` locally, replacing 8 with the current brief revision. Example for a proposal against revision 8:

    Project: ATLAS
    Base: 8
    ID: claude-ios-01
    Evidence: sample
    Next: verify

Before any manual merge, run `python handoff.py list REVISION` with the revision the GitHub brief shows now. Each note is one of:

- review: ready for the reviewed writer
- stale: written against another revision. This is worked out each time, so a mistyped revision does no harm
- conflict: the same ID arrived with two different texts. Ask for a new ID
- merged: already in the brief

After verifying that the merged GitHub brief accepted the note, run `python handoff.py merged ID REVISION` with the revision from before that edit. Exact replays are ignored. No live sync, execution or auto-merge.

## Portable sandbox 0.3
The original sample remains available. It has an authenticated integration API, one-time scoped identity issuance/revocation, task attempt and acceptance ledger, shared revision snapshots, simulated device controls and non-destructive backup check. Set a private random ATLAS_OWNER_TOKEN (32+ characters) to enable the new API, then sign in under Workspace. No token is bundled. Keep both APIs on loopback; the old sample is intentionally unauthenticated and nothing on it reaches a device or a provider.

## 0.4 worker
Run python smoke_worker.py for a disposable real HTTP/CLI process-restart test. Set ATLAS_WORKER_TOKEN privately for an independently issued worker identity. The fixed adapters (job-followup and job-search) are synthetic only. The next section describes leases. Worker status is available in the authenticated sandbox workspace, not public health. No ongoing worker daemon or live app integration.

## Several workers at once

One worker runs at a time until the owner allows more. There is no button for this yet. Send `POST /v1/pool` with the owner token, a `request_id`, the current `revision`, `slots` (1 to 8) and `heavy`, the most slots that heavy jobs may fill. The current values are under `pool` in `/v1/overview`. Lowering them ends nothing that runs.

- Each worker needs its own identity and holds one lease. It cannot extend, finish or see the lease of another.
- A job may name the file or folder it writes to in `output`. Two jobs that name the same place never run together. Atlas does not compare what they really change.
- An allowance is checked inside the claim, and a running job already counts against it.
- `workers/sweep` ends every lease that ran out or lost its access, each for its own reason. A stop ends all of them.

Several agent loops may run beside each other, each with its own worker identity. Atlas gives the check of a result, or an opinion, to one loop at a time. Another loop is refused before it starts a provider and goes on with other work. A verdict or the task's time limit ends the hold, so a loop that died blocks a check no longer than that. A verdict that comes after another loop took over is refused. A review by a person goes through at any time, and the verdict of an agent's check under way is then refused. A loop that is started again counts as another one, so it waits for the time limit of a check it had begun. A loop started with `--no-checks` checks nothing. A client that sends no `hold` is told apart only by its agent and sign-in.

`python smoke_pool.py` shows this on Linux with real processes. Before going back to a version older than this, let the running jobs end or stop them, then run `workers/sweep` so that no dead lease is left. The older version refuses to open a database with two active leases.

## Gaming mode

The owner picks a mode in the Work section, under Computer use, or with `POST /v1/modes`. It stays until the owner changes it, also after a restart.

- **Normal** lets any job start when a slot is free.
- **Idle** lets heavy jobs start one a minute, up to the free slots, so that the load grows slowly. The job of a backup schedule is added with the highest priority. No loop takes such jobs by itself yet, so for now it only shows in the job.
- **Gaming** holds heavy jobs back. Light ones still start. Heavy jobs already running are asked to stop. Atlas never ends a program for this.
- **Maintenance** starts only jobs that the owner marked as maintenance, and those start in no other mode.

`LOADS` in `modes.py` says how much each kind of worker uses. A kind missing there does not start. A job can say in `load` that it is heavier than that, never lighter.

A program that can stop early is started with `isolated.py --can-yield`. It saves its place after each step, and exits with 75 when it is asked to stop. `Progress` in `isolated.py` describes the two files it uses. The next worker goes on from the last saved step, if the job still has the same inputs. A step that was done but not yet saved when the worker died is done again. The saved text has to hold all that the next run needs, because files in the folder are not kept. A program that cannot stop early is shown as that, with the latest time it can run to.

Memory of the graphics card counts as free only when the worker says so or the owner confirms it. Until then no other job for the graphics card starts. The worker only knows that its programs are gone. Nothing measures the card yet. After a restore, the owner has to confirm it for each job that was using the card.

"No heavy job is running" also counts checks, and jobs that Atlas cut off until their worker must have noticed. A mode holds what Atlas starts. Recording the result of work that was done by hand starts nothing, so it is allowed in every mode. Atlas believes a worker about its own kind and cannot see what really runs.

`python smoke_gaming.py` shows this on Linux with real processes.

### Holding back by itself

The owner can turn on an automatic hold, in the same place or with `POST /v1/presence`. It is off by default. A sensor with the `report` scope then sends `game`, `clear` or `unknown` to `POST /v1/presence/report` with the time it looked. It never sends a program name, and a report that carries more is refused.

- While a game runs, heavy work waits and running heavy jobs are asked to stop, as in Gaming. A check or opinion that already runs goes on to its end or its time limit.
- After reports of `clear` that cover five full minutes without a break, one heavy job, check or opinion may start each minute until heavy jobs have filled every heavy slot. A game in between starts the five minutes again, also when its report arrives late.
- Each sensor speaks for itself. Only the one that saw a game can say that it ended.
- After 60 seconds without a report from any one sensor nothing is known, and no heavy job starts. The same holds after the clock is set back. To go on without the sensor, turn the hold off and use the modes.
- A sensor that was signed out holds heavy work back, and the page says so. Turn the hold off and on again to leave it out. That forgets every sensor, and the five minutes start again.
- Reports still arrive while the owner has stopped all work. They start nothing. The audit lists only changes in what a sensor saw.
- It only adds a hold. It cannot end Gaming, Maintenance, a pause, a stop or an allowance, or give an identity access.

No real sensor exists. Only tests send reports.

### Work that comes back

`POST /v1/schedules/{id}` stores a schedule for the owner: a title, the first time, `every` in seconds and `grace`, how late it may pass. `POST /v1/schedules/run` adds the jobs that are due. Asking twice adds nothing twice. Nothing asks by itself yet.

After a gap one job covers the latest time, and the skipped times are counted as missed. No job is added while any job of the same schedule is still open. A schedule marked `backup` is shown as late until a job for it passes. A failed job does not count. That says only that the job passed. Whether a backup can be restored has to be proven separately.

Changing a schedule or switching it off and on does not make a late one look on time. Otherwise a new interval counts from its own next time, and times that passed before the change are neither made up for nor counted.

If the clock was wrong, times that are still to come are ignored once it is right again. A schedule that was changed meanwhile may then show as late too early. After a clock that ran back, a time may get a second job. One case stays silent: if the clock ran ahead past just one time and that job passed, Atlas cannot tell it from a real one, so that time gets no other job.

## Jobs that build on each other

Give the jobs one `workflow` name, and name what each waits for in `needs`. A job may only wait for jobs of its own workflow that already exist, so no loop can form.

- A job starts once everything it needs is accepted. Atlas writes down which attempt of each it starts from, with a digest of that result.
- A worker reads those results at `workers/leases/LEASE/inputs`, and what they were made from, but no others. isolated.py puts them into the worktree first, the earliest first. The job's own change is measured from there.
- A change is handed on only from its own Git commits, so the workers share one repository, and only if it still matches what Atlas stored. The middle of a very long change is cut there, so it cannot be compared. What the repository already holds through a merge is skipped, with all that it was made from. The log names it. This is also so if you reverted that merge later, and then the next job works without it. After a squash or a rebase Atlas cannot tell, and the next job may say that the change does not fit.
- One job can build on 100 others at most. A result recorded by hand has no change to hand on. The log of the next job names it.
- When one job fails, only that job is tried again. What was accepted stays, and unrelated jobs go on.
- **Open again** in Work takes back an acceptance. Jobs that were built on it go back to not done, and one that is running is ended, which costs it no try. A result made from an older input is refused.

`python smoke_workflow.py` shows this on Linux with real processes.

## Implement and review

A task made with `needs_review` waits for an approval from an identity with the `review` scope before the owner can accept it. That identity cannot also work on tasks. After a failure such a task waits before the next attempt, and after three in a row it is held for the owner. `python agents.py` rehearses this with fake programs. [ACTIVATION.md](ACTIVATION.md) lists what must be true before a real provider runs. All of them are off.

## The page

[index.html](index.html) is the frame. [page/script](page/script) and [page/style](page/style) hold the parts, one per area, such as `210-finance.js`. [page_parts.py](page_parts.py) joins them in the order of their names into one script and one style block, and app.py allows that one script by its hash.

- Edit the part of your area. Everything is still one script, so a name at the top of one part is known in all of them and may exist only once.
- For a new area add a file with a free number. No list has to change.
- An area that holds or shows anything private has a function that forgets it, at the end of its file and in `FORGET` in [290-search.js](page/script/290-search.js). smoke_ownapps.py signs out and looks for what is left on the page and in its memory.
- Code from another folder, or code with a test of its own, stays in its file and is named in [page/libraries.json](page/libraries.json). Any such file also needs a line in Dockerfile and in .dockerignore.
- Then run `node test_ui.cjs`, `python -m unittest test_page_parts` and the `smoke_` file of the area. verify.py finds a new `smoke_` file by its name.

## Look

[DESIGN.md](../DESIGN.md) governs the page. The tokens sit at the top of [page/style/010-base.css](page/style/010-base.css). Decisions made for Atlas on 29 December 2026:

- **Color.** Cole approved a grey design and asked for less flashy colors, then set the DESIGN.md palette. Since the Orbit redesign of 30 December 2026 Atlas has its own palette, described at the top of DESIGN.md, with the lavender accent only on what is selected, links and focus. Green, amber and red mark a state, and red also marks the dangerous buttons.
- **Light theme.** DESIGN.md gives dark values only. The light values here were chosen to match, and smoke_layout.py checks the contrast of both.
- **Font.** The page uses the device's own fonts, Segoe UI first and Georgia for the large lines. No font file is downloaded or shipped.
- **Moving around.** Below 700px wide, four sections and More sit at the bottom. From 700px the sections stand at the left. They fold to symbols in an app, below 1100px and when the owner folds them. Status and the stop switch are above every section at every size.
- **Today.** The first page. today.js works out what is said from what Atlas already serves, and test_today.js proves the order, the counts and what stays unknown. The page only reads and leads on. smoke_today.py checks it in Chromium.
- **Services.** One row each, trouble first in its group, with the last 24 hours as 48 half-hour marks. A missing reading and an unknown number of opens are never drawn as zero opens or as up.
- **Search and shortcuts.** Ctrl K or / searches sections, services, apps, features and agents. It only moves around the page. The single keys can be switched off, because they can clash with speech input. smoke_search.py checks both.
- **Agents.** The list by topic comes from the same model as Today, today.js. The topic is a column of its own and only the owner sets it. crew.py says who can free a waiting agent, and when. smoke_agents.py checks it. Cole is at the top of the map, Atlas at the bottom and the agents down both sides, so a line never runs behind a name it does not belong to. A dashed outline is an experiment. The messages stand beside the map from 1100px and below it otherwise. smoke_crewmap.py checks it with up to 30 agents.
- **How a feature hangs together.** chain.js works out the stages from recorded needs, inputs and commits, and test_chain.js proves joins, returned work and what is outdated. The drawing and the list come from the same answer, and below 1150px only the list shows. features.py says whether the current commit still stands: not when a job that made it was opened or tried again, or made from a result that was. Nothing is accepted or completed on such a commit, until a new commit is recorded or the job passes again with the same one. walkthrough.py writes the made-up feature through the same history, only in a practice copy. smoke_chain.py checks it.
- **The balance day by day.** The bank update keeps one balance a day (bank_merge.py). ledger.py gives the last of them with the Finance page, only to the owner, and leaves out a day it cannot read. history.js works out the opening, lowest, highest and the gaps, test_history.js proves it, and smoke_balance.py checks the page by pointer, touch and keyboard. No line crosses a missing day.
- **Left per day, run rate and daily spending.** ../finance/pace.js works them out on the page and page/script/215-pace.js shows them. A day without records has no bar. smoke_pace.py checks the figures by hand and the page by pointer and keyboard.
- **Loans and the cash with them.** ../finance/loans.js works them out on the page and page/script/216-loans.js shows them, only when the records hold a loan. The amount typed for a larger payment stays on the page. The owner also adds, changes and removes a loan there, through ledger_edit.py like every other change (FIN-13). smoke_loans.py checks both.
- **Subscriptions and repeating charges.** ../finance/subscriptions.js finds them on the page and page/script/217-subscriptions.js shows them. smoke_subscriptions.py checks the card.
- **Agents beside an app, and the way back.** The Agents button of an app opens one `<dialog>`: beside the app from 1150px, as a sheet over it below that. It reads the same map as the Agents section and stores nothing. `been()` keeps the places in the browser's history as section and app names, without changing the address. Back and Escape close one thing at a time, the topmost first. smoke_panel.py checks both.
- **Atlas's own version.** At the top of Development, only for the owner: what is new on main, **Pull from main**, the automatic switch and how the last update went. The updater on the computer decides, the page only asks (follow.py). A connection lost during an update reads as a likely restart, and after five minutes as a fault with the way out. A page older than the Atlas that runs says so in every section. smoke_updates.py checks every state.
- **Tasks.** Work starts with how many tasks need the owner. Those come first, then what is still open, then the closed ones. Each says why it stopped, what can be done and when it was last tried, with its buttons right under it. smoke_tasks.py checks this.
- **Shifts and follow-ups.** Each finished shift says how far the pay fell short of $25 an hour, the same goal the offer check starts with, and whether the time or the driving cost caused it. The arithmetic opens on demand. Each follow-up says how late it is, for whom, how far it got and what to settle first. smoke_apps.py checks both.
- **Old data.** When a refresh fails, the page, the section and what is being typed stay. A bar in view says when the page was read, what went wrong and offers a refresh. In Work it also says when the tasks have changed since. A refresh that fails after an action says that the action itself went through. smoke_place.py checks this.

**Try one interruption.** Start with a sample task and identify the next action from a phone-sized view. Return on desktop and check whether the same attempt, evidence and unresolved decision are clear. Use [activation](ACTIVATION.md) before considering real workers.
