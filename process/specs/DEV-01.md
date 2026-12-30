# Atlas as a software development platform

*Last edited 30 December 2026.*

## DEV-01 v1

Owner request, 30 December 2026: use GitHub Actions for public repositories, build an own solution for private ones as part of Atlas, and write down the goals for Atlas as a software development platform. Baseline ebaecbf3a576. Refines CONTINUITY-01 (new work), DASH-01, POOL-01 and BOX-01. Proposed. Nothing described here is built unless this page says so.

**Outcome.** The owner says what should change, on the phone or the desktop, and follows it in Atlas from the idea to the running program: what was agreed, who is building it, whether its checks pass, and what needs a decision. It works the same way for every project, public or private.

### Goals

| # | Goal | What it looks like when it is met |
|---|---|---|
| 1 | One place to follow all software work | Open Atlas and see every project's open changes, their checks and what waits for the owner. What needs attention is first |
| 2 | Checks cost nothing extra | Public projects are checked by GitHub. Private projects are checked by Atlas on the owner's own computer |
| 3 | From a request to a finished change | A task written in Atlas becomes a branch, a checked change and a short summary to decide on |
| 4 | What was built is what was agreed | Each change is compared with its agreed outcome. A missing check is shown as missing, never as passed |
| 5 | Any AI provider | An agent can move between providers, and work continues when one reaches its limit |
| 6 | The computer stays safe and usable | Code runs in a throwaway sandbox. Heavy work waits while the owner plays |
| 7 | A new project starts ready | One step gives a project its repository, rules, checks and place in Atlas |
| 8 | Releases can be undone | The owner sees which version runs, approves an update, and can go back |

**What stays where.** GitHub keeps the code, its history, pull requests and issues. Atlas shows them, runs private checks and keeps their results. If Atlas or the desktop is lost, no code is lost and work can go on at GitHub.

### Where checks run

| | Public repository | Private repository |
|---|---|---|
| Runs on | GitHub's standard computers, free for public repositories | The owner's desktop, in Atlas's sandbox |
| Started by | GitHub, on each pull request | A small helper on the desktop, which looks for new commits |
| When the desktop is off | No effect | The check waits and says so. It never moves to paid minutes by itself |
| Result shown | At GitHub and in Atlas | In Atlas, with a pass or fail mark on the commit at GitHub |

Each project names one check command, such as `python verify.py`. Both places run that command, so a project can move from private to public without rewriting its tests.

**Rules**

1. Atlas never checks code from a public repository on the owner's computer. Anyone can propose a change to a public repository, and that change could run harmful code. No GitHub runner is registered on the desktop either.
2. Atlas asks GitHub whether the repository is still private before every check. If the answer is no, or does not come, nothing runs.
3. The code under test runs in a throwaway container with no network, key, folder of the computer or control over Docker, and with limits on time, memory and processor. This is the sandbox of BOX-01.
4. The key for GitHub stays with the helper. It covers named repositories only, can read code and pull requests, and can write nothing but the pass or fail mark. It is never in the sandbox, the logs or Atlas's database.
5. A result belongs to one exact commit, the main branch it was combined with, the command and the sandbox image. When any of them changes, the check runs again.
6. A check that was skipped, stopped or could not run is shown as that. It never counts as passed.
7. Private checks are heavy work in the pool of POOL-01. Gaming holds them, and the owner's stop ends them.
8. Merging, releasing, spending and settings at GitHub keep the approvals they have today.

**Reuse.** The sandbox (atlas/box.py), the pool, the tasks and the Development screen exist. What is missing is the helper that looks for commits, a record of results and larger sandbox limits per project. The alternatives:

- *GitHub's own runner on the desktop.* It is maintained and reads the same workflow files. It takes its work from GitHub, needs an internet connection while code is tested, and has to be kept apart from every public repository. GitHub lists it as free today. A charge per minute for private repositories was announced in December 2025 and then postponed, by [an outside account](https://www.runners.io/blog/does-github-charge-for-self-hosted-runners). It is the fallback if the helper grows beyond a small program.
- *Forgejo, Woodpecker or Jenkins.* Each is a second service to host, secure and back up, for a part Atlas mostly has.

Prices and rules change. [GitHub's billing page](https://docs.github.com/en/billing/concepts/product-billing/github-actions) was read as it stood on 29 December 2026. Read it again before P3.

### Known limits of private checks

- The sandbox has no network, so what a project needs is installed in its image beforehand. Building that image uses the internet and happens without any key present.
- The sandbox cannot control Docker. A check that builds or starts containers cannot run in it. It is listed as not run.
- Today's sandbox allows 768 MB of memory, one processor and 128 MB of files. Browser checks need more, set per project.
- GitHub can refuse a merge with failed checks in a private repository only on [a paid plan](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets). Without one, Atlas shows the change as not ready, and the assistants must follow that.
- A container is a strong wall and not a perfect one. Only code from the owner and the owner's assistants belongs in a private project.

### Phases

Each phase gets its own spec and small pull requests, and starts after the one before is accepted.

| Phase | What the owner gets | Needs the owner |
|---|---|---|
| P1 public checks | Atlas's public repository is checked at GitHub, each test once per pull request | Repository settings at GitHub |
| P2 see it | Real pull requests and checks on the Development screen, with their age, read only. Public projects first, which needs no key | A yes to let Atlas's helper ask GitHub |
| P3 private checks | The helper, results in Atlas and the mark at GitHub. Tried first with a pretend GitHub, then with one private project | The key, a yes for the helper on the desktop, and which project is first |
| P4 build from Atlas | A task becomes a checked change by an agent in the sandbox. This is where a real AI provider is first used | The go-ahead for a live provider (AG3) |
| P5 new projects | A starting template with rules, checks and a choice of public or private | A yes for each new repository |
| P6 releases | The running version of each app, an update after approval, and the way back | A yes for each release |

### Checks for this page and P3

1. DEV-1. The roadmap, the plain guide, SPEC.md and the register name these goals and link here, and none of them says a phase works before it does.
2. DEV-2. A public repository, one that became public, and one whose answer is missing are each refused before any of their code is fetched or run.
3. DEV-3. A hostile private commit finds no key, network, host folder or Docker control, and cannot change its own result. Its time and memory end at the limit.
4. DEV-4. A new commit is checked once and gets one result, also after a restart, a lost answer or two helpers. A newer commit replaces the waiting one, and an old result never counts for it.
5. DEV-5. With the desktop off, GitHub unreachable or Gaming on, the check reads as waiting with the reason and its age. It runs once afterwards.
6. DEV-6. Failed, skipped, stopped and not run each look different from passed, in Atlas and at GitHub.
7. DEV-7. The key can be withdrawn at GitHub and private checks stop with a clear message. Removing the helper leaves GitHub, Atlas and every repository working.

**Exclusions.** Hosting code in Atlas instead of GitHub, paid minutes, services for other people, building Windows or phone programs, and merging or releasing without the approvals of today.

**Rollback.** This page changes no behaviour, so revert its pull request. For P3, stop the helper and withdraw its key.
