# Custom agents: written, tried, put in use, taken back

*Last edited 31 December 2026.*

*State: practice.*

## OWN-01 v1

29 December 2026. Cole asked to "build the underlying infrastructure to create and deploy custom agents in harness, not just the prebuilt ones we talked about". Read as: in Atlas, which runs the agents. The desktop program named Harness is not in Atlas and is not touched. Owner acceptance is pending.

**Outcome.** The owner writes how an agent works in their own words. Atlas keeps every version, tries a new one on a real job first, puts it in use when the owner says so, and goes back to an earlier one in one step.

**Starting point.** Code: READ-01 (pull request 74). An agent has a name, a duty, a provider and a switch. The duty is only shown. Every agent works by the same fixed words.

**Rules**

- Only the owner writes a version, starts a trial and puts a version in use. Any sign-in that may create jobs can still give jobs, as before.
- A version never changes after it is written. A correction is a new version.
- Instructions are only ever part of the prompt. They cannot choose a command, a folder, a test, a protected file or a provider, and they switch nothing on.
- A trial is an ordinary job. The stop, the switch, the pauses, the gauge and the independent check hold for it too.
- An agent without a version works by the fixed words, as before.
- Only fake programs run.

**Affected files.** New atlas/versions.py and atlas/test_versions.py. Small changes to atlas/app.py, core.py, crew.py, worker_api.py, isolated.py, agents.py, recovery.py and their tests.

**Exclusions.** The page comes in its own pull request. No instructions for the checker yet, no choice of folder or test per agent, no agent that writes or starts another agent, no schedule, no real provider.

1. OWN-1. The owner adds a version with instructions of up to 4,000 characters and an effort. Atlas numbers it, refuses text that looks like a secret, and never changes it. Other sign-ins can read versions and not write them. Test: atlas/test_versions.py.
2. OWN-2. The owner starts a trial job for one version. It counts as tried once an attempt made with it passed and an independent check approved it. A version that was not tried cannot be put in use. Test: atlas/test_versions.py.
3. OWN-3. The owner puts a tried version in use, an earlier tried one again, or none. The agent's next attempt follows it. A run under way is not disturbed, and the agent's switch stays as it was. Test: atlas/test_versions.py.
4. OWN-4. Atlas decides at the claim which version applies, refuses a worker that brings another, and keeps the version with the attempt. Test: atlas/test_versions.py.
5. OWN-5. With the real loop and fake programs, the instructions in use reach the program for each provider, before the job's text. Test: atlas/test_versions.py.

**Rollback target.** Revert the implementation commits. The new table and columns stay unused, and agents work by the fixed words.
