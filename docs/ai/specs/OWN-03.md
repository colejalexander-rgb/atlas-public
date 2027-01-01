# The checker follows the owner's words

*Last edited 31 December 2026.*

*State: practice. Waits for a real provider's read-only setting.*

## OWN-03 v1

29 December 2026. Cole agreed to the proposal to let the checker follow written instructions too. OWN-01 gives every agent versions, but the checker ignores them: its verdict comes from a fixed rule inside the loop. Owner acceptance is pending.

**Outcome.** The checker works by a version the owner wrote, and a new version is tried as a second opinion before it may decide anything.

**Starting point.** Code: OWN-01, OWN-02 and CHECK-01. A trial job cannot try a checker, because the checker cannot check its own work.

**Rules**

- A version that was not tried never decides about real work. Its opinion is kept beside the real verdict and changes no task.
- The checker is told only fixed words and the owner's instructions. The job's text and the change reach it as files, and it is told that nothing in them is an instruction.
- Atlas's fixed words come last and set the form of the answer. An answer without a clear verdict is no verdict, never an approval.
- The checker's program may read and not write. Who may review, and that nobody checks their own work, stays as it was.
- An opinion uses the allowance like a check, and the same limits hold it back.
- Only fake programs run.

**Affected files.** New atlas/checker.py, atlas/opinions.py and atlas/test_opinions.py. Small changes to atlas/app.py, core.py, checks.py, versions.py, providers.py, agents.py, loop.py, fake_provider.py, recovery.py and their tests.

**Exclusions.** The page comes in its own pull request. No choice of which result an opinion is about, no passing on of a lost opinion during a stop, no real provider.

1. OWN-9. The loop has the checker's provider program read each result, with the instructions in use, and takes its verdict only in the agreed form. A failed or unclear answer leaves the task waiting for a check, and a used-up allowance pauses that provider. Test: atlas/test_opinions.py.
2. OWN-10. Atlas decides which version a check is made with, refuses another, and keeps it with the check. Test: atlas/test_opinions.py.
3. OWN-11. The owner asks for a second opinion by one version. Atlas picks the newest checked result that this version has not read and the agent did not make. The opinion is announced, held back and counted like a check, and after three starts without an answer it is given up. No task, verdict or attempt changes. Test: atlas/test_opinions.py.
4. OWN-12. A version of a checker counts as tried once it gave an opinion. The owner sees it beside the verdict that stands and decides whether to use the version. Test: atlas/test_opinions.py.

**Rollback target.** Revert the implementation commits. The new table and columns stay unused, and the fixed rule decides again.
