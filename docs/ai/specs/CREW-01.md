# Agents with switches and a changeable provider

*Last edited 31 December 2026.*

*State: practice. Waits for the owner's decision on the shares.*

## CREW-01 v1

Replaced by version 2 below before release.

28 December 2026. From Cole's requests that evening: every agent and experiment has its own switch, main staff run all week, experiments run only on excess capacity, every agent is easy to move to another AI provider, and agents can shift by usage limits and forecasts. A pretend AI is used until the home server is set up. The shares are proposals. Owner acceptance is pending.

**Outcome.** Atlas has a list of agents. For each one it says whether it may work now, on which provider, and why.

**Starting point.** Code: 6207c3d. Atlas checks one provider at a time and has no notion of an agent. A worker picks its own provider.

**Rules**

- An agent is a name, a duty, a group, a first choice of provider and an optional fallback. The provider is a setting. Changing it keeps the agent and its history.
- Naming an agent only adds conditions. It never lets anything start that was refused before, and never switches a provider on.
- New agents start switched off.
- A provider is chosen when a job starts. A running job never moves.
- A worker that names no agent is treated as before. The loop that will run agents all day must always name one.

**Affected files.** New atlas/crew.py and atlas/test_crew.py. Small changes to atlas/app.py, core.py, fuel.py, worker_api.py, isolated.py, agents.py, recovery.py and their tests, and AGENTS.md for the provider rule.

**Exclusions.** No real provider, no loop that runs all day, no chief of staff, no messages between agents and no change to the page.

1. CREW-1. The owner adds an agent, changes it with the current revision and switches it on or off. Nobody else can. An agent that is off starts nothing. Tests: atlas/test_crew.py and atlas/test_hostile.py.
2. CREW-2. Moving an agent to another provider is one setting. Its next job runs there and its earlier jobs stay on its record. Test: atlas/test_crew.py.
3. CREW-3. An agent runs on its first choice. It shifts to the fallback when the first choice is off, paused or held by its gauge, or when only the first choice is forecast to run out before its reset. If neither may be used, nothing starts and the reason for each is given. A claim on any other provider than the chosen one is refused. Test: atlas/test_crew.py.
4. CREW-4. Main staff each have a share of the week, which builds up evenly until the reset. Past that, they use spare capacity like an experiment. Without a gauge there is no pace. Test: atlas/test_crew.py.
5. CREW-5. Experiments use spare capacity only: what the gauge allows, less what main staff who are on have not used of their shares. Without a gauge there is no known spare capacity, so they do not start. An experiment with a fallback runs where more is spare. Test: atlas/test_crew.py.
6. CREW-6. The rehearsal on a real loopback server shows one agent start a job on the fallback when its first choice runs low, and finish it, with only fake programs. A restored copy has every agent switched off. Tests: atlas/test_agents.py and atlas/test_recovery_tables.py.

**Rollback target.** Revert the implementation commits. The new table and column stay unused.

## CREW-01 v2

28 December 2026. Version 1 with three gaps closed that an independent review by a second Claude found before the merge: which provider keeps room for main staff who shifted, one share across both providers, and a reset more than a week away. From Cole's requests that evening: every agent and experiment has its own switch, main staff run all week, experiments run only on excess capacity, every agent is easy to move to another AI provider, and agents can shift by usage limits and forecasts. A pretend AI is used until the home server is set up. The shares are proposals. Owner acceptance is pending.

**Outcome.** Atlas has a list of agents. For each one it says whether it may work now, on which provider, and why.

**Starting point.** Code: 6207c3d. Atlas checks one provider at a time and has no notion of an agent. A worker picks its own provider.

**Rules**

- An agent is a name, a duty, a group, a first choice of provider and an optional fallback. The provider is a setting. Changing it keeps the agent and its history.
- Naming an agent only adds conditions. It never lets anything start that was refused before, and never switches a provider on.
- New agents start switched off.
- A provider is chosen when a job starts. A running job never moves.
- A worker that names no agent is treated as before. The loop that will run agents all day must always name one.

**Affected files.** New atlas/crew.py and atlas/test_crew.py. Small changes to atlas/app.py, core.py, fuel.py, worker_api.py, isolated.py, agents.py, recovery.py and their tests, and AGENTS.md for the provider rule.

**Exclusions.** No real provider, no loop that runs all day, no chief of staff, no messages between agents and no change to the page.

1. CREW-1. The owner adds an agent, changes it with the current revision and switches it on or off. Nobody else can. An agent that is off starts nothing. Tests: atlas/test_crew.py and atlas/test_hostile.py.
2. CREW-2. Moving an agent to another provider is one setting. Its next job runs there and its earlier jobs stay on its record. Test: atlas/test_crew.py.
3. CREW-3. An agent runs on its first choice. It shifts to the fallback when the first choice is off, paused or held by its gauge, or has nothing left for this agent, or when only the first choice is forecast to run out before its reset. If neither may be used, nothing starts and the reason for each is given. A claim on any other provider than the chosen one is refused. Test: atlas/test_crew.py.
4. CREW-4. Main staff each have a share of the week, which builds up evenly over the seven days before the reset. It is one share, so jobs on either provider count towards it. Past it, they use spare capacity like an experiment. Without a gauge there is no pace. Test: atlas/test_crew.py.
5. CREW-5. Experiments use spare capacity only: what the gauge allows, less what main staff who are on have not used of their shares. That room is kept on each one's first choice, or on its fallback when the first is off, paused, held by its gauge or forecast to run out. Without a gauge there is no known spare capacity, so they do not start. An experiment with a fallback runs where more is spare. Test: atlas/test_crew.py.
6. CREW-6. The rehearsal on a real loopback server shows one agent start a job on the fallback when its first choice runs low, and finish it, with only fake programs. A restored copy has every agent switched off. Tests: atlas/test_agents.py and atlas/test_recovery_tables.py.

**Rollback target.** Revert the implementation commits. The new table and column stay unused.
