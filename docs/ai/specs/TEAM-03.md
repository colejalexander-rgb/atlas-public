# The real Claude in the loop

*Last edited 1 January 2027.*

*State: installed. Waits for more real jobs than the first.*

## TEAM-03 v1

31 December 2026. On 31 December the owner read what is left before agents are useful, and answered: skip the trial week, full steam ahead. This prepares the connection, switched off. It refines GATE-03 and TEAM-01 and needs PROOF-01. The sign-in, the installation and the first run stay the owner's own steps at the computer. Owner acceptance is pending.

**Outcome.** On a computer that its owner has set up in one sitting, Atlas's loop gives small jobs to the real Claude Code program: a Software Developer does them and a Code Reviewer reads them. The same loop and the same sign-in bring advisors' questions and what Product Owners read. Everywhere else, and until that sitting, nothing real starts.

**Starting point.** Code: b505118c4562 with PROOF-01. The loop refuses every provider's own program (`LOOP` in atlas/ways.py is empty). One real job ran by hand. Nothing keeps a loop running on the owner's computer.

**Five locks, each the owner's own**

| Lock | Where |
| --- | --- |
| The Compose file `atlas/compose.agents.yaml` is named beside the others | the computer |
| The Docker network `atlas-gate-out` exists | the computer |
| The sign-in from `claude setup-token` is in its file | the computer |
| Claude and each agent are switched on | Atlas |
| The allowance gauge for Claude is switched on and has a fresh reading | Atlas |

**Rules**

- `LOOP` names Claude. The loop still needs `--real claude`, a sandbox image and a gateway image, and checks all of it before it claims a job. Codex stays off.
- A loop with a real program starts no job, check, question or Product Owner while the gauge for that provider is switched off, holds back or has no fresh reading. The pretend loop is as before.
- An agent whose provider this loop was not started for is left alone, and the loop says so. It neither claims its job nor uses up a check.
- The loop lives in a container of its own, `agents`. It holds Docker's control, because it starts the sandboxes. That is as much as an administrator of Docker has, so it runs only Atlas's own code, and no agent's program or test ever runs in it.
- It runs exactly the code of the Atlas that runs beside it, taken from that container's image. After an update or a way back it takes the other code by itself.
- It builds the sandbox and gateway images from that same code when their files have changed.
- It starts with whatever is missing and says what, instead of ending. So a missing sign-in never makes an update of Atlas fail.
- The sign-in lies in a Docker volume of its own that only this container mounts, to read only. Atlas's own container, the backup and the page never have it.
- For the project Atlas the protected files are named by a rule for the names of files, such as every `test_*.py`, and worked out from the copy, so that a new test on main is protected too. A job may not add a file that such a rule fits either, except a test, and no job may add or change a file that an assistant or an editor reads by itself (SAFE-06).
- Reading the allowance (FUEL-03) needs a sign-in of its own, Claude Code's on the computer itself. The loop's may only ask Claude and cannot see the figures.
- An agent's first version must be tried on a job before it is in use, as before. The first job is such a trial, and every result waits for the owner.
- Setting up is one program, `install/connect_agents.py`, run by the owner. It says each step before it does it, can be run again, and `--off` takes everything back. It never shows or keeps the sign-in, and the owner types the one-time code.

**Memory.** Docker needs 4 GB on that computer: Atlas and what is beside it use about 0.9 GB, one sandbox with its gateway may use 1.25 GB, the loop 0.5 GB while it copies a project and 0.1 GB otherwise, and an update of Atlas needs 0.5 GB for its trial. The setup refuses less than 3.5 GB.

**Reuse.** Docker's own command line and the sandbox, gateway and loop that exist. No new package.

**Affected files.** New: atlas/agents_home.py, atlas/agents_signin.py, atlas/agents.Dockerfile, atlas/agents-start.py, atlas/box-atlas.Dockerfile, atlas/compose.agents.yaml, install/connect_agents.py, install/Connect-Agents.cmd, install/agents/, their tests. Changed: atlas/ways.py, loop.py, projects_here.py, follow.py, fake_upstream.py, install/allowance_reader.py, atlas/Dockerfile, .dockerignore, install/updater.py, the workflow, ACTIVATION.md, HOST.md, README.md.

**Exclusions.** No sign-in, real run or change on the owner's computer in this change or its tests. No Codex. No key for GitHub: a result stays in Atlas until a person takes it over. No merging. No new permission for an agent.

1. REAL-1. The loop takes Claude's own program with a sandbox, a gateway, the network and a sign-in of the right kind, and refuses with any of them missing, before a claim. Codex is refused. Test: atlas/test_ways.py.
2. REAL-2. The gauge. With a real program and a gauge that is off, stale or holding back, nothing is claimed, checked, asked or announced, and the loop says why. Test: atlas/test_real_loop.py.
3. REAL-3. Another provider's agent is left alone by a real loop, without a claim or a used check. Test: atlas/test_real_loop.py.
4. REAL-4. The whole way. The loop, with the real program against a stand-in that plays Anthropic, does a job and has it checked. Both read as rehearsed and not as real. Test: atlas/test_gate.py.
5. REAL-5. The home. It waits and says what is missing, takes the code of the Atlas beside it, takes the other code after a change, builds images only when their files changed, and ends what runs when it is stopped. Test: atlas/test_agents_home.py, and with real containers install/test_agents_docker.py.
6. REAL-6. Protected by name. A changed test file is refused, also one that came to main after the list was written. A rule that fits no file is refused. Test: atlas/test_projects_here.py.
7. REAL-7. The settings. The Compose file joins the installed ones, gives Docker's control and the sign-in to `agents` alone, and changes nothing about Atlas's container. Test: home/test_compose.py.
8. REAL-8. The setup. Run twice it makes nothing twice. It stops with plain words at each thing that is missing, never prints a token or the sign-in, starts nothing real before the last yes, and `--off` ends the loop, removes the sign-in and switches Claude off. Test: install/test_connect_agents.py.

**Not shown by any test.** That a real account behaves as the stand-in does, who is billed, and Docker Desktop on Windows.

**Rollback target.** `--off`, then revert the implementation commits. No stored data changes.
