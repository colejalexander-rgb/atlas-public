# Switching Claude on behind the gateway

*Last edited 31 December 2026.*

*State: off. Waits for the account's usage page compared with Atlas. Runs by hand only.*

## GATE-03 v1

30 December 2026. On 30 December Cole chose "Prepare, and dry run on the PC": the change that switches the first real provider on is prepared and waits, unmerged, for a written yes from Cole. This is that change. Merging it lets the real Claude Code program run on a computer that has been set up for it by hand. It runs nothing by itself, and Atlas's own loop still starts no real program. Owner acceptance is pending, and so is the merge.

**Outcome.** With this change, and on a computer where the owner has put a sign-in and made one Docker network by hand, a worker started by hand can give one Atlas job to the real Claude Code program. The program runs in the sandbox, reaches Anthropic through the gateway and nothing else, and never holds the sign-in. Everywhere else nothing changes: no sign-in and no network, no real run.

**Starting point.** Code: 108cd3bf99e6. [GATE-01](GATE-01.md) built the gateway and [GATE-02](GATE-02.md) rehearsed the real program against a stand-in. Three rules kept every real provider off: atlas/providers.py ran only fake_provider.py, a gateway needed a stand-in, and a gateway took only a made-up sign-in.

**What changes in those three rules**

| Rule | Before | After |
| --- | --- | --- |
| Which program may run | Only fake_provider.py | Also Claude's own program, only in a sandbox that has a gateway. Codex stays off |
| Where a gateway leads | Only to a stand-in | Also to Anthropic, for Claude's row alone, through one Docker network that the owner makes by hand on that computer |
| Which sign-in a gateway takes | Only a made-up one | A stand-in still gets only a made-up one. Anthropic gets only the kind that `claude setup-token` makes for a subscription. A paid key is refused |

**Rules**

- A real program is started only where the caller holds a gateway. Without one, or for a provider without a row here, Atlas refuses as before and claims no job.
- A gateway that leads to the real provider is given only to the real program. A made-up program gets a stand-in, so no test sends anything to Anthropic by mistake.
- The gateway that leads out joins the network that its provider's row names, `atlas-gate-out` for Claude. Atlas does not make that network. If it is missing, nothing starts and the message says how to make it.
- The sign-in must look like a subscription's: it begins `sk-ant-oat01-`, as `claude setup-token` writes it (reported so in public issue reports, read 30 December 2026, and not seen by Atlas's authors). Anything else in the file is refused before a gateway starts, and again inside the gateway. If a real one looks different, the run stops there and the pattern is corrected in a reviewed change.
- A gateway that leads out believes only certificates signed by the public authorities its own software ships with. A server that merely carries the provider's name gets no request and no sign-in.
- A stand-in keeps every rule it had: its own network that leads nowhere, its own certificate, a made-up sign-in.
- Every request is still read, counted and refused as in GATE-01 and GATE-02.
- Atlas's loop and Atlas's pages start no real program: they always name the made-up one, and the loop hands out no gateway. The first real job is started by hand, by [ACTIVATION.md](../../atlas/ACTIVATION.md).

**Reuse.** Nothing new is brought in. The gateway already knew how to leave without a stand-in.

**Affected files.** atlas/providers.py, gate.py, gatekeeper.py, isolated.py, checker.py, test_gate.py, test_providers.py, atlas/ACTIVATION.md, atlas/README.md and the guides that say every real provider is off.

**Exclusions.** No real run, sign-in, account or request in this change or its tests. Nothing is installed or changed on the owner's computer. No Codex. The loop gets no gateway. No limit by model or allowance. How much memory a job gets on the desktop is not settled here.

1. GATE-10. Claude's own program may be named only with a gateway: without one the worker and the checker refuse and claim nothing, Codex is refused either way, and a made-up program runs as before. Test: atlas/test_gate.py and atlas/test_providers.py.
2. GATE-11. A gateway leads out only for a row that names a network, only on a computer where that network exists, and only with a sign-in of the subscription's kind. A paid key, a made-up sign-in and any other shape are refused before anything starts, and the gateway itself refuses them again. A made-up program is never given such a gateway. Test: atlas/test_gate.py.
3. GATE-12. A gateway that leads out, on a test network that leads nowhere, meets a server carrying the provider's name with a certificate of its own. The request fails, and that server receives no request and no sign-in. Test: atlas/test_gate.py.
4. GATE-13. A whole Atlas job is done by the real program through the worker, against a stand-in: the worker names no made-up program, the attempt passes with the file the program wrote, the model and the tokens are recorded, and the sandbox and the gateway are gone afterwards. Test: atlas/test_gate.py.

**Not shown by any test.** That Anthropic takes the sign-in through the gateway, who is billed, what a real model's requests add, and whether the desktop's Docker has room. Those are the supervised run, with Cole's yes and Cole watching.

**Rollback target.** Revert the implementation commits: the three rules are back as they were. No stored data changes. On a computer that was set up, remove the sign-in's file, revoke the sign-in in the account's settings and remove the network.

## GATE-03 v2

30 December 2026. A second reader, Claude Opus 5.6, read version 1 at commit c36a82b and tried to start something real without the two things only the owner does. It found no such path and no way for the sign-in to leak. It found one gap in the build and one claim in version 1 that says more than is known. Version 2 closes the gap and corrects the claim. Everything else is as in version 1. Owner acceptance and the merge are pending.

**Changed rules**

- A stand-in that is named but empty or broken is refused. It never counts as "no stand-in". In the build of version 1 a worker told `--stand-in '{}'` would have gone to the real provider on a computer that was set up, where a rehearsal was meant. The same holds for a made-up program named as nothing.
- The beginning `sk-ant-oat01-` keeps an ordinary paid key out, which begins otherwise. It does not prove that a subscription pays: Anthropic's own reference shows other kinds of sign-in with the same beginning. What shows who pays is how the sign-in was made, by the owner with `claude setup-token` on the subscription's account, and the account's usage page after the run. Version 1 said "a paid key is refused" as if the pattern settled it.
- The checker looks at what it was given before it starts a sandbox, not after.

**Criteria.** GATE-10 to GATE-13 stand as worded in version 1, with two additions.

1. GATE-10 also: Codex is refused by its own rule where a sign-in file for it exists, and the test says so.
2. GATE-11 also: a stand-in given as nothing, as an empty thing or as a broken one starts nothing, with a sign-in of either kind, and no made-up program can be named as nothing. Test: atlas/test_gate.py.

**Not shown by any test.** As in version 1, and also: whether Anthropic would take another kind of sign-in with the same beginning for a model request, and who would pay for it.

**Rollback target.** As in version 1.
