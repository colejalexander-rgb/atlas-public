# Before a real provider may run

*Last edited 31 December 2026.*

## When the allowance is tight

Check each provider separately. Look at the reading time, reset, reserve and estimated work already started. If the forecast falls short, hold background work first. Keep local tests and manual review available. An unknown balance gives no basis for starting more unattended work. The gauge cannot guarantee how much a chat session will use.

Before a switch, save the tested commit and next failed check. Resume the same task only with an authorized provider and available allowance. Keep the separate reviewer and count retries against the original task. A switch never authorizes a paid call or an extra worker.


**Everything here is about agents.** The owner's own chat is separate: see [CHAT-01](../process/specs/CHAT-01.md). It gives agents no way to use an AI. A pause for ChatGPT holds both back.

**Almost everything is off.** Codex's own program cannot run. Atlas's pages start only fake_provider.py. Claude's own program can run in two ways, both in the sandbox, through the gateway, on a computer where the owner has put a subscription's sign-in into the gateway's folder and made the Docker network `atlas-gate-out`: a worker started by hand ([GATE-03](../process/specs/GATE-03.md)), and the loop with `--real claude`, once the owner has set it up as [The loop, by itself](#the-loop-by-itself) says ([TEAM-03](../process/specs/TEAM-03.md)). Without the sign-in and the network, which only the owner makes, nothing real starts. Turning on another provider (`LOOP` in atlas/ways.py) is a reviewed code change plus Cole's written yes, one at a time. No setting does it. Do this only after the process trial and the home installation are accepted.

Provider facts below were read on 28 December 2026 from the linked pages. They change often. Read the pages again on the day.

## For both

- [ ] Cole has named the provider, the account, the repository and an end date, in the decision log.
- [ ] Atlas, backup and restore have passed at home. The repository has no secrets and no route to deploy.
- [ ] A worker identity and a separate reviewer identity exist. Atlas refuses one identity for both.
- [ ] One worker, 5 attempts of 600 seconds, a wait of 30 seconds that doubles to 600, and a stop after 3 failures in a row.
- [ ] No API key is set in the environment. Atlas refuses to start work if one is, because work could be billed.
- [ ] Extra paid usage, credits and automatic top-up are off in the account itself. Atlas can notice a charge. It cannot prevent one.
- [ ] Interactive use comes first. Pause heavy jobs in Atlas before your own sessions, and do not start work when less than half of the allowance is left. Atlas's fuel gauge (atlas/fuel.py) can keep a share of the week free, but it is off by default and trusts only a reading less than an hour old. A reader can send them ([FUEL-03](../process/specs/FUEL-03.md)), once the owner has set it up. It takes off an estimate for each job since that reading. While agents run without a quiet day it cannot measure your own use, so set the share to keep with that in mind.
- [ ] One supervised run on a disposable repository, with the person watching. Compare the account's own usage page with Atlas's entry.
- [ ] A check by an agent is announced to Atlas first (atlas/checks.py), and the gauge shows it as a job.
- [ ] The checker's read-only flags have been tried with the real program (atlas/providers.py, `look`). For Claude Code they allow only the Read tool, which can still open files outside the folder. For Codex they are `--sandbox read-only`. Both come from the documentation of 29 December 2026.
- [ ] A change that asks the checker for approval has been tried. The change and the job's text reach it as files and it is told they are no instructions, but a real AI may still be misled. The owner always decides last.
- [ ] Every sign-in that may create jobs has been looked at. Agents read a job's text, so each of them can tell a real agent what to do. Cole chose this on 29 December 2026.
- [ ] It is known what the program does with signs such as `@file` or a leading `/` inside a prompt. Some programs read a file or run a built-in command for them.
- [ ] A stop during a check has been tried. The check ends within a few seconds. After work resumes it is done and paid for again. A verdict that was already there is kept and sent then.
- [ ] The loop runs with `--box`, never `--no-box`, and atlas/test_box.py has passed on the computer it runs on (BOX-01). The owner's token is never set where the loop runs.
- [ ] The sandbox has no network. A real program reaches its provider only through the gateway ([GATE-01](../process/specs/GATE-01.md)), which puts the sign-in on each request outside the sandbox. atlas/test_gate.py has passed on the computer it runs on, with the stand-in provider.
- [ ] The sign-in for the gateway is a file with the provider's name, alone in a folder outside every repository that only the person running the worker can read. `ATLAS_GATE_KEYS` names the folder. The sign-in is in no other setting of that computer.
- [ ] The projects that agents may work on are in one JSON file that only the person at that computer writes. `ATLAS_PROJECTS` names it. Each has its tests, what a test prints if its program is not unittest or pytest, the least number of tests that must run (`proof`), and the files no job may change. `python projects_here.py refresh NAME` makes the copy they work from, with no way back to its source (TEAM-01).
- [ ] Allowing a real provider through the gateway is the same reviewed code change as allowing its program: its row in atlas/gate.py names the network its gateway leaves by and what its sign-in looks like, beside its line in `REAL` in atlas/providers.py, with Cole's written yes. The change gets a second reader, because it decides where a sign-in may go. Claude has both since GATE-03. Codex has neither.
- [ ] The rehearsal of the real program has passed for the version that will run ([GATE-02](../process/specs/GATE-02.md), `ATLAS_NEEDS_CLAUDE=1 python -m unittest test_gate`). It shows without an account that the program accepts the placeholder, which requests it sends, that the gateway's reader lets them out, that a long answer arrives whole and that Atlas reads its output.
- [ ] The first supervised run has shown what only an account can: that Anthropic takes the real sign-in through the gateway, what a real model's requests add, and that the account's usage page shows the subscription paid and agrees with Atlas's entry. The program's output cannot show who paid there: it only knows the placeholder.
- [ ] The person knows what the gateway does not limit: it counts requests, 400 for each command of a job, not the allowance they use, and it writes down the model without choosing it. It reads what a request asks the provider to do, not what the request says, so whatever the job's files hold can reach the provider's account. The fuel gauge and the time limit of a job cover that.
- [ ] The computer's Docker has room for one sandbox and its gateway beside whatever else runs there. Their ceilings are 768 MB and 512 MB. In the rehearsal the real program used about 140 MB for a small turn and the gateway about 35 MB, but a job's own tests and a long conversation need more.
- [ ] The person knows what a sandbox does not cover: an accepted change is as good or bad as its review, and a container shares its kernel with the other containers of the same Docker.
- [ ] The repository's test passes on a fresh copy of the commit ([BOX-02](../process/specs/BOX-02.md)). See the next heading if it needs a file that Git ignores.
- [ ] The emergency stop below has been tried during that run.

## When a test needs more than the commit

Since BOX-02 the test of a job runs in a new folder that holds the files of the recorded commit and nothing else. It has no Git history, no ignored file, no submodule's contents and nothing that the job left in its home folder. Files arrive exactly as they are stored: line endings are not converted and Git LFS files are the small pointer text. A repository whose test needs more does one of these:

- **Made files**, such as a build or generated code: let the test command make them first, for example `--test '["sh","-c","make build && make test"]'`.
- **Installed packages**, such as `node_modules` or a virtual environment: put them into the sandbox image, outside the job's folder. The sandbox has no network to fetch them. Without a sandbox, install them on the computer outside the repository.
- **Test data or settings** that Git ignores: record them in the repository if they hold no secret, or let the test make them.
- **Your own ignore list** in `.git/info/exclude`: a job no longer reads it. Put the lines into the repository's `.gitignore`, or such files become part of the change.

A change of more than 4 million characters cannot pass, because it is not searched for keys. Neither can one whose search takes more than 20 seconds or the rest of the job's time. Split such a job, or make large files in the test command.

An agent that checks gives no verdict on a change with a picture or another file that is not text. After three tries the job waits for a person. A result from before 31 December 2026 that did not show all it changed is not handed on to the next job: open that job again.

## Claude Code

| Question | Answer |
|---|---|
| Runs without a person? | Yes, with `claude -p` |
| Does a subscription cover it? | For now. A plan sign-in draws on the plan's own limits. A planned separate credit was announced and then paused ([Claude Help Center](https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan)). Check for a change before each trial |
| What must stop work | The limit is reached, extra usage is on, or the output does not show that the subscription paid. Atlas then pauses Claude until the owner resumes it |
| Still to prove | The real output format, the sign-in check, and what the program does at the limit |

- [ ] The help page still says plan sign-ins cover `claude -p`.
- [ ] `claude auth status` names the subscription, not a key. Behind a gateway the program holds a placeholder and says only that it is signed in by a token (Claude Code 2.1.358). Atlas accepts that there and nowhere else.
- [ ] The sign-in for the gateway was made with `claude setup-token`. It lasts a year, is tied to the subscription and is shown once ([authentication](https://code.claude.com/docs/en/authentication), read 30 December 2026). It goes into the gateway's file and nowhere else. Revoke it in the account's settings when the trial ends.
- [ ] The gateway refuses a file whose sign-in does not begin `sk-ant-oat01-`. An ordinary paid key begins otherwise, so it is kept out. Other kinds of sign-in begin the same way, so the beginning does not show who pays: that Cole made it with `claude setup-token` on the subscription's account does, and the usage page after the run. Behind a gateway the program holds only a placeholder, so neither its sign-in check nor its output can tell a subscription's sign-in from a paid key in the file. That beginning is as public reports give it. If the real one looks different, nothing starts: stop, and change the pattern in a reviewed change. Never work around it.
- [ ] Only `api.anthropic.com` is let through, for `POST /v1/messages` and `POST /v1/messages/count_tokens` and nothing under them ([network](https://code.claude.com/docs/en/network-config), read 30 December 2026). Sign-in, updates and extra reporting go to other addresses and stay blocked. A request that asks Anthropic to search or fetch the web, call another server or run a tool on its side is refused, so the program's own web tools will not work in a job. In the rehearsal (Claude Code 2.1.358) the program also asked Anthropic for its settings and policy limits, was refused and carried on. The first real run on 30 December 2026 went the same way: three requests let through, those two refused.
- [ ] Before the run, what a request may hold was compared with Anthropic's [messages reference](https://platform.claude.com/docs/en/api/messages) again. `anthropic_messages` in atlas/gatekeeper.py refuses each part that asks for more than an answer, and `KNOWN` and `FIELDS` name only parts that someone has looked at. The reader checks which parts and fields a request has, not the shape of every value inside a field. The second reader found no documented value that asks for more than an answer. Requiring plain text where the reference does is a cheap hardening to do first.
- [ ] It is decided which models a job may ask for. The gateway writes the model down and does not limit it, and Anthropic's [model page](https://code.claude.com/docs/en/model-config) says some models can be billed to usage credits on some plans. Credits are off in the account, and the gateway refuses the fast speed, which is paid for apart.

### The first job, by hand

Only with Cole's written yes for this run, and with Cole watching. Every box above is ticked first. All of it happens in the Linux place where the worker runs, with Docker.

1. Build the three images from the commit that will run, and pass `ATLAS_NEEDS_BOX=1 ATLAS_NEEDS_CLAUDE=1 python -m unittest test_gate` there.
2. Make the way out, once: `docker network create atlas-gate-out`. Atlas never makes it.
3. Cole, and nobody else, runs `claude setup-token` on the subscription's account and puts what it shows into a file named `claude`, alone in a folder outside every repository. So that nobody else can read it at any moment and it stays out of the shell's history: `umask 077`, then `mkdir FOLDER`, then `cat > FOLDER/claude`, paste, Enter, Ctrl-D. It never goes into a chat, a setting or a command line.
4. Switch Claude on in Atlas. Give the shell a worker's token without typing it into a command: `read -rs ATLAS_WORKER_TOKEN`, paste, Enter, then `export ATLAS_WORKER_TOKEN ATLAS_GATE_KEYS=FOLDER`.
5. Start one job on a disposable repository, without `--fake` and `--stand-in`:
   `python atlas/isolated.py TASK REVISION --base URL --repo PATH --box atlas-box-claude --gate atlas-gate --provider claude --prompt "..." --test '["..."]'`
6. Read the attempt's log in Atlas: how many requests the gateway let out and which it refused. Compare the account's usage page.
7. Afterwards switch Claude off in Atlas, remove the file, revoke the sign-in in the account's settings and `docker network rm atlas-gate-out`. Until the next written yes, that computer runs nothing real again.

Two helpers in `install/first-job` do steps 3 to 6 as scripts, and Atlas itself never calls them. `make_signin.py` runs `claude setup-token`, hands the owner the address to open, takes the one-time code and writes the sign-in into its file without ever showing it. Only the owner types that code in: an assistant does not enter a sign-in code for them. `first_job.py` starts a disposable Atlas and a disposable repository and runs one small job.

The first run was on 30 December 2026, once, on a disposable repository ([note](../docs/history/handoffs/first-job-20261231.md)). It passed. It ticks no box above: the boxes are for agents that run unattended.

### The loop, by itself

[HOST.md section 15](../HOST.md#15-let-agents-work-with-claude) has the owner's steps. `install/connect_agents.py` does them, asks before the last one and takes everything back with `--off`. Cole asked for this on 31 December 2026 without a trial week first. The sign-in, the last yes and each result stay Cole's.

Nothing real starts while one of these is missing: the container `agents` (atlas/compose.agents.yaml), the network, the sign-in, the switches of Claude and of each agent in Atlas, and the allowance gauge, switched on and with a reading less than an hour old. The loop goes by the gauge even though Atlas itself lets agents run without it.

The container `agents` holds Docker's control, because it starts the sandboxes. Whoever has that can do anything with Docker on that computer. So it runs only Atlas's own code, taken from the image of the Atlas beside it, and an agent's program and tests run in sandboxes without it. It keeps the sign-in in a volume that Atlas's container and the backup never see, and mounts it to read only. An agent may not change the tests, the rules or the files that keep it in its sandbox (`ATLAS` in atlas/agents_home.py names them).

What an agent makes stays in Atlas as a change to read. Nothing sends it to GitHub, merges it or installs it.

## Codex

| Question | Answer |
|---|---|
| Runs without a person? | Yes, with `codex exec` |
| Does a subscription cover it? | It can reuse a ChatGPT sign-in, but OpenAI [recommends an API key for automation](https://learn.chatgpt.com/docs/non-interactive-mode) and calls the ChatGPT sign-in an advanced case. A key is paid per use, which this plan excludes |
| What must stop work | The limit is reached, credits are requested, or the usage is missing from the output. Atlas then pauses Codex |
| Still to prove | Whether the account's terms allow this use, the output format, and the sign-in check |

- [ ] Cole has decided whether a ChatGPT sign-in is acceptable for unattended runs, given that recommendation. The default is no: use Codex by hand.
- [ ] `codex login status` names ChatGPT, not a key. Its saved sign-in file is treated like a password.
- [ ] Work runs with `--sandbox workspace-write` and nothing wider.

## Emergency stop

1. Press **Stop all work** in Atlas. It ends the running attempt, refuses every scoped identity and cancels approvals.
2. Switch the provider off in Atlas and revoke the worker identity.
3. On the computer, look for a leftover `claude` or `codex` process and end it. If the worker itself was killed, a program it had started can keep running until its own limit. Atlas refuses its result.
4. Sign the program out, or revoke its session in the provider's account settings.
5. Check the account's usage page before resuming.

## Doing it by hand

This always works and needs no worker. Atlas still keeps the history and still insists on a separate review.

1. Read the task in Atlas. `agents.handoff` writes the five lines for the shared folder.
2. Do the work in an ordinary session. Push a branch.
3. Record the attempt with `POST /v1/tasks/TASK/attempt`, giving the commit, using an identity with the task scope.
4. The other assistant reads the diff. Its reviewer identity sends `POST /v1/tasks/TASK/review` with the attempt number, the same commit and its verdict.
5. The owner accepts, or lets a held task continue.

## Rehearse

`python atlas/agents.py` runs twelve scenes with fake programs: a full cycle with a failed test and a requested correction, early acceptance refused, three failures, used-up allowance, two crashes with a restart of Atlas, a cancellation, a revoked worker, work held for the fuel gauge, an agent that shifts to its other provider, the totals and a handoff. It proves the rules. It proves nothing about a real provider.
