# One way out of the sandbox, to one AI provider

*Last edited 30 December 2026.*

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
