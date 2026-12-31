# The real program, rehearsed without an account

*Last edited 31 December 2026.*

*State: practice.*

## GATE-02 v1

30 December 2026. On 30 December Cole chose "Prepare, and dry run on the PC" as the first step toward a real agent job. Before he spends time on a supervised run, the real Claude Code program was tried in the sandbox against a stand-in that plays Anthropic. No account, sign-in, model or provider is involved, and nothing is switched on. Owner acceptance of this build is pending.

**Outcome.** Atlas's tests run the real Claude Code program, at one pinned version, through a whole turn in the sandbox and through the gateway, against a stand-in. What the program does that the gateway or Atlas's adapter did not expect shows up there, and not while the owner watches the first real run.

**Starting point.** Code: 70e769951ba0. [GATE-01](GATE-01.md) built the gateway and tried it with a made-up program only.

**What the first try showed.** Claude Code 2.1.358 on Linux, 30 December 2026, with the gateway of GATE-01 v3.

| Question | Result |
| --- | --- |
| Does it accept a placeholder in place of its sign-in? | Yes. Its own check says it is signed in, by a token. Atlas's adapter expected another word there and would have paused the job |
| Does it use the gateway? | Yes, with the settings Atlas gives it, and it believes the gateway's certificate |
| What does it send? | Its model requests, with twelve tools of its own and none of the provider's. It also asks Anthropic for two settings. The gateway refuses those and the program goes on |
| Does the gateway's reader let its requests out? | No. Each one carries the effort inside an instruction message, a part the reader did not know. Every job would have failed |
| Does a whole turn work once that is allowed? | Yes. The stand-in asked for the program's tool that writes a file, the program wrote it, the answer arrived, and Atlas's adapter read the output as finished and as covered by the sign-in |

**Rules**

- The program comes from its publisher's package, exactly the version and hashes in atlas/box-claude/package-lock.json, into a sandbox image of its own (atlas/box-claude.Dockerfile). A new version is taken on purpose and rehearsed again.
- The stand-in plays Anthropic for a turn only when a test asks it to. It asks once for the tool that writes a file and then answers in words.
- The reader lets an instruction message say the effort and how long it stays. Such a message still holds only words.
- One more header of the program's stays on a request, the one that says it may run where a browser could. It names nobody.
- With a gateway, Atlas's check of the sign-in accepts "signed in by a token". The program holds only a placeholder there, so it can say no more. What the real sign-in belongs to is decided by the person who made it, and each run's output must still show that no key paid.
- Nothing is switched on. atlas/providers.py still runs only fake_provider.py, and a gateway still leads only to a stand-in with a made-up sign-in. The tests start the program themselves, in a sandbox.

**Reuse.** Claude Code itself, as published on npm. It is not open source: the image is built by whoever runs the tests and is not passed on. Atlas adds about 30 lines to the stand-in.

**Affected files.** New atlas/box-claude.Dockerfile, atlas/box-claude/package.json and package-lock.json. Changes to atlas/gatekeeper.py, gate.py, providers.py, isolated.py, checker.py, fake_upstream.py, test_gate.py, .dockerignore, atlas/ACTIVATION.md and the GitHub workflow.

**Exclusions.** No real provider, sign-in, account or request, and no model. No change to what may run: the two switches stay as they are. Nothing on the owner's computer. No Codex. The rehearsal says nothing about what Anthropic accepts or refuses, what a real model asks the program to do, or what the program does at a limit.

1. GATE-7. The pinned program in its sandbox image, holding the placeholder, says it is signed in. Atlas's check accepts that with a gateway and refuses it without one. Test: atlas/test_gate.py.
2. GATE-8. A whole turn passes through the gateway with Claude's full row: the program writes a file in the job's folder with its own tool, a long answer arrives whole, every request reaches the stand-in with the gateway's sign-in and without the placeholder, and Atlas's adapter reads the output as finished and covered. The checker's read-only command also finishes and writes nothing. Test: atlas/test_gate.py.
3. GATE-9. The reader allows the effort and the time to stay on an instruction message and nothing else there: a tool, a picture or another part in such a message is refused as before. Test: atlas/test_gate.py.

**Still to prove, and only with Cole's yes.** That Anthropic takes the real sign-in through the gateway, that the output then names the subscription, what a real model's requests add, and that all of it works on the desktop's Docker.

**Rollback target.** Revert the implementation commits. No stored data changes.
