# Implement, review and retry within limits

*Last edited 1 January 2027.*

*State: installed.*

## AGENT-01 v1

28 December 2026. Issue #19, roadmap AG1 to AG5c, E3 and E6. Proposed scope. Owner acceptance is pending.

**Outcome.** A task goes from the queue through a simulated Claude implementation, checks and a separate simulated ChatGPT review to Cole's decision. It survives crashes, never repeats an action, stops by itself when it should, and says why.

**Starting point.** Code: the head of the ARCH-01 branch, 3166718682ae. Atlas already has one lease at a time, isolated worktrees, attempt and time limits, replay by request ID, provider pauses for quota and billing, cancellation, revocation and usage per attempt. It has no reviewer, no pause between retries, no stop after repeated failures, no reason on a cancellation, and a killed worker leaves its worktree behind.

**Affected files.** atlas/reviews.py, atlas/agents.py and their tests are new. Small changes to core.py, app.py, limits.py, worker_api.py, isolated.py, fake_provider.py and the Work section of the page. New columns only. Old tasks and requests behave as before.

**Fixture defaults, for tasks that ask for review:** one worker, up to 5 attempts of 600 seconds, a wait of 30 seconds after a failure that doubles to at most 600, and a stop after 3 failures in a row. A review that asks for changes counts as a failure.

**Rules**

- Who may do what comes from the credential, never from text a model wrote. An identity that can review cannot also work on tasks. The owner decides and does not review.
- A review covers one attempt and its commit. A new attempt needs a new review.
- Only fake programs run. Nothing here enables a real provider, spends money, merges or deploys.

**Exclusions.** Live credentials, subscription checks, real or unattended provider calls, paid fallback, more than one worker, deployment.

1. AGENT-1. A rehearsal on a real loopback server runs queue, lease, isolated worktree, implementation, tests, review, correction, second test, second review and owner decision. Accepting before an approval of the latest attempt is refused through the API. A worker cannot review, a reviewer cannot work, and the owner cannot review. Dependencies, revision, attempt, lease expiry, commit and evidence are stored.
2. AGENT-2. A claim during the wait is refused and says when to try again. After three failures in a row claims are refused until the owner lets the task continue. Quota, unclear billing, a missing approval, a stale lease and a stop each have their own reason and next step. The attempt limit still holds. A run the owner ended with Stop uses an attempt and is not one of the failures in a row (1 January 2027).
3. AGENT-3. With a crash before the work, a crash after it, a repeated finish, a cancellation, a revoked worker and a late result, every attempt is kept, and there is one result, one usage entry and at most one acceptance. The coordinator starts again from Atlas's records alone. Worktrees of dead workers are removed, and only in a repository marked disposable. A live worker's worktree and the owner's own worktrees stay.
4. AGENT-4. Each attempt shows provider, model, time, effort, result, review, usage and acceptance, with unknown written as unknown. One failed attempt, one retry and one independent review give one accepted feature. A cancellation keeps its reason. Text that looks like a credential is refused.
5. AGENT-5. atlas/ACTIVATION.md has a list per provider that starts with everything off: permission, what each provider supports without a person present, cost limits, keeping room for interactive use, and the emergency stop. Facts about providers have a source and a date. The manual way through the same steps is shown to work without any worker.

**Rollback target.** Revert this branch. Older code ignores the new columns only on a copy taken before the upgrade, so restore the backup with it, as HOST.md section 5 says.
