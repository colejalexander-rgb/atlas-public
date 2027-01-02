# Atlas

*Last edited 2 January 2027.*

Atlas is one private web page for its owner's apps, home services and software work. Until 30 December 2026 it was called Relay.

It runs in Docker on a Linux server at home. The Atlas on the Windows desktop is switched off and kept only as the way back, and the older apps it replaces are switched off. The code is tested on made-up data.

## What each folder holds

| Folder | What it holds |
| --- | --- |
| [docs/human](docs/human) | **Everything for people to read**: guides, goals, roadmap and home checklist |
| [docs/ai](docs/ai) | What assistants work from: rules, specs, notes and details |
| [atlas](atlas) | The page, the service behind it and the agents |
| [apps](apps) | The rules of each app |
| [home](home) | Home Assistant, Pi-hole and a watcher for other computers |
| [install](install) | Backup, restore, updates and setup |
| [linux](linux) | Reporters and checks for a Linux computer |
| [tools](tools) | Checks on this repository and a template for new projects |

## Where to start

| What you want | Start here |
| --- | --- |
| Read about Atlas without being a programmer | [The guides][human] |
| Set it up at home | [HOME.md](docs/human/HOME.md) |
| Know what it is for and what comes next | [Goals](docs/human/GOALS.md), [roadmap](docs/human/ROADMAP-STATUS.md#what-is-next) |
| See what is built and what it waits for | Run `python tools/status.py` |
| Change the code, or go on after a usage limit | [Rules](AGENTS.md), [how a change is delivered](docs/ai/DEVELOPMENT.md) |
| Understand the parts | [Architecture](docs/ai/ARCHITECTURE.md), [the portal](docs/ai/atlas.md) |
| Install, back up, restore, go back | [HOST.md](docs/ai/HOST.md) |

## Try Atlas

Set `ATLAS_OWNER_TOKEN` privately to a fresh random value of at least 32 characters. Keep it out of Git. From the repository root, with Docker:

    docker compose up --build -d
    docker compose ps

Open http://127.0.0.1:8876 on the same computer. Under Workspace enter the token and press Connect / refresh. The practice screen needs no sign-in, so keep the port on loopback. `docker compose down` stops it and keeps the data.

Without Docker, in the atlas folder: `python -m uvicorn app:app --host 127.0.0.1 --port 8876`. This makes a separate atlas.db there. Stop with Ctrl+C.

## Verify

With Python 3.12 in a virtual environment, and Node 24:

    python -m pip install -r atlas/requirements.txt
    python verify.py

It runs the checks in a temporary folder and says how many passed, without the Docker checks. `--part 2/3` runs one share. `--browser` adds the browser checks and needs Playwright and `CHROMIUM_PATH`. The check in Safari's engine also needs `WEBKIT_PATH`, the pw_run.sh of Playwright's WebKit. It does not replace a look on a real iPhone.

GitHub runs these and the Docker checks on each pull request, without the encrypted restore rehearsal. The repository variable `ATLAS_CI_ENABLED` switches them.

Images, CI actions and packages are pinned. GitHub [proposes newer versions](docs/ai/DEVELOPMENT.md#update-proposals), and nothing changes until one is merged. Some files are copied between packages: edit the original, then run `python tools/copies.py --write`.

This repository starts from a snapshot of December 2026. Older numbers and commit IDs belong to a private archive. No license is granted yet: you may read the code, but reuse needs permission.

[human]: docs/human/README.md
