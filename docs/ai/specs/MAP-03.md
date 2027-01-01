# Agents in the search

*Last edited 31 December 2026.*

*State: practice.*

## MAP-03 v1

30 December 2026. MAP-02 left agents out of the search, and the design audit of 29 December lists that gap as B4. Cole asked on 30 December for development to carry on overnight. Owner acceptance is pending.

**Outcome.** The search finds an agent by its name or by what it does, and choosing it opens that agent on the Agents section.

**Starting point.** Code: main at 147259e. The search lists sections, apps, services and features.

**Rules**

- The agents are asked for each time the search opens, so an old state is never listed as current.
- The search only goes to an agent. It switches nothing and gives no job.
- Agents' words are untrusted. They are only ever shown as text.

**Affected files.** atlas/index.html, atlas/smoke_search.py and atlas/README.md.

**Exclusions.** No new request or permission on the server, nothing about jobs or messages in the search, no real provider.

1. MAP-11. Each agent is listed with its state in words, and is found by its name, its id or its duty. Choosing it opens Agents with that agent chosen and the keyboard on its name. Test: atlas/smoke_search.py.
2. MAP-12. When the agents cannot be loaded, the search says so and lists the rest. When Atlas stops answering, their states leave an open search. Test: atlas/smoke_search.py.

**Rollback target.** Revert the implementation commits. Nothing is stored by this change.
