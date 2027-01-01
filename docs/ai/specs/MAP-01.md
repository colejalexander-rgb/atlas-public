# The agent map: who said what to whom

*Last edited 31 December 2026.*

*State: practice.*

## MAP-01 v1

29 December 2026. From Cole's request on 28 December for a dashboard "where I can click on agents and click on their connections to see the messages they are exchanging". This is the part inside Atlas. The screen follows as its own change. Owner acceptance is pending.

**Outcome.** Atlas can say which agents exchanged messages lately, and show the messages between any two of them.

**Starting point.** Code: 9813905. Agents never talk directly. A job, its result, a request for changes, an approval and Cole's decision are all stored in Atlas already, as attempts and reviews. Nothing shows them as a conversation, and a review does not say which agent made it.

**Rules**

- Messages are worked out from the records Atlas already keeps. There is no second copy that could disagree.
- Reading them changes nothing and allows nothing.
- What Atlas does not know is left out, not guessed.

**Affected files.** New atlas/crewmap.py and atlas/test_crewmap.py. Small changes to atlas/app.py, crew.py, reviews.py, agents.py, loop.py and their tests.

**Exclusions.** No screen, no free text sent between agents, no way to write a message, no real provider.

1. MAP-1. A review can name the agent that made it. The name must be an agent, and it changes nothing about who may review. Test: atlas/test_crewmap.py.
2. MAP-2. The messages of a job come in order: the job, the result, the changes asked for, the correction, the approval and the owner's decision, each with its sender, receiver, time and task. Failed, paused and interrupted runs are shown as such. A result that nobody has checked yet goes to Atlas. Test: atlas/test_crewmap.py.
3. MAP-3. The map lists Cole, Atlas and every agent, also one that is off or has said nothing, and one line for each pair with the number of messages and the time of the last. Work without an agent is not on it. Test: atlas/test_crewmap.py.
4. MAP-4. The messages between two of them are returned newest first, at most 100 at a time, with a way to ask for older ones. It covers seven days unless asked for more, up to a year. Reading needs the read permission. Test: atlas/test_crewmap.py.
5. MAP-5. The loop on a real loopback server leaves a complete conversation between two agents. Test: atlas/test_loop.py.

**Rollback target.** Revert the implementation commits. The new column stays unused.
