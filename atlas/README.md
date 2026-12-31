# Atlas, the portal

*Last edited 31 December 2026.*

FastAPI, SQLite and one page. This is for whoever runs or changes it. For setting it up at home start with [HOME.md](../HOME.md), then [HOST.md](../HOST.md). [ARCHITECTURE.md](../ARCHITECTURE.md) maps the modules, [SWITCHES.md](SWITCHES.md) the settings.

- Keep the service on loopback. The practice screen is open to anyone on that computer, unless `ATLAS_PRACTICE` is `off` or a private address is set. Everything else needs a sign-in.
- Use made-up data in a practice copy. The owner's own records belong only in the installed copy.
- Every connection to the outside is off until the owner switches it on.

## Start a practice copy

With Docker, from the repository root:

    docker compose up --build -d
    docker compose exec atlas python -m unittest -v
    docker compose down

Open http://127.0.0.1:8876. `down` keeps the data. `down -v` deletes it.

Without Docker, with Python 3.12 in a virtual environment, in this folder:

    python -m pip install -r requirements.txt
    python -m unittest -v
    python -m uvicorn app:app --host 127.0.0.1 --port 8876

To sign in, set `ATLAS_OWNER_TOKEN` to a private random value of 32 characters or more before the start. Enter it under Workspace. Give each program or phone a limited sign-in of its own, under Records.

**The practice screen.** Open Task and press the button three times: a sample test fails, the retry passes, and the change is accepted. Usage then shows two attempts. The failure and the AI names are scripted. **Reset demo** starts it again and the audit keeps what happened before.

## Isolated work

`isolated.py` runs a command in its own worktree of a **disposable** repository, tests the result and reports the diff and log. Linux only. The commands come from whoever starts it, never from Atlas. `loop.py` passes a job's text on as the prompt, and as nothing else.

A large ticket can become two jobs of one workflow ([LINE-02](../process/specs/LINE-02.md)): one writes a design, and one builds from it after the owner accepted it. A design job is one whose `output` is `process/designs/ID.md` with its own ID. `isolated.py --only` then fails every result that touches anything else, by what Git recorded and whatever the test says. The owner can also send a result back with words, which the next try is told (`reviews.py`, `agents.py`).

The same agent can look at the direction of the job hunt once a week ([JOB-25](../process/specs/JOB-25.md)), which has a yes of its own. `job_drafts.py` keeps the drafts of an application ([JOB-24](../process/specs/JOB-24.md)): the owner asks for one, a worker would bring its text to the AI, and `claims.py` marks what the owner's own lines do not say. The loop does not fetch drafts yet. On the page, `210-jobdrafts.js` shows both: the draft where the owner applies, its facts and its yes under **Drafting** in Job Search's Settings, and the weekly look above what gets answers.

    python sample_work.py make /tmp/sample-repo
    ATLAS_WORKER_TOKEN=... python isolated.py TASK REVISION --repo /tmp/sample-repo --protect test_followup.py \
      --work "[\"python\", \"$PWD/sample_work.py\"]" --test '["python", "test_followup.py"]'

The first attempt fails on purpose. Run it again with the task's new revision. Each attempt stays on its own branch. To try a provider's adapter with the fake program, switch the provider on in Atlas and replace `--work` with `--provider claude --prompt "..." --fake "[\"python\", \"$PWD/fake_provider.py\", \"claude\", \"quota\"]"`.

| Option | What it adds | Build once, from the repository root |
|---|---|---|
| `--box atlas-box` | The program, its test and the check run in a throwaway container without network, folders, tokens or Docker control (`box.py`) | `docker build -f atlas/box.Dockerfile -t atlas-box .` |
| `--gate atlas-gate` | A second container leads to one provider and nowhere else, and puts the sign-in on each request ([GATE-01](../process/specs/GATE-01.md)) | `docker build -f atlas/gate.Dockerfile -t atlas-gate .` |
| `--stand-in ...` | The gateway leads to a pretend provider (`fake_upstream.py`) and takes only a sign-in that begins with `made-up-` | |
| `--box atlas-box-claude` | The real Claude Code program, for a rehearsal without an account ([GATE-02](../process/specs/GATE-02.md)) or a job for real | `docker build -f atlas/box-claude.Dockerfile -t atlas-box-claude .`, after atlas-box |

- **Without a sandbox a program runs as you,** and a worktree is no protection. `loop.py` refuses to start without `--box`, unless `--no-box` says that this is a rehearsal.
- **A real AI** runs only by hand, with Claude, after every step of [ACTIVATION.md](ACTIVATION.md).
- **Secrets.** A line of the diff or log that looks like a password, token or key is left out, and a change that adds one cannot pass. This misses a long random run without a name, and a value of only letters or only digits. The commit in the disposable repository still has the line.
- **Projects.** A job may name a project and one of its tests. The file that `ATLAS_PROJECTS` names, on the worker's computer, says what they mean ([TEAM-01](../process/specs/TEAM-01.md)). Without it there the job waits. Jobs that name none use `--repo`. A job passes only when its test program's own ending shows that the tests ran (`proof.py`, [PROOF-01](../process/specs/PROOF-01.md)). For a program other than unittest or pytest the file says what it prints when all went well. Give each job one test run without `-qq`, protect the project's pytest settings, and do not start a test from inside a package. Code that prints a false ending on purpose gets through, so still read the change. The reviewer reads plain copies of the project before and after, and instruction files that the change touches are set apart so that they steer nobody.
- **Advisor and Product Owner.** The loop also brings questions to the pretend Claude ([ADVISE-01](../process/specs/ADVISE-01.md)) and runs the Product Owner of Job Search ([OWNER-01](../process/specs/OWNER-01.md)). While a question is out, up to 14 minutes, that loop does nothing else. A ticket becomes a job only when the owner approves it. The same agent can look at the direction of the job hunt once a week, with a yes of its own ([JOB-25](../process/specs/JOB-25.md)).
- **Drafts.** `job_drafts.py` keeps the drafts of an application ([JOB-24](../process/specs/JOB-24.md)). The loop does not fetch them yet.
- **The real Claude.** The loop runs it from a container of its own that the owner sets up, and only while the allowance gauge is on and fresh ([TEAM-03](../process/specs/TEAM-03.md)).

## Several workers at once

One worker runs at a time until the owner allows more. There is no button. Send `POST /v1/pool` with the owner token, a `request_id`, the current `revision`, `slots` (1 to 8) and `heavy`, the most slots for heavy jobs. The current values are under `pool` in `/v1/overview`. Lowering them ends nothing that runs.

- Each worker needs its own identity and holds one lease.
- A job may name the file or folder it writes to in `output`. Two jobs that name the same place never run together. Atlas does not compare what they really change.
- `POST /v1/workers/sweep` ends every lease that ran out or lost its access.
- Several loops may run side by side. Atlas gives the check of a result to one loop at a time. A loop that is started again counts as another one, so it waits for the time limit of a check it had begun. `--no-checks` leaves checking to the others.

**Before going back to a version without this,** let the jobs end or stop them, then sweep. The older version refuses to open a database with two active leases.

## Gaming mode

The owner picks a mode in Work, under Computer use, or with `POST /v1/modes`. It stays until changed, also after a restart. The installed page has no Work section, so there only the request works.

| Mode | What starts |
|---|---|
| Normal | Any job, when a slot is free |
| Idle | Heavy jobs one a minute. A backup schedule's job is added with the highest priority, but no loop takes it by itself yet |
| Gaming | Light jobs only. Heavy ones that run are asked to stop. Atlas never ends a program for this |
| Maintenance | Only jobs that the owner marked as maintenance, which start in no other mode |

- `LOADS` in `modes.py` says how heavy each kind of worker is. A kind missing there does not start. A job may say in `load` that it is heavier, never lighter.
- A program that can stop early is started with `isolated.py --can-yield`, saves its place after each step and exits with 75 when asked. `Progress` in `isolated.py` describes its two files. The saved text must hold all that the next run needs, because files in the folder are not kept.
- Memory of the graphics card counts as free only when the worker says so or the owner confirms it, because nothing measures it. After a restore the owner confirms it for each job that used the card.
- Atlas believes a worker about its own kind and cannot see what really runs. Recording work done by hand is allowed in every mode.

### Holding back by itself

An automatic hold, off by default, is switched on in the same place or with `POST /v1/presence`. A sensor with the `report` scope sends `game`, `clear` or `unknown` to `POST /v1/presence/report`, never a program name. **No real sensor exists.** Only tests send reports.

- While a game runs, heavy work waits and running heavy jobs are asked to stop. After five unbroken minutes of `clear`, one heavy job may start each minute.
- After 60 seconds without a report from any one sensor nothing heavy starts. To go on without it, turn the hold off and use the modes.
- A sensor that was signed out holds heavy work back too. Turn the hold off and on again to forget every sensor.
- It only adds a hold. It cannot end a mode, a pause, a stop or an allowance.

### Work that comes back

`POST /v1/schedules/ID` stores a title, the first time, `every` in seconds and `grace`, how late it may pass. `POST /v1/schedules/run` adds the jobs that are due, and asking twice adds nothing twice. **Nothing asks by itself yet.**

- After a gap one job covers the latest time, and the others count as missed. No job is added while one of the same schedule is open.
- A schedule marked `backup` is late until a job for it passes. That does not prove that the backup can be restored.
- If the clock ran ahead past just one time and that job passed, Atlas cannot tell, and that time gets no other job.

## Jobs that build on each other

Give the jobs one `workflow` name, and name in `needs` what each waits for. That must already exist, so no loop can form.

- A job starts once everything it needs is accepted. It gets those results, and what they were made from, and no others. One job can build on 100 at most.
- The workers share one repository, because a change is handed on from its own Git commits, and only if it still matches what Atlas stored. A result recorded by hand has no change to hand on.
- Take merges into the repository with a merge commit. After a squash or a rebase Atlas cannot tell that it holds the change already. If you revert a merge later, the next job works without it.
- When one job fails, only that job is tried again.
- **Take back and open again** in Work undoes an acceptance. Jobs built on it go back to not done.

## Implement and review

A task made with `needs_review` waits for an approval from an identity with the `review` scope, which cannot also work on tasks, before the owner can accept it. After three failures in a row it is held for the owner.

Rehearsals on Linux with real processes and fake programs: `python agents.py` (review), `python smoke_worker.py`, `python smoke_pool.py`, `python smoke_gaming.py`, `python smoke_workflow.py`.

## Staging a handoff note

`handoff.py` keeps notes for a reviewer to look at. It never merges or runs one. The note has the four fields of [MEMORY.md](../process/MEMORY.md) and one more that only this inbox asks for: Project, Base, ID, Evidence, Next. Base is a whole number, the revision the note was written against.

    python handoff.py stage note.md REVISION
    python handoff.py list REVISION
    python handoff.py merged ID REVISION

REVISION is the number that counts now, and for `merged` the one from before that edit. The brief that gave this number ended at 10 on 31 December 2026, so use 10. A note is `review` (ready), `stale` (written against another revision), `conflict` (one ID with two texts, so ask for a new ID) or `merged`.

## The page

[index.html](index.html) is the frame. [page/script](page/script) and [page/style](page/style) hold one part per area. [page_parts.py](page_parts.py) joins them in the order of their names into one script and one style block, and app.py allows only that script, by its hash.

- A name at the top of one part is known in all of them and may exist only once.
- For a new area add a file with a free number. No list has to change.
- An area that shows anything private has a function that forgets it at sign-out, named in `FORGET` in [290-search.js](page/script/290-search.js). smoke_ownapps.py looks for what is left.
- Code from another folder, or with a test of its own, is named in [page/libraries.json](page/libraries.json), and needs a line in Dockerfile and in .dockerignore.
- Then run `node test_ui.cjs`, `python -m unittest test_page_parts` and the `smoke_` file of the area. verify.py finds a new `smoke_` file by its name.

## Look

[DESIGN.md](../DESIGN.md) governs the page. Its tokens are at the top of [010-base.css](page/style/010-base.css). What it leaves open was decided so:

- **Fonts** are the device's own, so that none is downloaded or shipped.
- **Light theme:** its values were chosen to match the dark ones. smoke_layout.py checks the contrast of both.
- **Widths:** below 700px four sections and More sit at the bottom. From 700px the sections stand at the left, folded to symbols below 1100px. The stop switch is above every section at every size.
- **Unknown stays unknown.** A missing reading, day or balance is never drawn as zero, as up or as a line across the gap.
- **Work out figures once.** today.js, chain.js, history.js and the files in ../finance do the arithmetic, each with a test in Node. The page only draws.
- **Single keys** can be switched off, because they clash with speech input.
- **When a refresh fails,** the page and what is being typed stay, and a bar says how old it is.
- **Back and Escape** close one thing at a time, the topmost first, and the address does not change.
