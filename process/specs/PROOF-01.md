# A pass shows that the tests ran

*Last edited 31 December 2026.*

*State: practice. Waits for a project's own tests on the owner's computer.*

## PROOF-01 v2

31 December 2026. From the night's security check. Version 2 adds a test program's settings and looks for stand-ins in every folder that tests may run in. Refines TEAM-01 and GATE-03. It has to be in before the loop starts a real AI. Owner acceptance is pending.

**Outcome.** When Atlas says that a job passed, its tests really ran to their end. A test program that ended early, ran nothing or was replaced does not count as a pass.

**Starting point.** Code: 0d07d47a40f0. A job passes when its test command ends with exit code 0. The job's own code runs inside that command, so it can end it early with 0, by mistake or not.

**Rules**

- The proof is what the test program prints when it is done: how many tests ran and that all went well. Python's unittest and pytest are known. For any other test the person at that computer writes what it prints, beside the test's command.
- A job of a named project always needs the proof. So does every run of a real AI. A run by hand with a scripted worker may go without.
- A change may not add a file that Python would take for a part of itself or of the test program. Tests may run in any folder, so every folder counts, except one that was a package before the change.
- A change may not add a file with settings for the test program, as such a file can leave tests out. Changing one that was there before is for the list of protected files.
- The words of a refusal say what was missing. The exit code and the log stay as they are.
- This is no guard against code that prints a false ending on purpose. The Code Reviewer and the owner still read the change, and the guide says so.

**Affected files.** New: atlas/proof.py, test_proof.py. Changed: atlas/isolated.py, projects_here.py, agents.py, install/first-job/first_job.py, their tests, atlas/README.md, ACTIVATION.md.

**Exclusions.** No count from an earlier run to compare with. No change to stored results. Nothing is switched on.

1. PROOF-1. No proof, no pass. A test that ends early with exit code 0, runs no test, or skips all of them is a failed attempt that says why. A real ending with enough tests passes. Test: atlas/test_proof.py.
2. PROOF-2. What the person writes. The list of projects may say for a test what it prints and how many tests are the least. A pattern that is not right starts nothing. Test: atlas/test_projects_here.py.
3. PROOF-3. A stand-in for Python. A change that adds such a file, or new settings for the test program, fails and names it. Changing a file that was there before, or adding any other, does not. Test: atlas/test_proof.py.
4. PROOF-4. Always asked. Every job that the loop starts asks for the proof, and a real AI's run without it is refused before it begins. Test: atlas/test_proof.py and test_loop.py.

**Rollback target.** Revert the implementation commits. Nothing stored changes.
