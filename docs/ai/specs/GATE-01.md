# One way out of the sandbox, to one AI provider

*Last edited 31 December 2026.*

*State: practice. Waits for limits and a long job. One real job ran by hand on 30 December 2026.*

## GATE-01 v1

30 December 2026. On 30 December Cole asked for Atlas to be made ready for its first real agent job: a gateway that lets a real AI work unattended in the sandbox without reaching his sign-ins, his files or the wrong sites. No real agent starts without his separate yes. Owner acceptance of this build is pending.

**Outcome.** While a provider's program runs in its sandbox, it can reach that one provider and nothing else. It never holds the sign-in: it holds a placeholder, and a gateway outside the sandbox puts the real sign-in on each request on the way out. Everything else about the sandbox stays as BOX-01 made it.

**Starting point.** Code: e7003b57e8e2. BOX-01 gives every program a throwaway container without network. Its exclusions and atlas/ACTIVATION.md both name this gateway as the missing part before a real provider.

**What was tried first.** Anthropic's [sandbox-runtime](https://github.com/anthropics/sandbox-runtime) 0.0.84, a beta, on Linux on 30 December 2026.

| Question | Result |
| --- | --- |
| Does its full sandbox replace Atlas's container? | No. It works on plain Linux. Inside Atlas's container it cannot start, because it needs rights that the container withholds on purpose. Its Windows version is an early one and was not tried: agents run in Linux containers, also on the Windows desktop |
| Does its proxy alone fit? | Yes. It has a mode made for work that runs somewhere else. It reads every request, asks an outside program whether to send it, and puts a sign-in in place of whatever the sender put there |
| What did it do in the trial? | With a stand-in provider: the placeholder was replaced, a key the sender added itself was removed, and another site, another path, a request without encryption and a request that would echo the sign-in back were each refused. It ended when its starter went away |

**Rules**

- The sandbox still has no network. The gateway is a second throwaway container. The two share one small folder that holds a socket and a certificate. The sandbox may read that folder and not change it.
- The sign-in comes from a file that belongs to the person who runs the worker alone, in a folder outside every repository. It goes to the gateway on its input. It is never in the sandbox, in a setting of either container, in a command line, in Atlas's records or in a log.
- The gateway lets a request through only when its host, its method and its path are the provider's own, as one row of a table names them. Every request that goes out carries the real sign-in, and whatever sign-in the program added is removed first. So a program cannot send anything to another account either.
- One run may send only so many requests. The count and what was refused go into the job's log.
- The gateway lasts as long as the one command it serves, and ends with its worker, also when the worker is killed. The test of the work gets no gateway.
- Without a working gateway and a usable sign-in nothing starts and nothing is claimed.
- A provider is a row in the table: its hosts, its paths, and what its program holds inside in place of the sign-in. Nothing else in the gateway knows a provider by name, so an agent stays easy to move.
- Only fake programs run. A gateway leads only to a stand-in that plays the provider. A real provider needs a reviewed code change and Cole's written yes, as before.

**Reuse.** The proxy of sandbox-runtime 0.0.84 (Apache-2.0), installed into the gateway's image exactly as atlas/gate/package-lock.json names it, with its licence file. It does the reading of requests, the encryption and the replacing of the sign-in, which are the parts most easily got wrong. Atlas adds the decision for each request (atlas/gatekeeper.py), about 100 lines. Docker stays the wall, as in BOX-01. Gaps: it is a beta, so its version is pinned and a new one is taken on purpose. `npm audit` reports a weakness in one of its packages (zod, GHSA-mrhx-c7xc-m3w5, no fix yet). The proxy uses that package only on the messages that Atlas's own program sends it, never on what comes from the sandbox.

**Affected files.** New atlas/gate.py, gatekeeper.py, gate_relay.py, fake_upstream.py, gate.Dockerfile, atlas/gate/package.json and package-lock.json, and atlas/test_gate.py. Small changes to atlas/box.py, isolated.py, checker.py, fake_provider.py, box.Dockerfile, .dockerignore, atlas/ACTIVATION.md and the GitHub workflow.

**Exclusions.** No real provider, no real sign-in and no real request. Nothing is installed or started on Cole's computer, and the gateway is not tried on its Docker engine. No screen changes. The loop does not hand out a gateway yet: it runs fake programs, which need none. No row for Codex: Cole has not decided whether a ChatGPT sign-in may run unattended. The gateway counts requests, not the allowance they use, and does not look at which model a request asks for. What the proxy refuses by itself, such as another site, is not in Atlas's log.

1. GATE-1. A program in a sandbox with a gateway gets an answer from the provider, the request arrives with the real sign-in, and a whole job passes that way. The same program without a gateway reaches nobody. Test: atlas/test_gate.py.
2. GATE-2. A hostile program finds the placeholder and never the sign-in or the gateway's key: not in its settings, its files, the shared folder or what comes back. It cannot change the shared folder. Another site, a bare address, the stand-in itself, another path, another spelling of a path, another method, a request that asks for an echo and a request without encryption are each refused. A key it adds itself does not arrive. After its share of requests the rest are refused. Test: atlas/test_gate.py.
3. GATE-3. The gateway and its folder are gone after the command, after a stop and after a killed worker. The test of the work finds no gateway, no proxy and no network. The sign-in is in no log, no record of the job and no description of either container. Test: atlas/test_gate.py.
4. GATE-4. A missing image, a missing or badly kept sign-in, a missing stand-in and a gateway asked for without a sandbox each end the worker before it claims anything. Test: atlas/test_gate.py.

**Still to prove, and only with Cole's yes.** These belong to the supervised first run in atlas/ACTIVATION.md: that Claude Code accepts a placeholder in place of its sign-in and reports the subscription as the payer, which addresses it asks for beyond model requests, that its long answers arrive whole through the proxy, and that all of it works on the desktop's Docker engine.

**Rollback target.** Revert the implementation commits. No stored data changes.

## GATE-01 v2

30 December 2026. A second reader, Claude Opus 5.6, read version 1 at commit 378d66b and attacked the built gateway about thirty ways. None gave it the sign-in, the gateway's key or another site. It found one way round the rule that only a stand-in is reachable, three ways in which an allowed request could still do more than version 1 says, and places where version 1 says more than the build does. Version 2 closes those and says the rest as it is. Outcome, starting point, trial, reuse and rollback are those of version 1, and so are its rules and exclusions but for what follows. Owner acceptance is pending.

**Changed rules**

- A stand-in is believed only on a Docker network that leads nowhere else, and the gateway then trusts the stand-in's own certificate and no other. So no setting of the worker can point a gateway at a real provider.
- A path is allowed only as the table spells it, not what lies under it. For Claude that is sending a message and counting its length. Sending many messages at once for later is refused, because one such request would carry any number past the limit.
- A provider's row may name a reader for its requests. The gateway then reads each request before it goes out and refuses one that asks the provider to do something beyond answering: to call another server, to fetch an address or a stored file, or to run a tool on the provider's side. Each of those is a way to another site that the gateway would not see. A request it cannot read whole, or that could be read two ways, is refused, and so is one that holds a part the reader does not know, until someone has looked at what that part asks for. So a request that names another payer or keeps the conversation at the provider is refused too. Claude's row has a reader.
- The limit on requests belongs to one gateway, which serves one command. A job that runs several commands gets that many for each.
- The log gives what was allowed and refused, the size of what was read and the models asked for. It says so when a gateway stopped before its command ended.
- After a killed worker the gateway ends at once. Its empty folder, and a gateway that never started, are cleared away by the next worker, once they are five minutes old.
- A gateway asked for a check without a sandbox is refused, not left out.

**What a reader does not close.** It reads what is asked, not what is said. Text that a program sends to the provider reaches the provider: that is the purpose. The provider's account can therefore see whatever the job's files hold, as with any use of that provider. The reader knows the request as Anthropic's published library described it on 30 December 2026. It refuses a new part at the top of a request and a new kind of tool, but a new kind of content inside a message would pass, so the reader needs a new look when the pinned program or the provider changes, which ACTIVATION.md asks for before a real run. It does not read the other headers of a request. Requests are not limited by model or by the allowance they use.

**Starting point.** Code: 378d66b.

**Affected files.** As version 1.

1. GATE-1. A program in a sandbox with a gateway gets an answer from the provider, the request arrives with the real sign-in, and a whole job passes that way. The same program without a gateway reaches nobody. Test: atlas/test_gate.py.
2. GATE-2. A hostile program finds the placeholder and never the sign-in or the gateway's key: not in its settings, its files, the shared folder or what comes back. It cannot change the shared folder. Another site, a bare address, the stand-in itself, another path, a path under an allowed one, another spelling of a path, another method, a request that asks for an echo and a request without encryption are each refused. A key it adds itself does not arrive. After its share of requests the rest are refused. Test: atlas/test_gate.py.
3. GATE-3. The gateway is gone after the command, after a stop and after a killed worker, and its folder with it or at the next worker's clearing. A job is not released while its gateway remains. The test of the work finds no gateway, no proxy and no network. The sign-in is in no log, no record of the job and no description of either container, and the gateway's container is held as tightly as a sandbox. Test: atlas/test_gate.py.
4. GATE-4. A missing image, a missing or badly kept sign-in, a stand-in that does not answer, a network that leads elsewhere and a gateway asked for without a sandbox each end the worker before it claims anything. Test: atlas/test_gate.py.
5. GATE-5. A request that asks the provider to call another server, to fetch an address or a stored file, or to run a tool on its side is refused, and so is one that is too long, is not what the provider takes, names one thing twice, or holds a part the reader does not know. A request with only the program's own tools goes out. The log holds the size and the model of what was read. Test: atlas/test_gate.py.
6. GATE-6. A stand-in on a network that leads elsewhere is refused. A gateway does not believe a stand-in that shows another certificate than the one named for it. Test: atlas/test_gate.py.

**Rollback target.** Revert the implementation commits. No stored data changes.

## GATE-01 v3

30 December 2026. The second reader, Claude Opus 5.6, checked the fixes at commit 7168430 and found that two claims of version 2 did not hold in the build, and one new slip. Version 3 replaces those claims with rules that hold and closes the slip. Everything else is as in versions 1 and 2. Owner acceptance is pending.

**Changed rules**

- While real providers are switched off, a gateway takes only a made-up sign-in, one that begins with `made-up-`. Both the worker and the gateway itself refuse another. This replaces the claim of version 2 that no setting can point a gateway at a real provider. The reader showed that a proxy on the computer itself can pass a stand-in's requests on, whatever its network. A real provider would not take a made-up sign-in, so nothing real can leak that way. The network that leads nowhere else and the stand-in's own certificate stay. They keep a test from reaching outside by mistake.
- The reader checks every part of every message against the kinds it knows: words, pictures and documents as their own bytes, and what the program's own tools were asked and answered. The instructions at the top of a request may hold only words. This replaces the sentence of version 2 that a new kind of content inside a message would pass. The reader showed one that exists today: a tool of the provider's, brought in inside a message.
- Headers that begin with `anthropic-` are taken off a request, but for the two that name the version and the features asked for. So a request cannot name another workspace or another payer in a header.
- A model's name must be a plain one, and whatever a program makes a gateway say reaches the job's log as one line of ordinary characters. The slip was a name that kept the job from being recorded.
- The file with the sign-in may not be a link to another file.
- A gateway that went before its command ended is said in the log, also when it went in the last moment.

**What stays open.** The reader does not judge which features a request asks for in its header, only the parts of the request that would use them. A check of a job gets a gateway, but what its gateway allowed and refused is not written down yet. Requests are not limited by model or by the allowance they use. Switching a real provider on now means taking out two rules in atlas/gate.py and the one in atlas/providers.py, in one reviewed change with Cole's written yes.

**Starting point.** Code: 7168430.

**Affected files.** As version 1.

1. GATE-1. A program in a sandbox with a gateway gets an answer from the provider, the request arrives with the real sign-in, and a whole job passes that way. The same program without a gateway reaches nobody. Test: atlas/test_gate.py.
2. GATE-2. A hostile program finds the placeholder and never the sign-in or the gateway's key: not in its settings, its files, the shared folder or what comes back. It cannot change the shared folder. Another site, a bare address, the stand-in itself, another path, a path under an allowed one, another spelling of a path, another method, a request that asks for an echo and a request without encryption are each refused. A key it adds itself does not arrive. After its share of requests the rest are refused. Test: atlas/test_gate.py.
3. GATE-3. The gateway is gone after the command, after a stop and after a killed worker, and its folder with it or at the next worker's clearing. A job is not released while its gateway remains. The test of the work finds no gateway, no proxy and no network. The sign-in is in no log, no record of the job and no description of either container, and the gateway's container is held as tightly as a sandbox. Test: atlas/test_gate.py. What a program makes the gateway say reaches the log as plain single lines.
4. GATE-4. A missing image, a missing or badly kept sign-in, a stand-in that does not answer, a network that leads elsewhere and a gateway asked for without a sandbox each end the worker before it claims anything. Test: atlas/test_gate.py.
5. GATE-5. A request that asks the provider to call another server, to fetch an address or a stored file, or to run a tool on its side is refused, also when the tool comes inside a message. So is one that is too long, is not what the provider takes, names one thing twice, or holds a part or a kind of content the reader does not know. A request with only the program's own tools goes out, without a header that names another workspace or payer. The log holds the size and the model of what was read. Test: atlas/test_gate.py.
6. GATE-6. A sign-in that is not made up is refused by the worker and by the gateway. A stand-in on a network that leads elsewhere is refused. The proxy believes none of the certificates that come with it, only the one named for its stand-in. Test: atlas/test_gate.py.

**Rollback target.** Revert the implementation commits. No stored data changes.
