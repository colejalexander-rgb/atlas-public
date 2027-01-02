# Atlas itself

*Last edited 2 January 2027.*

## What it is for

Atlas is the one page that holds your apps, shows what is running and manages work by AI agents. This page covers what is not one app: signing in, Status, updates, backups, agents and development. Its aims are the [five goals](../GOALS.md#five-goals).

**What good looks like**

- [Atlas 1.0 is finished](../GOALS.md#when-atlas-10-is-finished) when its seven points are true.

## What works today

[Using Atlas](../2-Using-Atlas.md) says what each part does, and [At home](../3-At-Home.md) what runs without you.

## What is next, in order

The [roadmap](../ROADMAP-STATUS.md#what-is-next) holds the order.

## What you decided

| Date | Decision |
|---|---|
| 1 Jan 2027 | What Atlas knows is kept in GitHub or the private memory, where every assistant can read it |
| 1 Jan 2027 | Updates install without asking, after the checks and a backup. [Some still wait](../3-At-Home.md#updates) |
| 28 Dec 2026 | Every agent can move to another AI provider |

## What bothers you

Finance and Job Search take about a second or more to open ([issue 236](https://github.com/colejalexander-rgb/atlas-public/issues/236)).

## Open questions

- Is anything on the page hard to use?

## For whoever builds it

**Which file does what**

- `atlas/app.py` starts the service. MODULES names every module with tables or routes, and LOOPS those that run by themselves.
- `atlas/core.py` holds identities, sign-in checks, tasks, the overview and `mutate`, through which changes are written once.
- `atlas/storage.py` opens the one SQLite file, one write at a time.
- `atlas/page_parts.py` joins `atlas/index.html` with the parts in atlas/page, and `atlas/sections.py` says which sections a sign-in is offered.
- `atlas/recovery.py` makes a restored copy without sign-ins and says which tables are reset or kept.
- `atlas/follow.py` tells the updater whether it may update, and `atlas/whatsnew.py` what changed since the owner last looked.
- `atlas/app_notes.py` shows these pages in Atlas and hands them to its agents.
- `atlas/loop.py` keeps the agents working, one step at a time.
- `atlas/test_core.py` tests the core, and `atlas/test_modules.py` fails when a module is missing from `atlas/app.py`.

**What must stay true**

- Records are read or changed only with a sign-in that has the scope for it. What is the owner's alone is refused to all others.
- A change normally goes through `mutate` with a request ID, so a repeat is not done twice. Requests with a secret differ.
- Outside connections wait until the owner switches them on or presses. Their keys and sign-ins stay out of the database.
- Text that looks like it carries a credential is refused in shared notes.
- A restored copy comes back with sign-ins removed, and each new table is listed as reset or kept.
- The installed page shows only real things: practice parts are left out when ATLAS_PRACTICE is off.
- What each service uses (SERV-06) is read without rights and shown to the owner only. A name loses its part after @, history takes 200 names a day and stays in backups. Disk counts real drives, and network only tells containers apart. Containers' names and disk space need the owner's yes to a program run as administrator.
- A merge to main is a deployment. A change the owner can see adds a note in atlas/whats-new.
- The repository is public: no host data, credentials, personal exports or facts about the owner.

For the technical side, see [how Atlas is built](../../ai/ARCHITECTURE.md) and [its parts](../../ai/atlas.md).
