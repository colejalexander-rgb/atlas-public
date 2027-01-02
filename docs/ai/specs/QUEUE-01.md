# One message becomes tickets, and one writes at a time

*Last edited 2 January 2027.*

*State: practice. Waits for its live workflow, which is not built.*

## QUEUE-01 v1

2 January 2027. Batch K4 of issue 242, from issues 228 and 232.

**Outcome.** On made-up records, one message becomes ordered draft tickets, and one at a time changes a repository.

**Starting point.** Code: main at 33e8d2a.

**Reuse.** OWNER-01's ticket and private check, and an ordinary job with its lease, review and acceptance.

**Numbers.** A draft ticket has a private number, T-n, linked to its published issues. The active one holds its repository's place.

**Exclusions.** Not mounted in the running Atlas, so no table, endpoint or page there. No network, GitHub writing, real model, schedule or key. The test writes the board.

**Affected files.** New: atlas/intake.py and atlas/test_intake.py. Changed: pages and the tools' lists.

**Way back.** Revert.

1. QUEUE-1. Intake. A message is stored before any model is asked. A stand-in drafts four issues in two ordered tickets. Only the exact shown text, after the private check and a yes, is published. A lost answer after the second issue and a retry give no duplicate.
2. QUEUE-2. Planning. Two sessions of one Product Owner keep their own history and approvals, and a session cannot act on another ticket. Planning together is the default, and draft or autonomous can be chosen per ticket. No mode starts a build, which needs its own yes for the exact plan.
3. QUEUE-3. Order. The board shows phase, agent, activity and why work waits. Of two workers that race in a disposable repository only one may write. A failed review is repaired while the next ticket waits, and that one starts from the merged commit. A plan whose files changed goes back to its owner. Waiting asks no model.
4. QUEUE-4. Delivery. A merged ticket waits for a yes to release. Done means the installed version holds its commit.
