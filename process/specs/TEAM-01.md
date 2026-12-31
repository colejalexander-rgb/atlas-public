# The Software Developer and Code Reviewer

*Last edited 31 December 2026.*

*State: practice. Waits for the owner's written yes and a reviewed change before a real AI runs.*

## TEAM-01 v1

30 December 2026. The owner asked for a development line of connected agents and queued its building. Refines LOOP-01, READ-01, OWN-01, CHECK-01 and GATE-03. Owner acceptance is pending.

**Outcome.** The owner gives a job to the Software Developer on a named project. It is done with the model, instructions and tests chosen for it, and read by the Code Reviewer, who sees the files around the change. The owner decides on the result.

**Starting point.** Code: b03e249c240c. Every agent uses its provider's default model. The loop starts a pretend AI on one folder with one test. A job's text ends at 200 characters. A checker sees the job and the change only.

**Rules**

- A job names a project and a test. What the names mean stands only on the worker's computer.
- The loop decides nothing about permission. Atlas checks every claim and review itself.
- Real programs stay off unless the person at that computer switched them on there, and the owner's yes is needed for the merge that allows it and for each first use.
- How much of the week stays free is set where it is today, in the fuel gauge (FUEL-01). Nothing new is needed for a stricter trial week.
- One provider reviewing its own work is labelled as such.

**Affected files.** atlas/core.py, versions.py, providers.py, agents.py, loop.py, isolated.py, checker.py, gate.py, gatekeeper.py, index.html, their tests, GOALS.md, ACTIVATION.md. New: atlas/briefs.py, projects_here.py, reading.py, ways.py.

**Built in parts.** First what a job and a version hold and what the gateway enforces (TEAM-1 to TEAM-5 in Atlas itself). Then the Reviewer's files and the loop. Then the page. Each part is reviewed and merged by itself, and a criterion counts as met only when the last part it needs is merged.

**Exclusions.** No Codex. No merging, pushing or pull request by an agent. No job written by an agent. No more than one job at a time by default. Nothing is installed or switched on.

1. TEAM-1. Model. A version of an agent's instructions names its model, or none for the provider's default. The program is started with it, the attempt records the model that answered, and the page shows both when they differ. Test: atlas/test_versions.py.
2. TEAM-2. Only that model. When a version names a model, the gateway refuses a request for any other one, and the log says which was asked for. Tried on 30 December 2026 with Claude Code 2.1.358 against a stand-in: a short run asks for the named model alone. Test: atlas/test_gate.py.
3. TEAM-3. Project and test. A job names a project and one of its tests. An unknown name starts nothing, and the page says what is missing and on which computer. A name that looks like a path, an option or a command is refused when the job is written. Test: atlas/test_briefs.py, test_projects_here.py and test_loop.py.
4. TEAM-4. Protected files of a project cannot be changed by a job. A job that changes one fails and says which. Test: atlas/test_projects_here.py and test_loop.py.
5. TEAM-5. Details. A job may have up to 8,000 characters of details with line breaks. The owner sees them as they are stored, with invisible characters taken out. They reach the Developer and the Reviewer as stored, never as an option or command, and text that looks like a secret is refused. The overview says only that there are details, so it stays short. A job without them behaves as before. Test: atlas/test_briefs.py and test_loop.py.
6. TEAM-6. Surroundings. The Reviewer can read the project before and after the change, and cannot write to it. What was left out for size is named to the Reviewer and in the review. Test: atlas/test_checks.py.
7. TEAM-7. No influence. Instruction and settings files that the change adds or edits are shown to the Reviewer as part of the change, and steer neither it nor its program. Test: atlas/test_checks.py.
8. TEAM-8. Real or pretend. With nothing set, the loop starts only the pretend AI. With the option but without the network, sign-in or sandbox, it starts nothing and says which is missing. It never falls back from real to pretend or the other way. Test: atlas/test_loop.py.
9. TEAM-9. Interrupted. Killing the loop, the worker or Docker at any step loses no accepted result, does no job twice, and leaves no container or gateway. Test: atlas/test_loop.py.
10. TEAM-10. On the page. The forms for agents and jobs show the new fields at 320, 390, 768 and 1440 pixels in both themes, with a label on each control and nothing scrolling sideways. Test: atlas/smoke_versions.py and smoke_jobs.py.

**Rollback target.** Stop the loop, then revert the implementation commits. New columns stay and are ignored.
