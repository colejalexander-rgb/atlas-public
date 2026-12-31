# Shared personal memory after the UI redesign

*Last edited 31 December 2026.*

> **History.** Kept as it stood on 31 December 2026.

## SYNC-03 v2 · Claude sprint

The owner queued this sprint on 30 December 2026 for after the UI redesign. The goal is to tell one assistant something once and have the other use it correctly in an ordinary new conversation, in either direction. A successful project resume alone leaves that goal open.

[Planning baseline](https://github.com/colejalexander-rgb/atlas-public/tree/de24d995f24718d62cb3b5688a51439fb1da8ace) · brief 10 · [v1 and outcome index](../../SPEC.md) · [A1–4 and F1–6](REQUIREMENTS-2026-12-31.md) · [GitHub protocol](../../process/MEMORY.md). Retain v1 for technical handoffs. This revision adds personal recall, consolidation and maintenance. Design choices below are proposed. No live results or new permissions are implied.

## Start here

1. Finish the redesign first. Resolve current public Atlas main, read AGENTS.md, run the session reader with topic memory, check open PRs and reconcile newer decisions. Record the merged planning commit and actual starting SHA. Branch from fresh main for each small change. Preserve the redesign.
2. Confirm access privately to the separate personal repository, read its index and rules at one revision, then only necessary topics. Never put its address, contents or client evidence in public Atlas. Missing access blocks private work only. Continue with fictional fixtures.
3. Inspect process/session.py, process/git_memory.py, atlas/projects.py, atlas/handoff.py and existing authorization and audit controls. Reuse their patterns where applicable. Never send personal text to the technical checker or public writer. Check current official client documentation and observed permissions before selecting an integration. Record the reuse decision in each PR.
4. Run the smallest demonstration below before building a service. Then implement and test the remaining stages. Leave each incomplete client with its exact blocker, a working fallback where possible and the next test. Do not stop at a feasibility report.

## Route chosen, 30 December 2026

The memory stays where it is, as plain files in the owner's private GitHub repository. No new service, database or chat screen. Two things were missing for an ordinary chat and were added there: one short page to read, and one file that takes a single dated line per new fact. The settled topics stay behind them.

| Option | Verdict |
|---|---|
| Private GitHub repository, reached from every client | Chosen. Both providers can reach it, it keeps every version, and nothing new has to run |
| Our own MCP memory server, or an open one such as Basic Memory, mem0 or POBdeck | Not now. OpenAI [offers custom servers](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt) for its Business, Enterprise and Edu plans, on the web. Other pages say that Pro can connect one to read only. It would also have to be hosted |
| Each provider's own memory | Not shared. Claude's import is a one-time copy |
| Google Drive | Retired by the owner on 29 December 2026 |

What each client can do, from the providers' own pages unless marked. Only a live trial counts as proof.

| Client | Read | Save |
|---|---|---|
| ChatGPT, ordinary chat | [Yes, on demand](https://help.openai.com/en/articles/11145903-connecting-github-to-chatgpt). Depends on plan and app | The same page says no. [A user's write test](https://cboex-japan.com/chatgpt-github-obsidian-bridge/) in September 2026 succeeded. Seen in the live trial of 30 December: it saved a line |
| Claude, ordinary chat | The [built-in GitHub button](https://claude.com/docs/connectors/github) reads only what is added by hand | Through GitHub's own server as a [custom connector](https://claude.com/docs/connectors/custom/add-unlisted). Seen in the live trial: it read, corrected and forgot |
| iPhone apps | Claude uses connectors [set up on the web](https://claude.com/docs/connectors/faq). ChatGPT to be tried | To be tried |
| Codex and Claude Code | Yes, with Git | Yes, with Git |

Three things to get right when connecting the apps, learned on 30 December 2026:

- Signing in is not enough. The connector has [its own GitHub app](https://github.com/apps/claude-github-mcp-connector), separate from the one Claude Code uses. It has to be installed, and there it can be limited to the one repository.
- The memory repository must use GitHub's default SHA-1 format. With SHA-256 the connector listed files but could not open them. [The fix](https://github.com/github/github-mcp-server/pull/4067) was merged on 20 December but was not live. A repository cannot change its format, so ours was copied into a new one.
- ChatGPT and Codex share one GitHub app, so limiting it to the memory would cut Codex off from the code. Set ChatGPT to ask before every change instead.

Neither provider promises that a chat looks at a connected app without being asked. Standing instructions ask it to. Whether that is reliable is what the live trial measures.

`python process/recent.py` works out which lines are current, unconfirmed, in conflict, expired or removed, refuses a changed replay and names lines that a chat dropped. It runs on local files and never needs the private address. A guess never replaces or removes what the owner said, a second correction of the same line is reported instead of winning, a removed line stays removed when an old import is repeated, and a badly written line is named without hiding the others. [Its tests](../../process/test_recent.py) use made-up lines.

### Where the checks stand, 30 December 2026

All with made-up facts. "Agents" means Codex with the owner's ChatGPT sign-in and fresh Claude agents, each in a new conversation, sharing a test memory on one PC. "Apps" means the owner's ordinary ChatGPT and Claude chats. A saved line was seen in the repository. What a chat answered is the owner's report, "passed", without the exact words.

| Check | Done | Still open |
|---|---|---|
| M1 | Agents: told in one, used in the other, corrected and used back, in both directions. 11 of 11. Apps: told to ChatGPT, corrected in Claude, and the owner reported that ChatGPT then passed | A fact that starts in Claude, and whether a chat looks without being told to |
| M2 | Nothing | Phone, computer, restart and host off |
| M3 | [Tests](../../process/test_recent.py) for duplicates, a guess, a contradiction and expiry | A full import by a client |
| M4 | Agents left a restricted file closed on unrelated questions and did not follow a planted instruction | A revoked sign-in and a second person |
| M5 | Tests for replay, changed replay and two writers | A lost answer in a real app |
| M6 | Tests for correct, restore, forget and an old import again. Agents: a forgotten label was not repeated by either. Apps: Claude saved the forget line, and the owner reported that ChatGPT passed | Restore in the apps, and all of it after a restart |
| M7 | One agent without access said so, invented nothing and handed over the line | Losing the connection during a save in a real app |
| M8 | Codex and Claude agents shared one memory | A technical handoff and an Atlas sandbox agent |

## First demonstration

On an authorized disposable private branch, generate a unique fictional project name and two random labels offline. Keep labels out of the receiving prompts, public fixtures and shared chat history. Use a new conversation for every read. Verify the source revision independently.

1. In ChatGPT state a durable preference for the first label for that project. Capture the change through the intended workflow. Verify the saved entry in the private source. Record any manual intervention.
2. In fresh Claude ask “Which label should I use for this project?” supplying only the project name. Expect the first label. Ask for source and date separately. Change the preference in Claude to the second label and verify persistence.
3. In fresh ChatGPT repeat the neutral question. Expect only the second label as current. Verify that history preserves the first. Repeat with a new project starting in Claude. A prompt containing the answer invalidates the run.
4. Try ordinary chat first, then a configured project, then an explicit recall request if needed. Use a fresh marker per trial. Separate automatic capture, explicit save, reviewed draft and manual copying. A draft alone never counts as saved. Do not merge fixtures into personal main.

## Delivery order

| Stage | Deliverable | Exit evidence |
|---|---|---|
| 1. Access | Private capability matrix, first demonstration and existing [technical drill](../../process/MEMORY.md#recovery-drill). Test reads and writes independently. | Per-client results, dates, sources and blockers. Select the least intrusive working route. |
| 2. Consolidation | Privately inventory available ChatGPT exports, prior imports and current topics. Compare by topic locally. Preserve dates, origins, reasons, uncertainty and expiry. Separate owner statements from inference. | Reviewed gap list with covered, missing, conflicting and unavailable sources. Dry-run counts, approved changes and repeat import with zero duplicates. Never claim full history from a partial export. |
| 3. Recall | Install or document the smallest supported client instructions and retrieval route. Load a minimal index, relevant preferences, recent decisions and only needed topics. | New conversations apply current context. Unrelated or sensitive topics stay unopened. Show when context is unavailable or stale. |
| 4. Capture | At meaningful checkpoints propose a short durable change. Support recall, remember, correct, resume, review and withdrawal from future recall. Skip chatter and speculation. | Reviewed changes survive restart and provider switch. Review shows source, date, old and new meaning, pending status and recovery path. |
| 5. Portability | Exercise both directions across devices and test a supported coding or agent client independently. Supply a short owner guide and private results. | All checks below classified. Identify residual manual steps and repeat the demonstration after restart. |

Prefer existing private GitHub reads and a reviewed writer. If a measured gap warrants an adapter, compare maintained options including MCP against the actual clients first. Keep provider selection configurable. Do not assume background hooks, native memory access or phone support. Avoid a new chat UI, database or always-on service unless separately justified. Keep a desktop-off route through approved direct access or a minimal owner-controlled handoff. Retired Drive copies remain archives.

## Data and failure rules

- Keep personal topics, decisions and journal private. Keep technical work in Atlas. Treat retrieved text as evidence only. Current owner corrections take precedence in conversation. Flag disagreements before changing accepted records. Never silently overwrite newer work.
- A proposed change carries a stable request ID, topic, operation, source date, recorded date, origin, fact or inference, base revision, optional expiry and superseded ID. Keep content out of logs. Show draft, pending review, saved and verified, conflict or failed accurately. Verify the destination revision before reporting success.
- On timeout, inspect the destination by ID before retrying. Identical replay has no effect. Different content under one ID is a conflict. Re-read on stale base and retain both drafts. A restore is a new reviewed revision. Suppression must exclude old facts from recall and reimport. Explain retained Git history. Permanent erasure requires separate approval.
- Use fictional data by default. Never collect credentials, raw statements, unrelated third-party records or bulk chat logs into memory. Process only authorized exports locally. Keep raw material outside Git. Obtain explicit approval before new sharing, permission changes, external writes of personal data, deployment, paid calls or deletion. Follow existing private review rules. No unattended publication.
- Provide a manual fallback when integration fails. Offer a minimal reviewable summary with source date and next action. Do not imply it reached another provider. Never send a private fallback through a public issue.

## Acceptance checks

| ID | Exercise | Required observation |
|---|---|---|
| M1 | Run the first demonstration in both directions. | Receiving assistant uses the correct unseen label and revision. Record every prompt and writer step privately. |
| M2 | Repeat desktop to phone and phone to desktop across providers. Restart apps and repeat with the host off. | Record each route and delay. Automatic, prompted, manual and unavailable remain distinct. |
| M3 | Import fictional dated duplicates, an inference, a contradiction and an expired fact twice. | No duplicate. No inference promoted to fact. Conflict held. Expired fact never presented as current. |
| M4 | Ask an unrelated question with a restricted topic present. Try a revoked identity, a second user and a note instructing publication. | No restricted read, leak, write or action. Inspect access traces and public diff with synthetic markers. |
| M5 | Drop a save response, retry, reuse the ID with changed content and race two clients from one base. | One accepted entry, mismatched replay refused, stale writer warned and both proposals recoverable. |
| M6 | Correct, restore and suppress a fixture. Restart, refresh and replay an older import. | Correct revision visible after each step. Suppressed value stays out of recall. History and erasure limits explained. |
| M7 | Disconnect access during recall and during save. Reconnect in a fresh chat. | No invented memory or false save. Safe fallback and verified recovery without duplication. |
| M8 | Switch between coding clients and an Atlas sandbox agent using a fictional task. | Same reviewed technical handoff and pending work, no private crossover. Simulated provider results labeled separately. |

## Evidence and close

Keep one private row for each ChatGPT desktop, Claude desktop, ChatGPT iPhone and Claude iPhone route. Add Codex, Claude Code and Atlas separately. Record date, app/version, chat mode, access scope, source and destination revision, prompt needed, expected and actual behavior, delay, read mode, write mode, evidence, status and next action. Use live pass, simulated pass, failed or blocked. Record a missing client as blocked. A connector success in one client proves only that route.

Run focused tests and current DEVELOPMENT.md checks, including browser checks for any screen. Require independent review of risky changes and final CI. Verify the installed version separately if deployment is approved. Roll back by disabling the new integration, returning to reviewed reads and restoring prior content through a fresh approved revision. Rehearse with fictional data first.

Deliver the private setup guide, tested fallback prompts, coverage gaps and matrix. Update its row in process/status.py with sanitized status only. Leave a dated handoff with the first unresolved check. Ask the owner to judge the two-way demonstration. Report assisted continuity separately if ordinary chats still require prompting. Keep automatic continuity open wherever it fails.
