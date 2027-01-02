# Atlas

*Last edited 1 January 2027.*

Atlas is one private web page for its owner's apps, home services and software work. It continues the software the owner developed before and is the base for what comes next. Until 30 December 2026 the page was called Relay.

It runs in Docker on the owner's Windows desktop and can move to another Windows or Linux computer. The older apps and their data stay separate until each replacement is proven. The code is tested on made-up data.

## What each folder holds

| Folder | What it holds |
| --- | --- |
| [docs/human](docs/human) | **Everything for people to read**: the guides, the goals, the roadmap and the home checklist |
| [docs/ai](docs/ai) | What assistants work from: rules, specs, status, notes and the details of each part |
| [atlas](atlas) | The portal: the page, the service behind it and the agents |
| [apps](apps) | The rules of each app: Finance, Job Search, GigCheck, Burble and smaller ones |
| [home](home) | Home Assistant, Pi-hole and a watcher for other computers |
| [install](install) | Programs for the Windows computer: backup, restore, updates |
| [linux](linux) | The same for a Linux computer |
| [tools](tools) | The checks on this repository and a template for new projects |

## Where to start

| What you want | Start here |
| --- | --- |
| Read about Atlas without being a programmer | [The guides][human] |
| Set it up at home, in one order | [HOME.md](docs/human/HOME.md). The first command only reads |
| Know what it is for and when it is finished | [Goals](docs/human/GOALS.md) |
| See what comes next | [Roadmap](docs/human/ROADMAP-STATUS.md#what-is-next) |
| See what is built and what it waits for | Run `python tools/status.py`, or read the top of its [spec](docs/ai/specs) |
| Check a result against what was agreed | [SPEC.md](docs/ai/SPEC.md), [docs/ai/specs](docs/ai/specs) |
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

It runs the checks in a temporary folder and says how many passed. Docker is not part of it. `--part 2/3` runs one share. `--browser` adds the browser checks and needs Playwright and `CHROMIUM_PATH`. The check in Safari's engine also needs `WEBKIT_PATH`, set to the pw_run.sh of Playwright's WebKit. It does not replace a look on a real iPhone.

GitHub runs these and the Docker checks on each pull request, without the encrypted restore rehearsal. The jobs portable, docker and browser pass only when all their shares did. The repository variable `ATLAS_CI_ENABLED` switches them.

`python atlas/acceptance.py` rehearses the whole run on sample data and says for each line whether it was a simulated pass, blocked or failed.

Images, CI actions and Python packages are pinned. GitHub [proposes newer versions](docs/ai/DEVELOPMENT.md#update-proposals), and nothing changes until one is merged.

Some files are copied between packages. Edit the original, then run `python tools/copies.py --write`.

This repository starts from a snapshot of December 2026. Older pull request numbers, issue numbers and commit IDs belong to a private archive. No license is granted yet: you may read the code, but reuse needs permission.

[human]: docs/human/README.md
