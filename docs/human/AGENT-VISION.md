# Atlas · From an idea to a working change

> **Future proposal.** [Approved plan #216](https://github.com/colejalexander-rgb/atlas-public/issues/216) governs current work. Reuse [#208](https://github.com/colejalexander-rgb/atlas-public/issues/208). A ticket thread groups linked GitHub issues for execution. It does not replace the issue tracker. Atlas writes and server-run Product Owners await the ten-ticket decision.

**Proposed experience** · You describe what you want once. Atlas handles the tickets, coordinates the work and shows you what changed.

![Example conversation and queue. A reviewer checks that Job Search remembers the selected job. Keyboard navigation waits so it can use that fix.](images/agent-vision.png)

## What you control

**How much you help plan.** Atlas defaults to **Plan with me**. Choose **Draft for review** to come back to a recommendation, or **Plan autonomously** to let the owner settle routine details within your limits. You still decide when coding can start.

**What gets published.** The Product Owner writes and groups the GitHub issues. You can approve the batch in one go or keep it private. Atlas asks separately before a change goes live.

## What Atlas handles

- **Organizing the work.** Tell the Chief of Staff or go straight to an app’s Product Owner. Atlas creates a ticket before any agent starts. Each change gets its own conversation, like a Claude thread. The same owner can have several open.
- **Preventing conflicts.** Plan several tickets together, then let Atlas build one at a time in the same repository. If review finds a problem, the first ticket gets fixed before the next starts. Waiting uses no AI.
- **Showing progress.** Each ticket shows its phase, who’s working and why it might be waiting. The Product Owner plans, the Implementer builds, the Reviewer checks, and the Updater confirms the approved version works after installation.

If you close Atlas and come back tomorrow, **Needs me** shows your decisions. **Now** shows active work. **Next** shows what will start and why.

[Optional implementation details and full agent diagram](AGENT-DETAILS.md)
