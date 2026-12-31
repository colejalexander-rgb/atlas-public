# Agents read the text of their jobs

*Last edited 31 December 2026.*

*State: practice.*

## READ-01 v1

29 December 2026. Until now every agent got the same fixed words, because workers took no instructions from Atlas. Cole was asked on 29 December "Let agents read the text of the jobs you give them?" and chose "Yes, any allowed sign-in": any sign-in that the owner allows to create jobs may also instruct an agent. Owner acceptance of the result is pending.

**Outcome.** The text of a job reaches the agent that does it, whoever was allowed to create the job.

**Starting point.** Code: b7ae71c. atlas/agents.py starts every worker with the same prompt. Atlas stores a job's text of up to 200 characters and never changes it.

**Rules**

- The text is only ever the prompt. It never becomes a command, an option, a path, a test or the name of a protected file. Those still come from whoever starts the loop.
- Fixed words come before the text and say that it is a job from Atlas.
- No sign-in gains a permission in Atlas. Creating a job still needs the task scope.
- Atlas refuses a job whose text looks like a password, token or key, as it does elsewhere.
- Only fake programs run.

**Affected files.** atlas/agents.py, core.py, fake_provider.py, index.html, their tests, atlas/README.md, atlas/ACTIVATION.md and the Human Read-Me.

**Exclusions.** No instructions longer than 200 characters, no passing on of what the checker said, no change to who may create jobs, no real provider.

1. READ-1. The loop gives a job's text to the program that does the job, as one argument that begins with fixed words. Text that looks like an option, a command or several lines stays plain text there. The fake program repeats the text in its output, so the log of the attempt shows what it was given. Test: atlas/test_loop.py.
2. READ-2. A job whose text looks like a secret is refused, from the owner and from any other sign-in, and nothing is stored. Test: atlas/test_loop.py.
3. READ-3. Atlas's page says that agents read the text and that the work is still simulated. A refusal says why beside the button. Test: atlas/smoke_jobs.py.

**Rollback target.** Revert the implementation commits. Jobs already given stay, and agents get the fixed words again.
