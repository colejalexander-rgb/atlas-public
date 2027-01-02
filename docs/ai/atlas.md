# Atlas, the portal

*Last edited 2 January 2027.*

FastAPI, SQLite, one page. Atlas runs on a Linux server at home since 1 January 2027, and merged versions install themselves there. The Windows desktop's copy is off and is only the way back, never both at once. For setting it up start with [HOME.md](../human/HOME.md), then [HOST.md](HOST.md). [ARCHITECTURE.md](ARCHITECTURE.md) maps the modules, [SWITCHES.md](SWITCHES.md) the settings.

- Keep it on loopback. The practice screen is open to anyone on that computer, unless `ATLAS_PRACTICE` is `off` or a private address is set. Everything else needs a sign-in.
- A practice copy gets made-up data only.
- Every connection to the outside is off until the owner switches it on.

## Start a practice copy

From the repository root:

    docker compose up --build -d
    docker compose exec atlas python -m unittest -v
    docker compose down

Open http://127.0.0.1:8876. `down` keeps the data. `down -v` deletes it. Without Docker, with Python 3.12 in a virtual environment, in the atlas folder:

    python -m pip install -r requirements.txt
    python -m unittest -v
    python -m uvicorn app:app --host 127.0.0.1 --port 8876

To sign in, set `ATLAS_OWNER_TOKEN` to a private random value of 32 characters or more before the start, entered under Workspace. Give each program or phone a limited sign-in of its own, under Settings.

**Reset demo** keeps the audit.

## Passkeys

- Off unless `ATLAS_PASSKEYS=on` stands beside `ATLAS_TS_HOST`. They work for that private https address only, taken from the setting and never from a request.
- A new device needs a code from the owner. It works once, for ten minutes, and dies after five wrong tries. A new code, or removing any device, ends it.
- The device verifies the person each time, and a challenge works once, for five minutes.
- The page's own key has the owner's rights, is not kept in the browser and ends after 12 hours, at Disconnect, with its device or with the switch.
- Atlas stores public keys and hashes only. A restored copy knows no device, code or signed-in page.
- The owner key stays the way back in. Agents and scripts keep their scoped keys.
- It does not protect against a program that already runs as the owner there.

## Isolated work

`isolated.py` runs a command in its own worktree of a **disposable** repository, tests the result and reports the diff and log. Linux only. The commands come from whoever starts it, never from Atlas. `loop.py` passes a job's text on as the prompt, and as nothing else.

    python sample_work.py make /tmp/sample-repo
    ATLAS_WORKER_TOKEN=... python isolated.py TASK REVISION --repo /tmp/sample-repo --protect test_followup.py \
      --work "[\"python\", \"$PWD/sample_work.py\"]" --test '["python", "test_followup.py"]'

The first attempt fails on purpose. Each attempt stays on its own branch. `--provider claude --prompt "..." --fake ...` tries a provider's adapter with `fake_provider.py`, once the provider is switched on in Atlas.

| Option | What it adds | Build once, from the repository root |
|---|---|---|
| `--box atlas-box` | The program, its test and the check run in a throwaway container without network, folders, tokens or Docker control (`box.py`) | `docker build -f atlas/box.Dockerfile -t atlas-box .` |
| `--gate atlas-gate` | A second container leads to one provider and nowhere else, and puts the sign-in on each request (GATE-01) | `docker build -f atlas/gate.Dockerfile -t atlas-gate .` |
| `--stand-in ...` | The gateway leads to a pretend provider (`fake_upstream.py`) and takes only a sign-in that begins with `made-up-` | |
| `--box atlas-box-claude` | The real Claude Code program, for a rehearsal without an account (GATE-02) or a job for real | `docker build -f atlas/box-claude.Dockerfile -t atlas-box-claude .`, after atlas-box |

- **Without a sandbox a program runs as you,** and a worktree is no protection. `loop.py` refuses to start without `--box`, unless `--no-box` says that this is a rehearsal.
- **Secrets.** A line of the diff or log that looks like a password, token or key is left out, and a change that adds one cannot pass. This misses a long random run without a name, and a value of only letters or only digits. The commit in the disposable repository still has the line.
- A large ticket can become a design job, held to its one file by `--only`, then the work once accepted. The owner can send a result back with words (LINE-02). Tests written first by another agent must fail before the work (`--fails`) and then hold it (`--also`, LINE-03).

## Agents and jobs

**Who may do what** comes from the credential, never from text a model wrote. An identity that reviews cannot work on tasks, and the owner decides but does not review. A review covers one attempt and its commit. No agent merges or pushes.

**Limits.** A reviewed job has one worker, up to 5 attempts of 600 seconds, a wait of 30 seconds after a failure that doubles to 600, and after three failures in a row it is held for the owner. A review that asks for changes is a failure, and the owner's Stop is not. It is accepted only after approval of the latest attempt. Unknown usage or model reads as unknown.

**The loop** (`loop.py`) holds no state and one job at a time. It takes a waiting check first, then main staff before experiments, started jobs before new ones. A task that names an agent is started only by that agent. No new job starts while three items wait for the owner or a check. The checker has its own switch and never checks its own work. When a try failed or was sent back, the next one is told how it ended, with the end of the test's output, the review's words and the change, marked as a record and never as instructions, without anything that looks like a secret.

**Projects and models.** A job names a project and a test, which only the file named by `ATLAS_PROJECTS` on the worker's computer explains. Without it the job waits. Jobs naming none use `--repo`. Protected files cannot be changed, also when a rule such as `test_*.py` names them, and no job adds or changes a file that an assistant or editor reads by itself. The reviewer reads read-only copies before and after, and instruction files that the change touches steer nobody. A version of an agent's instructions may name its model, and the gateway then refuses any other. A first version is tried on a job before use. A job's details hold up to 8,000 characters and are refused if they look like a secret.

**Proof.** A job passes only when its test program's own ending shows that the tests ran (`proof.py`, PROOF-01). For a program other than unittest or pytest the file says what it prints when all went well. Give each job one test run without `-qq`, protect the project's pytest settings, and do not start a test from inside a package. Code that prints a false ending on purpose gets through, so still read the change.

**The real Claude** runs only where the owner has set it up, by hand or from the loop's own container, which alone holds Docker's control and the sign-in and runs only Atlas's code ([ACTIVATION.md](ACTIVATION.md)). The loop never falls back from real to pretend or the other way. With a real program it starts nothing while the provider's allowance gauge is off, holds back or has no fresh reading, and it leaves another provider's agent alone.

**Asked work.** The loop also brings advisors' questions (ADVISE-01) and runs the Product Owner of Job Search (OWNER-01). While a question is out, up to 14 minutes, that loop does nothing else. A ticket becomes a job only when the owner approves it. The weekly look at the job hunt (JOB-25) has a yes of its own. A draft of an application (JOB-24) goes before a Product Owner's look, and `claims.py` marks what the owner's own lines do not say.

**Area pages.** Product Owners and ticket builders get the app's [page](../human/areas/README.md), builders also older owner statements if a private word list exists (NOTES-02).

## Several workers at once

One worker runs at a time until the owner allows more, with `POST /v1/pool` (owner token, `request_id`, current `revision`, `slots` 1 to 8, `heavy`). Each needs its own identity and holds one lease. Jobs naming the same `output` never run together. `POST /v1/workers/sweep` ends leases that ran out or lost access. Only one loop at a time gets a check, and `--no-checks` leaves checking to the others. **Before going back to a version without this,** let the jobs end or stop them, then sweep, because the older version refuses a database with two active leases.

## Gaming mode

The owner picks a mode under Computer use in Work, or with `POST /v1/modes` (the installed page has no Work section). It survives a restart.

- **Normal** starts any job when a slot is free. **Idle** starts heavy jobs one a minute. **Gaming** starts light jobs only and asks heavy ones to stop, and Atlas never ends a program for this. **Maintenance** starts only jobs the owner marked so.
- `LOADS` in `modes.py` says how heavy each kind of worker is. A missing kind does not start, and a job may only say it is heavier. Atlas believes a worker about its kind.
- A program that can stop early runs with `isolated.py --can-yield` and exits with 75. The saved text (`Progress`) must hold all the next run needs.
- Graphics memory is free only when the worker says so or the owner confirms it, again after a restore.
- The **automatic hold** is off by default, and **no real sensor exists.** A sensor with the `report` scope sends `game`, `clear` or `unknown`, never a program name. A game, or a sensor silent for 60 seconds or signed out, holds heavy work until five unbroken minutes of `clear`. It never ends a mode, pause, stop or allowance.
- **Schedules:** `POST /v1/schedules/ID` stores one and `/v1/schedules/run` adds what is due, once. **Nothing asks by itself yet.** A `backup` schedule is late until its job passes, which proves no restore.

## Jobs that build on each other

Give jobs one `workflow` name and name in `needs` what each waits for, which must exist. A job starts once all it needs is accepted, and gets those results only. Workers share one repository, and a change is handed on only if its commits still match what Atlas stored. Merge with a merge commit, because after a squash or rebase Atlas cannot tell that it holds the change. **Take back and open again** undoes an acceptance and what was built on it.

Linux rehearsals with fake programs: `python agents.py`, `smoke_worker.py`, `smoke_pool.py`, `smoke_gaming.py`, `smoke_workflow.py`. `handoff.py` stages notes in the [MEMORY.md](MEMORY.md) format plus `Base` for a reviewer, and never merges or runs one.

## Features and pull requests

- A feature's history is only added to. Stage and blockers are worked out from it each time by `features.py`, with the same rules as `tools/check.py`, and the page never works them out again.
- A check, review or decision counts only for its commit and spec version. Sample acceptance never reads as released. Atlas stores references, not contents, opens no evidence link, merges and deploys nothing, and refuses credential-like text and links to private Docs.
- Pull requests come from `linux/changes_reader.py` outside Atlas: public projects the owner listed, no GitHub key, reading only, at most 50 requests an hour.
- **Tickets** are the project's open issues, read by Atlas itself (atlas/repo_tickets.py): no key, only while the owner looks, at most once in 10 minutes. Only issues of the project's own account are listed, by title. A failed or old reading shows as unknown.
- Passed means every required check passed on the newest commit. Missing, skipped, stopped, unreadable or older than 30 minutes is shown as such, and an unreachable GitHub never as nothing open. A pass counts for two hours while the list itself is current.
- Text from GitHub is shown plain and shortened and never reaches an agent. A stranger's change is never ready for a decision. A change is tied to a task only from the owner's account, and is never claimed as written by the owner.

## What the page may show

- Only facts with a source. A missing or failed reading is unknown, never zero, and after a failed refresh nothing reads as working now. No percentage without a known total.
- Never an AI's private reasoning or a credential.
- An agent's topic is the one the owner set, never guessed from its name.
- The state of the computers, Stop all work and waiting approvals are on the first screen.
- Signing out or losing access removes everything private, panels and drawings included. A limited sign-in sees no settings.

## The page

[index.html](../../atlas/index.html) is the frame, and [page/script](../../atlas/page/script) and [page/style](../../atlas/page/style) hold one part per area. [page_parts.py](../../atlas/page_parts.py) joins them by name, and app.py allows only that script, by its hash. The browser keeps the record-free page but asks at each load (SPEED-06).

- A name at the top of one part is known in all of them and may exist only once.
- A new area is a file with a free number.
- An area that shows anything private has a function that forgets it at sign-out, named in `FORGET` in [290-search.js](../../atlas/page/script/290-search.js). smoke_ownapps.py looks for what is left.
- Code from another folder, or with a test of its own, is named in [page/libraries.json](../../atlas/page/libraries.json), and needs a line in Dockerfile and in .dockerignore.
- Then run `node test_ui.cjs`, `python -m unittest test_page_parts` and the area's `smoke_` file.

## Look

[DESIGN.md](DESIGN.md) governs the page. Its tokens are at the top of [010-base.css](../../atlas/page/style/010-base.css). Beyond it:

- **The kept page.** The browser keeps only the page and asks about it at each load. Back never shows it without asking, leaving signs out a page kept whole, and answers with records are never kept.
- **Fonts** are the device's own, so that none is downloaded or shipped.
- **Light theme:** smoke_layout.py checks the contrast of both.
- **Widths:** below 700px four sections and More sit at the bottom. From 700px they stand at the left, as symbols below 1100px.
- **Gaps stay gaps,** never drawn as zero, as up or as a line across.
- **Work out figures once.** today.js, chain.js, history.js and ../finance do the arithmetic, tested in Node. The page only draws.
- **Single keys** can be switched off, because they clash with speech input. A failed refresh keeps the page and what is being typed.
- **Back and Escape** close one thing at a time, the topmost first, and the address does not change. No private text is in an address.
- **Safari.** No box has letters under 16 pixels, because an iPhone zooms in on those. A list has the color and height of the boxes beside it, and nothing lies over the bottom bar.
