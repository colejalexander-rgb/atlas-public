# A check uses the allowance too

*Last edited 31 December 2026.*

*State: practice. Waits for real readings, to measure how large a check is next to a job.*

## CHECK-01 v1

29 December 2026. From Cole's request on 28 December to "include systems that will measure and estimate usage to ensure we don't run out before reset". The loop has a second agent read every result. Atlas learned of such a check only when its verdict arrived, so the gauge took it for the owner's own use, and a check that crashed left no trace. atlas/ACTIVATION.md asks for this before a real provider may run. The limits are proposals. Owner acceptance is pending.

**Outcome.** An agent's check is announced before it begins, held back by the same limits as any job, and counted.

**Starting point.** Code: CREW-02 (pull request 65).

**Rules**

- Announcing a check only adds conditions. It gives no permission that a reviewer did not have.
- What a check may use is decided before it begins. A verdict that was worked for is never thrown away because a limit was reached meanwhile.
- A review by a person, or by anyone who names no agent, is as before.

**Affected files.** New atlas/checks.py and atlas/test_checks.py. Small changes to atlas/app.py, reviews.py, crew.py, fuel.py, loop.py, recovery.py, their tests and atlas/ACTIVATION.md.

**Exclusions.** No real provider, no change to the page, no measuring of how much larger or smaller a check is than a job. Both count as one.

1. CHECK-1. A reviewer announces a check of the latest passed attempt for an agent and a provider. It is refused when the agent may not work on that provider now, for the reasons that hold a job: the stop, a switch, a pause, the gauge or no spare capacity. An agent cannot check its own work. A review that names an agent needs an announced check by the same reviewer. Test: atlas/test_checks.py.
2. CHECK-2. The gauge and the agent's share count a check as one job on its provider, from its announcement. It ends with its verdict or, without one, at the task's time limit. Test: atlas/test_checks.py.
3. CHECK-3. A check that died can be announced again, and both count. After three without a verdict on one attempt, no further check by an agent begins. Another reviewer can still review it, and the owner can cancel the task. Test: atlas/test_checks.py.
4. CHECK-4. The loop announces each check before it reads the result, and a refused check leaves the other work going. Test: atlas/test_loop.py.

**Rollback target.** Revert the implementation commits. The new table stays unused.
