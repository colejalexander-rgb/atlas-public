<!-- Last edited 1 January 2027 -->
**Phone summary** — What can the owner do now? What remains blocked or needs a decision?

## User outcome and scope
If the owner can see the change, add a file to atlas/whats-new/ (NEWS-01).
Say whether this change is **small or large** by [the rule](../docs/ai/DEVELOPMENT.md#small-changes-and-large-ones), and for a small one why in one line. Include the request source, the outcome and what is left out. For a large change add the baseline spec ID and revision, or quote the owner's agreement that stands in for it, and the affected packages and ordered dependencies.

**Reuse** — For new capabilities, name the existing or open-source candidate, the choice and any gap. [Guidance](../docs/ai/DEVELOPMENT.md#reuse-before-building)

## Acceptance evidence
Give the tested SHA and environment once. List each command or check, the expected result and the actual result. For a large change cover each applicable SPEC.md outcome. Link reusable evidence and summarize failures. Distinguish simulations from live passes. Say what was skipped.

## Independent review
Large changes only: record reviewer, commit, deviations and unresolved risks. Include authorization, retries and restore checks where relevant. For a small change write "not needed: small". At any size, name known risks and label self-review.

## Rollback and handoff
Say how to undo it. A small change needs no handoff file unless work is left open. For a large change add the data recovery path and one next action or command. On a provider switch include the task ID and first unresolved check. For work that belongs to a task in Atlas, add a line of its own, `Task: the-id`. The Development screen reads it.

## Demonstration and decision
Large changes: record owner decision, release verification, rollback drill, roadmap update and dated handoff link. Where there is something to see, show expected and actual results by criterion. Mark missing evidence pending.
