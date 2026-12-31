# Before a real provider may run

*Last edited 31 December 2026.*

This is about agents. The owner's own chat is separate ([CHAT-01](../process/specs/CHAT-01.md)) and gives agents no way to use an AI. A pause for ChatGPT holds both back.

**Almost everything is off.** Atlas's pages start only fake_provider.py, and Codex's own program cannot run. Claude's own program can run in two ways, both in the sandbox, through the gateway, on a computer where the owner has put a subscription's sign-in into the gateway's folder and made the Docker network `atlas-gate-out`: a worker started by hand ([GATE-03](../process/specs/GATE-03.md)), and the loop with `--real claude`, once the owner has set it up as [The loop, by itself](#the-loop-by-itself) says ([TEAM-03](../process/specs/TEAM-03.md)). Without the sign-in and the network, which only the owner makes, nothing real starts. Another provider (`LOOP` in atlas/ways.py) is a reviewed code change plus Cole's written yes, one at a time, after the process trial and the home installation are accepted. No setting does it.

Provider facts below were read in December 2026 and change often. Read the linked pages again on the day.

## When the allowance is tight

Check each provider separately: reading time, reset, reserve and work already started. If the forecast falls short, hold background work first. An unknown balance is no basis for more unattended work. Before a switch of provider, save the tested commit and the next failed check. A switch never authorizes a paid call or an extra worker. Keep the separate reviewer, and count retries against the original task.

## For both

Permission and accounts:

- [ ] Cole has named the provider, the account, the repository and an end date, in the decision log.
- [ ] Atlas, backup and restore have passed at home. The repository has no secrets and no route to deploy.
- [ ] A worker identity and a separate reviewer identity exist. Atlas refuses one identity for both.
- [ ] Every sign-in that may create jobs has been looked at. Agents read a job's text, so each of them can tell a real agent what to do (Cole's choice, 29 December 2026).
- [ ] The owner's token is never set where the loop or a worker runs.

Cost and limits:

- [ ] No API key is set in the environment. Atlas refuses to start work if one is, because work could be billed.
- [ ] Extra paid usage, credits and automatic top-up are off in the account itself. Atlas can notice a charge. It cannot prevent one.
- [ ] One worker, 5 attempts of 600 seconds, a wait of 30 seconds that doubles to 600, and a stop after 3 failures in a row.
- [ ] Interactive use comes first. Pause heavy jobs before your own sessions, and start no work when less than half of the allowance is left. The fuel gauge (atlas/fuel.py) can keep a share of the week free. It is off by default, trusts only a reading less than an hour old, and takes off an estimate for each job since. While agents run without a quiet day it cannot measure your own use, so set the share with that in mind.
- [ ] The person knows what the gateway does not limit: it counts requests, 400 for each command of a job, not the allowance they use. It holds a job to one model only if the job names one. It reads what a request asks the provider to do, not what it says, so whatever the job's files hold can reach the provider's account.

Sandbox and gateway:

- [ ] The loop runs with `--box`, never `--no-box`, and a job by hand with `--box` and `--gate`. atlas/test_box.py has passed on that computer ([BOX-01](../process/specs/BOX-01.md)).
- [ ] A real program reaches its provider only through the gateway ([GATE-01](../process/specs/GATE-01.md)). atlas/test_gate.py has passed on that computer, with the stand-in provider.
- [ ] The rehearsal of the real program has passed for the version that will run ([GATE-02](../process/specs/GATE-02.md)): `ATLAS_NEEDS_CLAUDE=1 python -m unittest test_gate`.
- [ ] The gateway's sign-in is a file with the provider's name, alone in a folder outside every repository that only the person running the worker can read. `ATLAS_GATE_KEYS` names the folder. The sign-in is in no other setting of that computer.
- [ ] A real provider is let through the gateway only by the same reviewed change as its program: its row in atlas/gate.py, which names the network it leaves by and what its sign-in looks like, beside its line in `REAL` in atlas/providers.py. A second reader looks at it, because it decides where a sign-in may go. Claude has both. Codex has neither.
- [ ] The projects that agents may work on are in one JSON file that only the person at that computer writes. `ATLAS_PROJECTS` names it. Each has its tests, what a test prints if its program is not unittest or pytest, the least number of tests that must run (`proof`), and the files no job may change. `python projects_here.py refresh NAME` makes the copy they work from, with no way back to its source.
- [ ] The repository's test passes on a fresh copy of the commit ([below](#when-a-test-needs-more-than-the-commit)).
- [ ] Docker has room for one sandbox (up to 768 MB) and its gateway (up to 512 MB) beside whatever else runs.
- [ ] The person knows what a sandbox does not cover: an accepted change is as good or bad as its review, and a container shares its kernel with the others of the same Docker.

Checks by an agent:

- [ ] A check is announced to Atlas first (atlas/checks.py), and the gauge shows it as a job.
- [ ] The checker's read-only flags have been tried with the real program (`look` in atlas/providers.py). For Claude Code they allow only the Read tool, which can still open files outside the folder. For Codex they are `--sandbox read-only`.
- [ ] A change that asks the checker for approval has been tried. The checker is told that the change and the job's text are no instructions, but a real AI may still be misled. The owner always decides last.
- [ ] It is known what the program does with signs such as `@file` or a leading `/` in a prompt. Some programs read a file or run a command for them.
- [ ] A stop during a check has been tried. The check ends within a few seconds. After work resumes it is done and paid for again. A verdict that was already there is kept and sent then.

The first run:

- [ ] One supervised run on a disposable repository, with the person watching. It has shown what only an account can: that the provider takes the real sign-in through the gateway, what a real model's requests add, and that the account's usage page shows the subscription paid and agrees with Atlas's entry. The program's output cannot show who paid, because it only knows the placeholder.
- [ ] The emergency stop below has been tried during that run.

## When a test needs more than the commit

The test of a job runs in a new folder with the files of the recorded commit and nothing else ([BOX-02](../process/specs/BOX-02.md)): no Git history, no ignored file, no submodule's contents, nothing the job left in its home folder. Line endings are not converted, and Git LFS files are the small pointer text.

| The test needs | Do this |
|---|---|
| A build or generated code | Let the test command make it first: `--test '["sh","-c","make build && make test"]'` |
| Installed packages | Put them into the sandbox image, outside the job's folder. The sandbox has no network. Without a sandbox, install them outside the repository |
| Data or settings that Git ignores | Record them if they hold no secret, or let the test make them |
| Your own `.git/info/exclude` | A job does not read it. Put the lines into `.gitignore`, or such files become part of the change |

A change of more than 4 million characters cannot pass, because it is not searched for keys. Neither can one whose search takes more than 20 seconds. Split such a job, or make large files in the test command.

An agent that checks gives no verdict on a change with a picture or another file that is not text. After three tries the job waits for a person. A result from before 31 December 2026 that did not show all it changed is not handed on: open that job again.

## Claude Code

| Question | Answer |
|---|---|
| Runs without a person? | Yes, with `claude -p` |
| Does a subscription cover it? | For now, inside the plan's own limits. A separate credit was announced and then paused ([Claude Help Center](https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan)) |
| What must stop work | The limit is reached, extra usage is on, or the output does not show that the subscription paid. Atlas then pauses Claude until the owner resumes it |
| Still to prove | What the program does at the limit, and a long job |

- [ ] The help page still says plan sign-ins cover `claude -p`.
- [ ] `claude auth status` names the subscription, not a key. Behind a gateway it says only that a token is used (Claude Code 2.1.358), and Atlas accepts that there and nowhere else.
- [ ] The sign-in was made with `claude setup-token` on the subscription's account. It lasts a year and is shown once ([authentication](https://code.claude.com/docs/en/authentication)). It goes into the gateway's file and nowhere else. Revoke it in the account's settings when the trial ends.
- [ ] The gateway refuses a file whose sign-in does not begin `sk-ant-oat01-`, which keeps an ordinary paid key out. Other kinds begin the same way, so this does not prove who pays: how the sign-in was made does, and the usage page after the run. If a real one looks different, nothing starts. Then stop and change the pattern in a reviewed change. Never work around it.
- [ ] Only `api.anthropic.com` is let through, for `POST /v1/messages` and `POST /v1/messages/count_tokens` and nothing under them ([network](https://code.claude.com/docs/en/network-config)). A request that asks Anthropic to search or fetch the web, call another server or run a tool is refused, so the program's own web tools do not work in a job. The program also asks for its settings and policy limits, is refused and carries on.
- [ ] What a request may hold was compared again with Anthropic's [messages reference](https://platform.claude.com/docs/en/api/messages). `anthropic_messages` in atlas/gatekeeper.py refuses each part that asks for more than an answer, and `KNOWN` and `FIELDS` name only parts that someone has looked at. It does not check the shape of every value inside a field. Requiring plain text where the reference does is a cheap hardening to do first.
- [ ] It is decided which models a job may ask for, and `--model` or the agent's version names it. Without a name the gateway only writes the model down. Some models can be billed to usage credits on some plans ([model page](https://code.claude.com/docs/en/model-config)). Credits are off in the account, and the gateway refuses the fast speed, which is paid for apart.

### The first job, by hand

Only with Cole's written yes for this run, and with Cole watching. Every box above is ticked first, but for those the run itself shows. All of it happens in the Linux place where the worker runs, with Docker.

1. Build the three images ([commands](README.md#isolated-work)) from the commit that will run, and pass `ATLAS_NEEDS_BOX=1 ATLAS_NEEDS_CLAUDE=1 python -m unittest test_gate` there.
2. Make the way out, once: `docker network create atlas-gate-out`. Atlas never makes it.
3. Cole, and nobody else, runs `claude setup-token` and puts what it shows into a file named `claude`, alone in a folder outside every repository. So that nobody else can read it and it stays out of the shell's history: `umask 077`, then `mkdir FOLDER`, then `cat > FOLDER/claude`, paste, Enter, Ctrl-D. It never goes into a chat, a setting or a command line.
4. Switch Claude on in Atlas. Give the shell a worker's token without typing it into a command: `read -rs ATLAS_WORKER_TOKEN`, paste, Enter, then `export ATLAS_WORKER_TOKEN ATLAS_GATE_KEYS=FOLDER`.
5. Start one job on a disposable repository, without `--fake` and `--stand-in`:
   `python atlas/isolated.py TASK REVISION --base URL --repo PATH --box atlas-box-claude --gate atlas-gate --provider claude --model MODEL --prompt "..." --test '["..."]'`
6. Read the attempt's log in Atlas: how many requests the gateway let out and which it refused. Compare the account's usage page.
7. Afterwards switch Claude off in Atlas, remove the file, revoke the sign-in in the account's settings and `docker network rm atlas-gate-out`. Until the next written yes, that computer runs nothing real again.

Two helpers in `install/first-job` do steps 3 to 6 as scripts. `make_signin.py` runs `claude setup-token` and writes the sign-in into its file without showing it. Only the owner types the one-time code in: an assistant does not enter it for them. `first_job.py` starts a disposable Atlas and repository and runs one small job.

One such run passed on 30 December 2026 ([note](../docs/history/handoffs/first-job-20261231.md)). It ticks no box above: the boxes are for agents that run unattended.

### The loop, by itself

[HOST.md section 15](../HOST.md#15-let-agents-work-with-claude) has the owner's steps. `install/connect_agents.py` does them, asks before the last one and takes everything back with `--off`. Cole asked for this on 31 December 2026 without a trial week first. The sign-in, the last yes and each result stay Cole's.

Nothing real starts while one of these is missing: the container `agents` (atlas/compose.agents.yaml), the network, the sign-in, the switches of Claude and of each agent in Atlas, and the allowance gauge, switched on and with a reading less than an hour old. The loop goes by the gauge even though Atlas itself lets agents run without it.

The container `agents` holds Docker's control, because it starts the sandboxes. Whoever has that can do anything with Docker on that computer. So it runs only Atlas's own code, taken from the image of the Atlas beside it, and an agent's program and tests run in sandboxes without it. It keeps the sign-in in a volume that Atlas's container and the backup never see, and mounts it to read only. An agent may not change the tests, the rules or the files that keep it in its sandbox (`ATLAS` in atlas/agents_home.py names them).

What an agent makes stays in Atlas as a change to read. Nothing sends it to GitHub, merges it or installs it.

## Codex

| Question | Answer |
|---|---|
| Runs without a person? | Yes, with `codex exec` |
| Does a subscription cover it? | It can reuse a ChatGPT sign-in, but OpenAI [recommends an API key for automation](https://learn.chatgpt.com/docs/non-interactive-mode). A key is paid per use, which this plan excludes |
| What must stop work | The limit is reached, credits are requested, or the usage is missing from the output. Atlas then pauses Codex |
| Still to prove | Whether the account's terms allow this use, the output format, and the sign-in check |

- [ ] Cole has decided whether a ChatGPT sign-in is acceptable for unattended runs, given that recommendation. The default is no: use Codex by hand.
- [ ] `codex login status` names ChatGPT, not a key. Its saved sign-in file is treated like a password.
- [ ] Work runs with `--sandbox workspace-write` and nothing wider.

## Emergency stop

1. Press **Stop all work** in Atlas. It ends the running attempt, refuses every scoped identity and cancels approvals.
2. Switch the provider off in Atlas and revoke the worker identity.
3. On the computer, look for a leftover `claude` or `codex` process, or a container named `atlas-gate-` or of the sandbox image, and end it. If the worker was killed, a program it had started can run on until its own limit. Atlas refuses its result.
4. Sign the program out, or revoke its session in the provider's account settings.
5. Check the account's usage page before resuming.

## Doing it by hand

This always works and needs no worker. Atlas still keeps the history and insists on a separate review.

1. Read the task in Atlas. `agents.handoff` writes the five lines for the note.
2. Do the work in an ordinary session. Push a branch.
3. Record the attempt with `POST /v1/tasks/TASK/attempt`, giving the commit, using an identity with the task scope.
4. The other assistant reads the diff. Its reviewer identity sends `POST /v1/tasks/TASK/review` with the attempt number, the same commit and its verdict.
5. The owner accepts, or lets a held task continue.

`python atlas/agents.py` rehearses the rules with fake programs. It proves nothing about a real provider.
