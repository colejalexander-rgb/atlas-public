# A real run reads as real

*Last edited 31 December 2026.*

*State: practice. Waits for a first real run, to see it marked as real.*

## TEAM-02 v1

31 December 2026. Found at the first real job (GATE-03): Atlas stored it like a sample. Refines TEAM-01, CHECK-01 and FUEL-02. It has to be in before any agent runs unattended. Owner acceptance is pending.

**Outcome.** Wherever Atlas shows an agent's run, a check or an AI provider, the owner sees whether a real AI did it or the pretend one. Real use is counted as real use, and never mixed with the pretend one's numbers.

**Starting point.** Code: 6468b5cd1455. Every attempt is written with simulated=1. The provider rows say simulated, always. The usage lists leave out an attempt that is not simulated. The page says that no real provider is ever called.

**Rules**

- The worker says which program it starts, before it starts it, and the word stands with the attempt from its first moment. A run that dies halfway was still a real one.
- Atlas believes "real" only for a provider whose own program may run in this version (providers.REAL). It never guesses from the model's name or the numbers.
- Nothing said means pretend, as before. An attempt that a person typed in stays what it is.
- This switches nothing on. The loop still starts only the pretend AI.

**Affected files.** atlas/worker_api.py, checks.py, opinions.py, pauses.py, insights.py, usage.py, isolated.py, agents.py, loop.py, page parts 050, 160 and 260, their tests.

**Exclusions.** No change to old attempts. No cost in money. No new permission.

1. SHOWN-1. An attempt. A claim that says real is stored as real, and so is its result, also after a crash, a restart and a restore. For a provider without its own program here, or for a script, it is refused. Test: atlas/test_real_runs.py.
2. SHOWN-2. A check. An agent's check or opinion by a real program is stored and answered as real. Test: atlas/test_real_runs.py.
3. SHOWN-3. The worker's word. isolated.py and the loop say real exactly when the provider's own program is started and no stand-in answers it. Test: atlas/test_real_runs.py.
4. SHOWN-4. Counted apart. Usage lists hold real and pretend runs on separate lines, with none left out, and a provider's row says how many real runs and checks it had and when the last one began. Test: atlas/test_real_runs.py.
5. SHOWN-5. On the page. Each of these places says in words whether it was real, at 320, 390, 768 and 1440 pixels in both themes, and no text claims that only a pretend AI can run once a real one has. Test: atlas/smoke_real_ai.py.

**Rollback target.** Revert the implementation commits. The column simulated is as old as Atlas, and the new column of the checks stays and is ignored.
