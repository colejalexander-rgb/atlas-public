# The Test Engineer, who writes the tests before the work

*Last edited 31 December 2026.*

*State: practice. Waits for its review, the update on the desktop and a first real ticket.*

## LINE-03 v1

31 December 2026. The third part of "a main sdlc flow of connected agents" that the owner asked for and approved on 30 and 31 December. It refines LINE-01 and LINE-02. Owner acceptance is pending.

**Outcome.** For a ticket, a Test Engineer first writes tests from its checks. They fail, because the work is not done yet. The Code Reviewer reads them, and then the Software Developer starts by itself. It has to make them pass and cannot change them. The owner still decides about the finished work.

**Starting point.** Code: 6f658843e76e. The Developer writes both the change and the test that judges it. In the first real job of 31 December the Reviewer only read, the test covered what the Developer had thought of, and a case that nobody had thought of was found by hand.

**Rules**

- Tests first is the owner's choice at each approval, with or without a design. The page proposes it for a large ticket. Without it an approval does what it does today, to the letter.
- All jobs of a ticket are made in the same moment as the approval, or none. They are one workflow. Tests are written after an accepted design and before the work.
- The one who writes the tests is another agent than the one who does the work.
- The tests are one file, named after the ticket. The computer that does the job refuses any other change, outside the sandbox. It also runs them on the project as it is. They count only when they run to the end and at least one fails by a failed check. A test that breaks, is skipped or passes with all others is no result.
- Those tests pass on without the owner once an independent review approved them. The owner allows it for this one ticket by approving it that way, and the page says so before the press. Only that approval can allow it. Nothing else is accepted without the owner, neither a design nor the work.
- The owner can send such tests back with words at any time. Work that was built on them is then made again.
- The work has to pass the project's test and these tests. It fails when it changes them.
- Every agent stays off until the owner switches it on.

**Affected files.** atlas/tickets.py, atlas/isolated.py, atlas/proof.py, atlas/agents.py, atlas/agents_home.py, atlas/projects_here.py, atlas/reviews.py, atlas/workflow.py, atlas/results.py, atlas/worker_api.py, atlas/fake_provider.py, the ticket and job pages, install/agents/test-engineer.txt and tests.

**Exclusions.** The release step and its key for GitHub. Sending work back by an agent other than the Reviewer. Projects that keep their tests elsewhere than in `atlas/`, and test programs other than unittest. Atlas makes no agent and switches none on.

1. FIRST-1. An approval with tests first makes all jobs in one workflow with the right agents, needs and file, once also when asked twice, and none when any part is refused or both agents are the same. Without it nothing differs from today. Test: atlas/test_tickets.py.
2. FIRST-2. Tests that fail now by a failed check are a pass for their job. Tests that all pass, break, are skipped or never ran are not, and neither is a change to any other file. Test: atlas/test_first.py.
3. FIRST-3. After an approved review the tests count as accepted and the work starts. A review that asks for changes, a job that was not allowed to pass on, a design and the work itself never do. No limited sign-in can give that permission. Test: atlas/test_first.py.
4. FIRST-4. The work begins with the tests in its folder, has to pass them and the project's test, and fails when it changes them. Test: atlas/test_first.py.
5. FIRST-5. The owner sends passed-on tests back with words. The work built on them is taken back, and the next try is told the words. Test: atlas/test_first.py.
6. FIRST-6. The page: the choice at a ticket with what it allows, and what became of the tests, by keyboard and at 390 pixels. Test: atlas/smoke_design.py.

**Rollback target.** Revert the implementation commits. The one new column stays unused.
