# Atlas agent system · Implementation reference

> **Future proposal.** [Approved plan #216](https://github.com/colejalexander-rgb/atlas-public/issues/216) governs current work. Reuse [#208](https://github.com/colejalexander-rgb/atlas-public/issues/208). A ticket thread groups linked GitHub issues for execution. It does not replace the issue tracker. Atlas writes and server-run Product Owners await the ten-ticket decision.

**Proposed end state for review**

Cole currently uses Claude Code for development. In Atlas, Cole describes the problem once. Agents write and file the GitHub issues, group them into plans and recommend the order. Atlas has yet to run real development. Everything below describes the intended experience. The issue and ticket numbers are examples.

Cole can open two conversations with the Job Search Product Owner, plan one feature together and let the other proceed independently. He can close Atlas, return tomorrow and see who did what, which decision is his and what actually reached the installed app.

![Cole and the Chief of Staff oversee product owners. Two Job Search tickets have separate sessions. Three related issues form one ticket. The next ticket waits for the first to land.](images/agent-details.png)

## The rule that holds everywhere

**Every piece of development starts with a ticket. Every agent session belongs to exactly one ticket for its entire lifetime.** This includes research, planning, coding, review, documentation, packaging and follow-up fixes. Atlas uses its existing ticket system as the permanent record. There is no second work card to synchronize.

- **Product owner** — One reusable role per product. It knows the product goals, accepted decisions and established constraints.
- **Ticket** — One outcome with a permanent ID, conversation, plan, decisions, evidence, usage and release history.
- **Thread** — Cole’s view of the ticket. One continuous conversation even when different agents take turns or the model changes.
- **Session** — One agent working inside that ticket. A ticket can have several sessions over its lifetime. None can switch tickets.
- **Run** — One bounded period of AI activity. Opening, reading, pausing or resuming the view costs no AI usage. Sending a request can start a run.

## What Cole sees

Start by talking to the Chief of Staff or directly to a Product Owner. No ticket form or GitHub visit is required.

> **Cole** — Every time I open a job and go back, I lose my filters, scroll position and selected job. I also want to navigate the list with my keyboard.
>
> **Job Search Product Owner** — I drafted four issues. I recommend one change to restore the list and a second for keyboard navigation, which needs the restored selection. I’ll handle filing and sequencing. Here’s the exact text that would go to GitHub.
>
> **Actions** — Preview issues · Approve filing all four · Revise · Keep local

Cole can stay in the same conversation. Atlas creates and links the records in the background. Approval to file issues never starts a build.

The sidebar groups threads by product owner. The board shows the same tickets by phase. Select a row to reopen the conversation at the last decision.

| Job Search | Phase | Assigned agent | Activity | Next action |
|---|---|---|---|---|
| #241 Restore list position | Planning | Product Owner · A | Waiting for Cole | Decide whether Reset clears filters too |
| #242 Hide duplicate postings | Implementing | Implementer · B | Running | Test two postings with the same title |
| #243 Improve saved searches | Reviewing | Reviewer · C | Queued | Start when capacity is free |
| #244 Fix mobile spacing | Releasing | Updater · D | Waiting for Cole | Preview the exact release |

These are illustrative tickets. The header always shows the ticket number, product, phase, current assignment, live activity, planning mode and remaining allowance. A pinned panel holds the latest plan and checks. The timeline preserves earlier versions, messages, agent changes, findings and approvals. Cole can pause, answer, revise or cancel without leaving the thread.

The **Needs me** inbox collects pending decisions from those same records. Each entry gives the question, recommendation, consequence and a link to the exact message. Atlas builds the list without waking agents. Portfolio views can sort metadata across tickets. No portfolio session gets permission to plan or change multiple tickets.

## Plan in parallel, implement in order

**Give the Product Owner responsibility for grouping work, the Architect responsibility for technical dependencies, and Atlas responsibility for enforcing the order.** No permanent scheduling agent is needed. The Chief of Staff brings Cole only genuine conflicts between priorities. Routine queue decisions use stored facts and ordinary code.

### From one message to an ordered queue

1. **Atlas records the request first.** Save the message and a draft ticket ID together before invoking any model. If the app is known, route directly to its owner. Otherwise the Chief of Staff routes the request. For a simple request, keep the same ticket through delivery.
2. **The Product Owner writes the issues.** Working only on intake ticket #240, check for existing issues, draft concise titles, expected behavior and acceptance checks, then suggest groups and dependencies. Use one issue for a single coherent request. The four in this example are individually reported problems. Ask Cole only about ambiguity that would change the outcome.
3. **Atlas creates the threads.** When several independently deliverable groups emerge, Atlas creates a linked draft ticket per group and assigns each issue draft to exactly one. Intake #240 records the split and cannot run code. It holds no detailed implementation plans. Atlas opens separate owner sessions for #241 and #242 when planning begins. Cole never manually copies the conversation or assigns issue numbers.
4. **The agent files the issues through Atlas.** Show one batch preview of the destination repository and exact public text. Exclude private conversation, logs and personal records. After explicit approval, Atlas posts each approved draft, saves the returned GitHub link on its ticket and reports any failures. On retry, check for an existing post before creating another. Changed text needs fresh approval. Keeping drafts local allows planning to continue.
5. **Product Owners plan in separate sessions.** Each session receives only its own requirements, the relevant approved product knowledge and dependency references. Present a single recommended queue with the reason for the order. Cole can plan collaboratively, request a draft or delegate planning per ticket. Atlas enforces the approved sequence.

A GitHub issue describes a requested outcome. An Atlas ticket owns the implementation, conversation and evidence. Several issues can share one ticket. Filing an issue never creates a second competing implementation job.

For example, issues 12, 13 and 14 ask Job Search to preserve filters, scroll position and the selected job. Three independent implementations could each invent their own way to remember list state. Instead, the Product Owner proposes **#241 Restore list state** with a single design.

| Source | Part of the shared plan | Proof |
|---|---|---|
| Issue 12 | Capture active filters before opening a posting | Returning restores the same results |
| Issue 13 | Restore position after the results load | The same row remains visible |
| Issue 14 | Restore selection by stable job ID | The correct job stays selected even after reordering |

One plan, one branch, one review covering all three checks. The plan also covers a missing job and a deliberate reset. Keep each issue traceable to its own check. Flag an issue already assigned to active work before starting a duplicate. If an issue changes later, show the difference for review before changing scope.

Group requests when they solve one user problem and are sensible to test and undo together. Split independently useful changes, especially those with different risks. A shared file alone is a reason to sequence work, not a reason to combine unrelated features. Atlas presents the proposed grouping before detailed planning. Existing Atlas tickets retain their history. If Cole consolidates them, mark the originals superseded and prevent duplicate execution.

### What the queue looks like

| Order | Ticket | State | Why |
|---|---|---|---|
| Now | #241 Restore list state | Reviewing · Reviewer running | Holds the repository until integration or an explicit pause |
| Next | #242 Keyboard navigation | Planning · Approved and queued | Uses the selection behavior being introduced by #241 |
| Later | #243 Improve saved searches | Planning · Draft for review | Independent, awaiting Cole’s decision |

Cole can move a ready ticket up or down, pause the queue after the current ticket, or choose **Start next approved ticket automatically**. Show the next eligible ticket and the reason for every hold. Reordering never overrides a dependency or starts an unapproved build. The sequence can run without another prompt when each build was explicitly authorized and its plan still fits.

### How Atlas prevents competing edits

1. **Plan ahead.** Product Owner sessions can read the repository in parallel. Record the starting revision, likely files, shared interfaces, prerequisites and acceptance checks on each ticket. Ask the Architect only when the dependency is unclear. Reject circular dependencies and explain the loop.
2. **Choose ready work.** Filter out unapproved, paused and blocked tickets. Among eligible tickets use Cole’s priority, then queue order. A blocked ticket does not prevent an unrelated approved one from going first. Show any skipped reason. No model polls the queue.
3. **Reserve the repository.** Start with one changing ticket per repository across all products. Atlas must claim that slot in one database operation before creating a writable workspace. Keep it through tests, review, repairs and approved integration. A worker finishing its turn does not release the ticket’s place. After a crash, verify the old worker has stopped and recover the same ticket before granting another writer.
4. **Start from the latest integrated code.** Create the implementation branch when the ticket starts. Compare changes since planning with the expected files and dependencies. If assumptions changed, return to the Product Owner or Architect on that same ticket. Renew approval for material revisions. Never ask the next agent to blindly resolve another thread’s edits.
5. **Hand off a verified result.** #242 can start once #241 has passed review and its approved changes are present on the shared target branch. Record the exact revision. A branch with passing tests alone is insufficient. Waiting for live deployment is necessary only for an explicit runtime dependency. Respect release permissions whenever merging could trigger a live update.
6. **Handle exceptions deliberately.** If a ticket stalls, Cole can park its isolated changes and release the slot after all writes stop. Dependent tickets stay blocked. Recheck the parked work against the new base before resuming. An urgent ticket can go next without silently interrupting a running change.

The tradeoff is that two unrelated Atlas changes may wait for each other. Start here because competing edits already cost Cole time. Measure queue delay, review retries and time spent resolving conflicts before considering concurrent writes to isolated parts of the same repository. External Claude Code sessions and manual GitHub edits can still change the base. Check again immediately before integration and stop on unexpected drift.

## Planning belongs to Cole by default

Choose the mode in the ticket header. The ordinary path is **Plan with me**. Changing one ticket never changes another ticket or the default.

| Planning mode | What the Product Owner does | Where it stops |
|---|---|---|
| **Plan with me** · default | Discuss the outcome, recommend an approach and ask only questions that materially affect the result. Update the visible plan as decisions are made. | Wait for Cole at decision points and for final plan approval. |
| **Draft for review** | Research independently, consult an Architect if warranted and write one recommended plan. Mark assumptions and unresolved tradeoffs. | Present the completed draft for Cole to approve or revise. |
| **Plan autonomously** | Resolve routine choices within explicit scope, limits and exclusions. Record the reasoning and finish the plan without a mandatory planning review. | Mark the plan ready. Ask about material uncertainty or anything outside the delegated scope. |

**Permission to plan and permission to build are separate.** Keep the existing owner approval before engineering jobs start. Offer **Approve plan and start build** as one clear action for a reviewed plan. For autonomous planning, show **Start build** with a short summary of the completed plan. Autonomous planning alone never starts coding. A future option to preauthorize a bounded build would require a separate product decision.

Cole can switch modes mid-plan. Switching back to collaborative pauses at the next safe point and shows what was decided. Waiting consumes no AI. Approval applies to the exact plan revision. A material change to scope, data handling or acceptance checks pauses implementation and returns the ticket to Planning for renewed approval.

A plan is ready when it records the problem, observable result, what stays unchanged, proof of success, risks and open decisions. Keep small changes short. For example, #241 could ask “When you return from a posting, should Atlas remember your place on this device only?” The recommended answer can explain the cost of cross-device sync in one sentence.

## The phase follows the work

Atlas derives the phase and agent from the authorized workflow step. The user never has to drag a ticket to keep it accurate. The product owner remains accountable throughout. The assigned agent changes as work passes between roles.

| Phase | Who works here | Evidence required to advance |
|---|---|---|
| **Planning** | Product Owner, with Chief of Staff for routing or Architect for risky design | Versioned plan, acceptance checks, required owner permissions and privacy check |
| **Implementing** | Test Engineer when tests come first, then Implementer or documentation specialist | Isolated change, exact candidate revision, build and test results, running-app evidence where relevant |
| **Reviewing** | Independent Reviewer, with a specialist only for a named concern | Verdict against each agreed check for that exact revision |
| **Releasing** | Updater acting for that ticket’s Product Owner | Package, required approvals, installed revision and a check of the changed behavior |
| **Done** | No active agent | Verified outcome, or an explicitly recorded local-only or planning-only completion |

Activity is separate from phase. Use **Queued**, **Running**, **Waiting for Cole**, **Blocked** or **Paused**. Show a running agent only while Atlas has a valid worker heartbeat. A lost worker becomes interrupted and awaits recovery. A cancelled ticket retains its history and cannot start another job.

For #242 the timeline might show the following progression.

| Time | Phase | Event |
|---|---|---|
| 09:00 | Planning | Product Owner B drafts a plan for review. |
| 09:06 | Planning | Waiting for Cole. No worker occupied. |
| 10:15 | Implementing | Cole approves revision 2. Implementer B starts. |
| 10:28 | Reviewing | Reviewer B finds that two distinct employers were grouped together. |
| 10:31 | Implementing | Implementer B receives the failed example and prior change. |
| 10:39 | Reviewing | Reviewer B checks the corrected build and passes it. |
| 10:44 | Releasing | Updater B prepares the package and waits for release approval. |

A failed review goes back to Implementing on the same ticket. A disputed requirement goes back to Planning. A new, unrelated defect gets a separate ticket. If work depends on another ticket, record the dependency and wait for its approved result. Never import the other conversation or edit its work.

## One owner, many independent threads

The Job Search owner can have sessions A and B running simultaneously. Both read the same approved product knowledge. Each has a separate conversation, working directory, branch, approval history, retry count and budget. A decision on #241 becomes shared product knowledge only through a deliberate accepted update. Draft assumptions stay private to the ticket.

Atlas checks the ticket ID on every model request, tool action, job, change, review and release. Missing or mismatched IDs are rejected before work starts. Bind sessions on the server. A prompt asking an agent to switch tickets cannot change that binding. Reopening the same ticket in two tabs attaches to the existing work. A second click cannot start a duplicate job.

Allow one active step per ticket at first. Different tickets can run in parallel. Within one repository parallel work is limited to read-only planning while one ticket owns implementation through integration. Never resolve a conflict by letting one session work on both tickets.

## Release ownership

Every Product Owner can request the shared Updater in a fresh session scoped to its ticket. Routine packaging uses existing scripts. Invoke a model only for unusual dependencies, packaging choices or recovery risks.

If multiple changes ship together, ordinary Atlas code assembles a release manifest from eligible, independently approved revisions. Each ticket gets its own result. If coordinating the release needs human or AI judgment, open a separate release ticket about the package itself. Its session can inspect the manifest but cannot alter feature tickets or their approvals.

Show what publishing or merging may trigger before asking Cole. Respect existing idle-update rules and explicit approvals for live changes. Hold changes to stored data, settings or installed software for a recovery plan and approval. A failed health check stops the release and alerts Cole. A merge alone never counts as verified live.

## Keeping usage under control

- Allow many open threads. Start with two simultaneous model runs across Atlas when capacity permits, including two instances of the same owner. Queue the rest visibly. Prioritize Cole’s active conversation over unattended work. An open thread reserves no worker.
- Start background automation disabled. Once enabled, cap it at 20% of each reliably measured allowance and preserve at least 50% for personal use. Respect the tightest applicable window. Keep providers with unknown remaining allowance manual. Paid API budget starts at $0.
- Count every role and retry against the same ticket budget. Start with six unattended assignments per ticket, ten minutes each, and one repair plus repeat review. Reserve capacity for required review. Interactive planning turns are metered separately and visible in the same total. Each reply requires Cole’s message and cannot silently launch an extended loop.
- Measure actual tokens or provider usage where available. A run can contain many requests. Enforce request and time limits before starting. Pause on repeated failure, insufficient allowance or missing permission. A new session or provider cannot reset the budget.
- Use ordinary code for status, transitions, reminders, tests and routine packaging. No AI polling or recurring agent meetings. Send each role the approved plan, relevant evidence and necessary files only. Keep the full conversation available on demand.

## How to build on current Atlas

The existing [ticket implementation](../../atlas/tickets.py) stores structured proposals and creates engineering jobs when Cole approves. The [Product Owner workflow](../ai/specs/OWNER-01.md) and [engineering handoffs](../ai/specs/LINE-01.md) provide the starting point. The proposed change moves the ticket boundary earlier, before the first planning run.

1. **Extend the existing ticket.** Add a minimal draft before the full proposal fields are known. Keep proposal approval separate from delivery phase. Preserve existing IDs, privacy checks, required review and historical jobs. Require a ticket at every development entry point, including direct jobs and retries.
2. **Build the thread experience.** Add the product sidebar, phase board, pinned plan, three planning modes and Needs me inbox. Store plan revisions and decisions in Atlas so a provider change can resume the same ticket.
3. **Bind jobs to tickets.** Record phase, role, session, run, evidence and time together on each transition. Verify one ticket end to end before enabling two simultaneous sessions of the same owner.
4. **Sequence the repository.** Extend the existing job prerequisites inside a ticket with explicit dependencies between tickets. Test the queue against a disposable repository with two competing workers before any real development. Show which revision each ticket inherited.
5. **Connect the [Updater](../ai/specs/UPDATE-01.md).** Demonstrate packaging, approval, installation and verification separately on a test installation. Add automatic background operation only after the usage controls work.

### Acceptance tests for the vision

- Start with one plain-language message and zero existing issues. Verify the agent drafts four issues, Atlas groups them into two development tickets, and nothing is posted without approval. Simulate a timeout after the second post and confirm retry creates no duplicates.
- Group three sample issues into one ticket and verify each has a check. Two workers racing to claim different tickets in the same repository produce only one writer. Reject the first review and confirm the second ticket stays queued. Integrate the repair and verify the next branch starts from that exact revision.
- A first message creates a ticket before any model runs. A direct development request without a ticket fails.
- Open #241 and #242 under one owner. Run both at once. Pause one, restart Atlas and resume it without leaking messages, files, approvals or charges into the other.
- Exercise all three planning modes. Waiting produces zero model calls. Autonomous planning stops before implementation. Revising an approved plan invalidates the old approval.
- Reject a review and verify that the board, active agent and timeline change together. A stale worker cannot report success after reassignment.
- Exhaust the allowance on one ticket. The other keeps its own budget subject to the global reserve. Mandatory review still applies.
- A failed installation never appears as Done. A successful release links the exact verified build back to each included ticket.

**Success for Cole** means opening any thread and immediately knowing what was agreed, who is working, what is waiting, what it has cost and whether the result is actually usable.
