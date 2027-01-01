# Giving an agent a job on the page

*Last edited 31 December 2026.*

*State: practice.*

## GIVE-01 v1

29 December 2026. From Cole's wish of 28 December for agents that run all day and night and a dashboard that shows what they do. LOOP-01 lets a job name its agent, but only a program could create one. Owner acceptance is pending.

**Outcome.** In the Agents section, the owner writes one job for an agent, says how soon, and sees which jobs that agent still has open.

**Starting point.** Code: FUEL-02 (pull request 70). Atlas already stores the agent and the priority of a job (atlas/crew.py), and the loop acts on them (atlas/loop.py).

**Rules**

- The page adds no rule of its own. Atlas checks what is sent and refuses what does not fit.
- Every job given here needs an independent check before the owner can accept it.
- Giving a job switches no agent on. A job for an agent that is off waits.
- The page says that only a pretend AI does the work, and that it does not read the job's text yet.

**Affected files.** atlas/index.html, new atlas/smoke_jobs.py, verify.py and the Human Read-Me. No change to the server.

**Exclusions.** No longer instructions than Atlas's 200 characters for a title, no change to a job after it is given, no jobs that repeat, no agent that gives jobs to others, no real provider.

1. GIVE-1. The owner gives a job to the chosen agent with one form, and how soon it should go. Atlas stores that agent, that priority and that a check is needed. A sign-in that may not create jobs is not offered the form. Test: atlas/smoke_jobs.py.
2. GIVE-2. An agent shows its open jobs with their state, those that wait for the owner first. The list follows the check every 30 seconds. Test: atlas/smoke_jobs.py.
3. GIVE-3. What is being typed survives that check, and a refusal says why beside the button and keeps what was typed. Test: atlas/smoke_jobs.py.

**Rollback target.** Revert the implementation commits. Jobs already given stay, and work as before.
