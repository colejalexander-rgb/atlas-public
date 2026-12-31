# Atlas

*Last edited 31 December 2026.*

Atlas continues all software developed by the owner and hosts future development and experiments. Its web page is the portal, called Relay until 30 December 2026. [Acceptance criteria](SPEC.md#continuity-01-v1) define when a legacy workflow can retire.

**What Atlas should make easier.** Open it on a phone to see which application needs a follow-up, whether a shift covered the drive back, or which home service needs attention. Use the desktop to inspect the numbers or recover a failed job. These are goals for the sandbox.

**The goals** are in [GOALS.md](GOALS.md). **What comes next:** make Atlas safe to rely on and useful every day for Job Search and Finance. The [roadmap](ROADMAP-STATUS.md#what-is-next) has the detail.

| What you want to do | Start here |
| --- | --- |
| Decide what deserves time next | [Open work](ROADMAP-STATUS.md#what-is-next) |
| See what Atlas is for, and when it is finished | [Goals](GOALS.md) |
| Check a result against the original idea | [Acceptance examples](SPEC.md) |
| Continue a coding task after a usage limit | [Resume instructions](AGENTS.md) |
| Prepare a real device | [Home checklist](HOME.md) |


**At home, start with [HOME.md](HOME.md).** It has the one order to follow on the desktop, the first command, which only reads, and how Atlas stays movable.

**Not a programmer?** Read the [Human Read-Me][human] for how it works, what is done and what comes next.

Atlas contains the portal and the companion packages in the source map below. It is tested on sample data. It can keep a copy of the owner's Finance, Job Search and GigCheck records. Finance can then update itself from the bank and Job Search can fetch new postings, each once the owner switches it on. It is made for the owner's Windows desktop and stays portable to another Windows or Linux computer with Docker. The older Windows apps and their databases remain separate until each replacement is proven.

## Verify

Use Python 3.12 and Node 24 with an isolated Python environment activated.

    python -m pip install -r atlas/requirements.txt
    python verify.py

The runner checks the copied files and runs its gates in a temporary directory, and says how many passed. `--part 2/3` runs one share of them. Atlas's unit tests run twice, with and without the private host name set. For Chromium with Python Playwright installed, set CHROMIUM_PATH to its executable and run python verify.py --browser. The browser checks use temporary servers. One walks through the main workflow. One checks the follow-up groups in Job Search. One checks the development features. One checks loading, offline, stale and refused states. One opens every section at four widths in both themes and checks fit, contrast, labels, button size and keyboard use. One opens every section and app at iPhone size in WebKit, the engine of Safari. It runs here only with WEBKIT_PATH set to the pw_run.sh of Playwright's WebKit, and it does not replace a look on a real iPhone. Hosted CI is on since 28 December 2026, by Cole's decision. On each pull request it divides the portable, Docker and browser checks over several computers. The jobs named portable, docker and browser each pass only when all their shares did. The repository variable ATLAS_CI_ENABLED switches it.

`python atlas/acceptance.py` rehearses the roadmap's end-to-end run and prints each line as a simulated pass, blocked or failed. [ROADMAP-STATUS.md](ROADMAP-STATUS.md) says what comes next, and [process/STATUS.md](process/STATUS.md) what is built and what it waits for.

## Try Atlas

From the repository root set ATLAS_OWNER_TOKEN privately to a fresh random value of at least 32 characters. Keep it out of source control. With Docker Compose supporting include, run docker compose up --build -d then docker compose ps. Open http://127.0.0.1:8876 on the same machine. Under Workspace, enter the token and select Connect / refresh. Then open Apps and select Check sample workflows. The original practice screen is unauthenticated. Keep the port on loopback.

Without Docker, change into the atlas folder inside the repository and run python -m uvicorn app:app --host 127.0.0.1 --port 8876. This creates a separate local atlas.db. Stop with Ctrl+C. For Compose use docker compose down and retain the named volume.

## Pinned versions

The container base image, the CI actions and every Python package are pinned, so a rebuild gives the same result. Pins do not update themselves. GitHub [proposes newer versions](DEVELOPMENT.md#update-proposals) as pull requests, once a month or once a quarter, and nothing changes until one is merged. To do it by hand, `docker buildx imagetools inspect python:3.12-slim` prints the current image digest, and atlas/requirements.in says how to refresh packages.

## Source map

[ARCHITECTURE.md](ARCHITECTURE.md) maps the services, their data and what to simplify next.

- atlas contains the portal: the API, touch interface, worker, revision checks and recovery utility.
- jobs owns the synthetic tracker. gigcheck owns shift math. finance owns the ledger. bridge checks exports against both. Some files are copied between packages. Edit the original, then run python process/copies.py --write.
- experiments holds the income ideas, their rules for stopping, and the paper test for retail arbitrage.
- sdr decodes sample weather alert audio. media imports sample files through quarantine.
- home contains simulated Home Assistant packages. monitoring is a standalone dashboard. host-readiness contains a Windows inventory script. parked contains deferred project fixtures.
- install prints a read-only plan for the Windows desktop, backs up the installed copy and rehearses an installation on made-up data.
- migration holds a record per app and a script that proves nothing was lost in a move.
- template starts a new project with its rules and checks. Each project then lives in its own repository.
- network holds the Pi-hole compose file and its install and rollback guide. It never starts with the rest.
- linux, called laptop until 30 December 2026 and in older specs, holds what Atlas needs on a Linux computer: status reporters, encrypted backups, a read-only check and a setup guide. It keeps Atlas portable. Of these, the desktop uses only the pull request reader.
- process holds the specs, the [list of what is built and open](process/STATUS.md), the memory protocol and the checks on them. [DEVELOPMENT.md](DEVELOPMENT.md) describes how a change is delivered.
- docs/history holds superseded status text and the notes of finished work. It is not current.
- Component handoffs describe their original snapshots. SPEC.md governs integration. Release candidates use a reviewed commit and a version tag after acceptance. Revert code separately from data.

## Review and recovery

See [HOST.md](HOST.md) for private Tailscale Serve configuration, scoped testing, sanitized restores, migration gates and rollback. Private mode disables the practice routes. The component handoffs predate this review.

[human]: Human%20Read-Me/README.md

## Earlier history

This repository starts from a snapshot taken in December 2026. Pull request numbers, issue numbers and commit IDs from before then belong to a private archive, so they cannot be looked up here. No license is granted yet: you may read the code, but reuse needs permission.
