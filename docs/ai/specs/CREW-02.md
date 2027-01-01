# Setting up agents on the page

*Last edited 31 December 2026.*

*State: practice.*

## CREW-02 v1

29 December 2026. From Cole's design principle of 28 December: "all agents should be fairly easy to change LLM providers". CREW-01 made the provider a setting, and MAP-02 shows the agents. Until now the settings could only be changed by a program. Owner acceptance is pending.

**Outcome.** The owner adds an agent, or changes its name, duty, group, provider, second choice and share, on Atlas's page.

**Starting point.** Code: MAP-02 (pull request 64). Atlas already checks and stores every one of these settings (atlas/crew.py).

**Rules**

- The page adds no rule of its own. Atlas checks what is sent and refuses what does not fit.
- A new agent is off until the owner switches it on. Changing an agent never switches it on or off.
- The providers offered are the ones Atlas knows. The page names none itself.

**Affected files.** atlas/index.html, atlas/smoke_crewmap.py, atlas/test_page.py and the Human Read-Me. No change to the server.

**Exclusions.** No way to delete an agent, no change to the fuel gauge or its reserve, no list of jobs for an agent, no real provider.

1. CREW-7. The owner can add an agent on the page. It appears on the map, switched off and chosen. A read-only sign-in is not offered the form. Test: atlas/smoke_crewmap.py.
2. CREW-8. The owner can change every setting of an agent, with its present values filled in. Moving an agent to another provider takes one choice and one press, and its messages and history stay. Test: atlas/smoke_crewmap.py.
3. CREW-9. What is being typed survives the check every 30 seconds, and a refusal says why and keeps what was typed. Test: atlas/smoke_crewmap.py.

**Rollback target.** Revert the implementation commits. Agents already added stay, and work as before.
