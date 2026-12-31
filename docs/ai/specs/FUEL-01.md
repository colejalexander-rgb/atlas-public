# Fuel gauge for the weekly allowance

*Last edited 31 December 2026.*

*State: practice. Waits for the owner's decision on the percentages, then a real account.*

## FUEL-01 v1

Replaced by version 2 below before release.

28 December 2026. From Cole's request that evening to use the whole weekly allowance through agents that run all day, with a pretend AI until the home server is set up. The percentages and times are proposals. Owner acceptance is pending.

**Outcome.** Atlas decides how much of a weekly allowance agents may use now, keeps the rest for Cole, and lets go of more as the reset comes closer.

**Starting point.** Code: acacec6. The owner can already type in a dated reading of what is left and when it resets, and Atlas shows it. Nothing acts on it. atlas/ACTIVATION.md asks for room to be kept for Cole and says Atlas does not enforce it.

**Defaults, all changeable by the owner per provider:** keep 40% with more than three days to the reset, 20% from three days to one, and 5% on the last day. The gauge starts switched off.

**Rules**

- The gauge only holds work back. It never switches a provider on, clears a pause or starts anything.
- A reading that is missing, older than an hour, without a reset time or from before the last reset allows nothing.
- The check is made when an attempt starts. A running attempt is not cut off by it. The time limit of the task still holds.

**Affected files.** New atlas/fuel.py and atlas/test_fuel.py. Small changes to atlas/app.py, core.py, costs.py, worker_api.py, agents.py, recovery.py and their tests, and atlas/ACTIVATION.md.

**Exclusions.** No real provider, no automatic reading of an account, no loop that runs all day, no job list and no change to the page. The page is being restyled separately and the gauge is added to it afterwards.

1. FUEL-1. With the gauge on, a claim is refused when what is left is at or below what is kept for that time, and allowed above it. The amounts change at exactly three days and one day before the reset. Test: atlas/test_fuel.py.
2. FUEL-2. A missing, stale, undated or expired reading refuses the claim and says which it is. An optional reading of the five-hour limit holds work at 10% or less until that limit resets. Test: atlas/test_fuel.py.
3. FUEL-3. Every refusal says why in plain words, and the overview says when work could start again if nothing else is used. Test: atlas/test_fuel.py.
4. FUEL-4. Only the owner changes the settings, with the current revision, and the amount kept cannot grow as the reset comes closer. With the gauge off, claims behave as before. Work that uses no provider is never held. Tests: atlas/test_fuel.py and atlas/test_hostile.py.
5. FUEL-5. The rehearsal on a real loopback server shows work held early in the week, started closer to the reset and finished, with only fake programs. Test: atlas/test_agents.py.

**Rollback target.** Revert the implementation commits. The new table and columns stay unused.

## FUEL-01 v2

Replaced by version 3 below before release.

28 December 2026. Version 1 with measuring and a forecast added, which Cole asked for that evening before anything was published. From Cole's request that evening to use the whole weekly allowance through agents that run all day, with a pretend AI until the home server is set up. The percentages and times are proposals. Owner acceptance is pending.

**Outcome.** Atlas measures how fast a weekly allowance goes, estimates whether it lasts until the reset, and lets agents use only what Cole is not expected to need.

**Starting point.** Code: acacec6. The owner can already type in a dated reading of what is left and when it resets, and Atlas shows it. Nothing acts on it. atlas/ACTIVATION.md asks for room to be kept for Cole and says Atlas does not enforce it.

**Defaults, all changeable by the owner per provider:** keep 40% with more than three days to the reset, 20% from three days to one, and 5% on the last day. The gauge starts switched off. Until five jobs are measured, one job counts as 5% of the week.

**Rules**

- The gauge only holds work back. It never switches a provider on, clears a pause or starts anything.
- A reading that is missing, older than an hour, without a reset time or from before the last reset allows nothing.
- An estimate is made only from measured readings. With too few of them it reads unknown, and the cautious default applies.
- The check is made when an attempt starts. A running attempt is not cut off by it. The time limit of the task still holds.

**Affected files.** New atlas/fuel.py and atlas/test_fuel.py. Small changes to atlas/app.py, core.py, costs.py, worker_api.py, agents.py, recovery.py and their tests, and atlas/ACTIVATION.md.

**Exclusions.** No real provider, no automatic reading of an account, no loop that runs all day, no list of agents or experiments, no job list and no change to the page. The page is being restyled separately and the gauge is added to it afterwards.

1. FUEL-1. With the gauge on, a claim is refused when what is left, less one job, is at or below what is kept for that time, and allowed above it. The amounts change at exactly three days and one day before the reset. Test: atlas/test_fuel.py.
2. FUEL-2. A missing, stale, undated or expired reading refuses the claim and says which it is. An optional reading of the five-hour limit holds work at 10% or less until that limit resets. Test: atlas/test_fuel.py.
3. FUEL-3. Every refusal says why in plain words, and the overview says when work could start again if nothing else is used. Test: atlas/test_fuel.py.
4. FUEL-4. Only the owner changes the settings, with the current revision, and the amount kept cannot grow as the reset comes closer. With the gauge off, claims behave as before. Work that uses no provider is never held. Tests: atlas/test_fuel.py and atlas/test_hostile.py.
5. FUEL-5. The rehearsal on a real loopback server shows work held early in the week, started closer to the reset and finished, with only fake programs. Test: atlas/test_agents.py.
6. FUEL-6. Atlas works out from the readings of the last four weeks how much Cole uses per day and how much one job uses. Time with a job in it is kept apart from Cole's own use. A reset, a refill or a gap between weeks is never counted as use. Cole's use needs 24 hours of readings and a job's use needs five jobs, or they read unknown. A job counts as half as much again as it measured, to be careful. Test: atlas/test_fuel.py.
7. FUEL-7. If Cole's expected use until the reset is more than the set amount, that is kept instead. The overview shows what should be left at the reset, and when the week would run out at its pace so far, if that is before the reset. Test: atlas/test_fuel.py.

**Rollback target.** Revert the implementation commits. The new table and columns stay unused.

## FUEL-01 v3

28 December 2026. Version 2 with the gaps closed that an independent review by a second Claude found before the merge: one reading let any number of jobs start for an hour. From Cole's request that evening to use the whole weekly allowance through agents that run all day, with a pretend AI until the home server is set up. The percentages and times are proposals. Owner acceptance is pending.

**Outcome.** Atlas measures how fast a weekly allowance goes, estimates whether it lasts until the reset, and lets agents use only what Cole is not expected to need.

**Starting point.** Code: acacec6. The owner can already type in a dated reading of what is left and when it resets, and Atlas shows it. Nothing acts on it. atlas/ACTIVATION.md asks for room to be kept for Cole and says Atlas does not enforce it.

**Defaults, all changeable by the owner per provider:** keep 40% with more than three days to the reset, 20% from three days to one, and 5% on the last day. The gauge starts switched off. Until five jobs are measured, one job counts as 5% of the week.

**Rules**

- The gauge only holds work back. It never switches a provider on, clears a pause or starts anything.
- A reading that is missing, older than an hour, without a reset time or from before the last reset allows nothing. Neither does one dated ahead of Atlas's clock.
- A reading does not include work done after it. Each job since then is taken off as an estimate.
- An estimate is made only from measured readings. With too few of them it reads unknown, and the cautious default applies. When agents work so steadily that 24 hours without a job never add up, Cole's own use stays unknown and only the set amount is kept.
- The check is made when an attempt starts. A running attempt is not cut off by it. The time limit of the task still holds.

**Affected files.** New atlas/fuel.py and atlas/test_fuel.py. Small changes to atlas/app.py, core.py, costs.py, worker_api.py, agents.py, recovery.py and their tests, and atlas/ACTIVATION.md.

**Exclusions.** No real provider, no automatic reading of an account, no loop that runs all day, no list of agents or experiments, no job list and no change to the page. The page is being restyled separately and the gauge is added to it afterwards.

1. FUEL-1. With the gauge on, a claim is refused when what is left, less the jobs since the reading and one more, is at or below what is kept for that time, and allowed above it. The amounts change at exactly three days and one day before the reset. Test: atlas/test_fuel.py.
2. FUEL-2. A missing, stale, undated, expired or future reading refuses the claim and says which it is. An optional reading of the five-hour limit holds work at 10% or less until that limit resets. Test: atlas/test_fuel.py.
3. FUEL-3. Every refusal says why in plain words, and the overview says when work could start again if nothing else is used, counting both the week and the five-hour limit. Test: atlas/test_fuel.py.
4. FUEL-4. Only the owner changes the settings, with the current revision, and the amount kept cannot grow as the reset comes closer. With the gauge off, claims behave as before. Work that uses no provider is never held. Tests: atlas/test_fuel.py and atlas/test_hostile.py.
5. FUEL-5. The rehearsal on a real loopback server shows work held early in the week, started closer to the reset and finished, with only fake programs. Test: atlas/test_agents.py.
6. FUEL-6. Atlas works out from the readings of the last four weeks how much Cole uses per day and how much one job uses. Time with a job in it is kept apart from Cole's own use. A reset, a refill or a gap between weeks is never counted as use. Cole's use needs 24 hours of readings and a job's use needs five jobs, or they read unknown. A job counts as half as much again as it measured and never as less than 1%, because accounts round what they show. A worker that died counts until its lease ran out. Test: atlas/test_fuel.py.
7. FUEL-7. If Cole's expected use until the reset is more than the set amount, that is kept instead. The overview shows what should be left at the reset, and when the week would run out at its pace so far, if that is before the reset. Test: atlas/test_fuel.py.

**Rollback target.** Revert the implementation commits. The new table and columns stay unused.
