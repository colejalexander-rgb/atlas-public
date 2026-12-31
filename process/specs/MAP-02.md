# The agent map on the page

*Last edited 31 December 2026.*

*State: practice.*

## MAP-02 v1

29 December 2026. From Cole's request on 28 December: "I would like a dashboard where I can click on agents and click on their connections to see the messages they are exchanging." MAP-01 worked the messages out. This is the screen. Owner acceptance is pending.

**Outcome.** A section of Atlas's page shows who talks to whom. Choosing an agent shows what it is doing and its switch. Choosing a line shows the messages.

**Starting point.** Code: MAP-01 and the search change (pull request 61). The page has nine sections and none of them shows an agent.

**Rules**

- The page shows what Atlas answers. It adds no rule of its own, and Atlas checks every press of a switch again.
- Agents' words are untrusted. They are only ever shown as text.
- Everything on the map can also be reached with the keyboard, and nothing is told by color alone.
- When Atlas does not answer, the map and the messages go. Nothing old stays as if it were current.

**Affected files.** atlas/index.html, new atlas/smoke_crewmap.py, the browser checks that list the sections, atlas/test_page.py, verify.py, atlas/README.md and the Human Read-Me.

**Exclusions.** No form to add an agent or change its provider (next, its own change), no message can be written, agents are not in the search yet, no real provider.

1. MAP-6. A section called Agents, after Work, draws Cole, Atlas and every agent, with one line for each pair that exchanged messages and the number of them on it. Up to 30 agents fit from 360 to 1440 pixels wide without covering each other. Where the map is too full for every number, the page says so, and the numbers of the chosen agent come first. Test: atlas/smoke_crewmap.py.
2. MAP-7. Choosing an agent shows whether it may work now and why, its provider and fallback, its share, its jobs, whom it talks with, and for the owner its switch. Test: atlas/smoke_crewmap.py.
3. MAP-8. Choosing a line, by its number or anywhere along it, shows the messages newest first, with sender, receiver, kind, time and task. Older ones can be asked for. The period is a week, a month or a year. Test: atlas/smoke_crewmap.py.
4. MAP-9. The check every 30 seconds brings new messages in without losing the choice, the keyboard's place or the older messages already open. A late or failed answer never leaves old messages under a new title. Test: atlas/smoke_crewmap.py.
5. MAP-10. With ten sections, a phone still reaches each one, and the keys 1 to 9 and 0 open them in order. Test: atlas/smoke_layout.py and atlas/smoke_search.py.

**Rollback target.** Revert the implementation commits. Nothing is stored by this change.
