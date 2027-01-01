# A Product Owner that remembers its area

*Last edited 31 December 2026.*

*State: off. Waits for the owner's yes to the fields that are sent, a private word list and a loop that may start a real AI.*

## OWNER-01 v1

31 December 2026. The owner asked for persistent agents that act as product owners for each app or area, and for all of it to be built. Refines CREW-01, GIVE-01, OWN-02 and TEAM-01. Owner acceptance is pending.

**Outcome.** The Job Search Product Owner reads what changed, tells the owner in a short note what to look at first, and proposes improvements as tickets. The owner approves a ticket before any work begins.

**Starting point.** Code: 03a54fc480d3. Agents keep no notes, do not wake on a change and cannot propose work. Atlas already gives a question to an AI without tools (asking.py, ADVISE-01), and the owner's private list is checked before anything is sent to an advisor.

**Rules**

- An agent proposes. Only the owner approves, on the page, one ticket at a time.
- What is sent to a provider is a list of fields that the owner has seen and allowed. Everything else stays in Atlas. No resume, name, contact detail, reason for a refusal or wish about pay is among them.
- A ticket may end up in public code, so it passes the private list and the private shapes first. Notes may hold private facts, so they never go into a ticket by themselves, a log or an alert.
- The agent has no tools, no web and no way to change a record. A posting is a stranger's text, so whatever comes back is data to show.
- A Product Owner takes no jobs, and its runs count in its share and in the fuel gauge like any other.
- It arrives switched off. The switch, the yes to what is sent, and each ticket are the owner's own.

**Affected files.** New: atlas/owners.py, packs.py, tickets.py, shapes.py, their tests, smoke_owner.py, one page part. Changed: asking.py, loop.py, crew.py, versions.py, fuel.py, recovery.py, app.py, process/private.py, the Job Search page.

**Exclusions.** No second area. No approval without the owner. No sending, applying or editing. No reading of email. The pretend AI only, until the owner's own yes. Only Claude's program can be asked without tools here, so this agent works on Claude alone for now. No reading of a finished ticket's result by the agent.

1. POWN-1. Notes. Each run starts from the agent's latest notes and may replace them, at most 8,000 characters. Older ones can be read and brought back. A failed run changes none. Changing the provider or the instructions keeps them. Test: atlas/test_owners.py.
2. POWN-2. Waking. A run starts only when the area changed since the last good one or the weekly look is due, at most one a day of the owner's own calendar, and not before the hour the owner chose. After days switched off there is one run, not one for each day. Nothing changed: no run. Test: atlas/test_owners.py.
3. POWN-3. What is sent. The page shows the exact text before the owner's first yes and after every run. A field outside the allowed list cannot get in, tested with a made-up record that fills every field. When the list or its rule changes, sending stops until a new yes. Test: atlas/test_packs.py.
4. POWN-4. Answer. An answer that is not in the agreed form, is too long or looks like it holds a secret changes nothing and is shown as failed. Test: atlas/test_owners.py.
5. POWN-5. Strangers' text. A posting that gives orders to the reader can at most appear in a note or a proposal. It starts no work, changes no record and cannot approve. Test: atlas/test_owners.py.
6. POWN-6. Tickets. A ticket is proposed, approved or turned down once. Approving makes exactly one job for the agent and project that the owner names, also when pressed twice. At most ten may wait, and then none is added. Test: atlas/test_tickets.py.
7. POWN-7. Private check. Approving a ticket that matches the private words or shapes is refused, naming the part of the ticket and not the word. Without a list, no ticket can be approved. Test: atlas/test_tickets.py.
8. POWN-8. Copies. Notes and tickets are in the backup. In a restored copy the agent is off, the yes to sending is gone and a run that was under way is not repeated. Test: atlas/test_recovery_tables.py and test_owners.py.
9. POWN-9. The loop. It asks what may run, brings exactly the text that Atlas keeps to the agent's program without tools, and hands the answer in once, also after Atlas was away. A stop by the owner ends it. Test: atlas/test_owners.py.
10. POWN-10. On the page. Note, notes, tickets and "What it sends" work at 320, 390, 768 and 1440 pixels in both themes, and every run says whether a real AI did it. Test: atlas/smoke_owner.py.

**Rollback target.** Switch the agent off, then revert the implementation commits. Notes and tickets stay stored and are ignored.
