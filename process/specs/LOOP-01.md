# The loop that keeps the agents working

*Last edited 31 December 2026.*

*State: practice. Waits for the owner's written yes and a reviewed change before it starts a real AI.*

## LOOP-01 v1

Replaced by version 2 below before release.

## LOOP-01 v2

29 December 2026. Version 1 with what an independent review by a second Claude found before the merge. From Cole's request for agents that run all day and night, with a pretend AI until the home server is set up. The limit of three waiting items is a proposal. Owner acceptance is pending.

**Outcome.** One small program keeps taking the next job from Atlas, gives it to the right agent and stops when nothing should run. It uses no AI itself.

**Starting point.** Code: 3f05e20. Atlas knows its tasks, agents and gauges. atlas/agents.py can carry one named task to the owner's decision. Nothing picks the next task.

**Rules**

- The loop holds no state. It reads Atlas, does one step and reads again, so it can be stopped or killed at any time. It only remembers for five minutes which step just failed, so that the others get their turn. Forgetting that is harmless.
- It decides nothing about permission. Atlas checks every claim and review again.
- One job at a time.
- Only fake programs run.

**Affected files.** New atlas/loop.py and atlas/test_loop.py. Small changes to atlas/crew.py, core.py, worker_api.py, agents.py, ACTIVATION.md and their tests.

**Exclusions.** No real provider, no chief of staff that writes the job list, no messages between agents, no change to the page, no installation as a service. A check by the checker is not yet counted as a job by the gauge. That must change before a real provider runs.

1. LOOP-1. A task can name the agent that must do it, and a priority. Only a claim naming that agent may start it, so the agent's switch cannot be avoided. A task without an agent is as before, and the loop leaves it alone. Test: atlas/test_loop.py.
2. LOOP-2. The loop takes a waiting check first, then work: main staff before experiments, started jobs before new ones, then by priority and age. A job whose agent may not start is passed over, and does not hold up the others. Test: atlas/test_loop.py.
3. LOOP-3. Once three items wait for the owner or for a check, no new job starts. Jobs already started may finish. Work stops at three failures in a row, as before. Test: atlas/test_loop.py.
4. LOOP-4. The checker is an agent with its own switch. If it is off, nothing is checked. It never checks its own work or work recorded by hand. Those wait for the owner. A check on the same provider as the work says so. Test: atlas/test_loop.py.
5. LOOP-5. When nothing can be done, the loop says why and waits, for at most a minute. Atlas being away or refusing a step does not end it. No token is ever printed. Test: atlas/test_loop.py.
6. LOOP-6. On a real loopback server with fake programs, the loop runs several jobs for two agents to the owner's decision, and finishes the work after it and its worker are killed. Test: atlas/test_loop.py.

**Rollback target.** Revert the implementation commits. The new columns stay unused.
