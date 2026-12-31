# The Software Architect, and the owner's own words on a result

*Last edited 31 December 2026.*

*State: practice. Waits for the update on the desktop and the first real jobs. The Test Engineer and the release step come later.*

## LINE-02 v1

31 December 2026. The second part of "a main sdlc flow of connected agents" that the owner asked for and approved on 30 and 31 December. It refines LINE-01, OWNER-01 and AGENT-01. Owner acceptance is pending.

**Outcome.** The owner approves a large ticket once. A Software Architect writes a design first, and the owner reads it in plain text. When the owner accepts it, the Software Developer builds from exactly that design. When something is wrong, the owner sends the result back with a sentence, and the next try is told it.

**Starting point.** Code: f8d891d2e0f4. A ticket says small or large, and nothing follows from it: approving makes one job for the Developer. Jobs of one workflow already wait for each other and get the accepted results before them. The owner can accept or cancel a result, but cannot say what should be different.

**Rules**

- Design first is the owner's choice at each approval. The page proposes it for a large ticket. Without it an approval does what it does today, to the letter.
- Both jobs are made in the same moment as the approval, or neither. They are one workflow, and the Developer's needs the design. Nothing starts the second before the owner has accepted the first.
- A design is one file, `process/designs/ID.md` of its own job. The computer that does the job refuses a result that adds, changes or removes anything else, by what Git says and outside the sandbox, whatever the test inside it says.
- The Developer is told where the design is. It is part of the job, as the owner accepted it. It gives no permission.
- The owner may send back a result that waits for a decision, with words. Only the owner may. The words are kept, shown with that try and told to the next one as the owner's own. They change no limit: tries, time and the allowance count as before.
- Words that look like a secret are refused, as everywhere.
- No agent passes work on by itself. Every agent stays off until the owner switches it on.

**Affected files.** atlas/tickets.py, atlas/agents.py, atlas/isolated.py, atlas/projects_here.py, atlas/agents_home.py, atlas/reviews.py, atlas/core.py, the ticket and job pages, install/agents/software-architect.txt and tests.

**Exclusions.** The Test Engineer, passing on without the owner, the release step and its key for GitHub, one job for each step of a design, and judging by itself what is large. Atlas makes no agent and switches none on. No change to who accepts.

1. DESIGN-1. Approving with a design makes both jobs in one workflow with the right agents, project and needs, once also when asked twice, and none when any part is refused. Without a design nothing differs from today. Test: atlas/test_tickets.py.
2. DESIGN-2. The Developer's job does not start before the design is accepted, and its working folder then holds that design. A design opened again takes the work built on it back. Test: atlas/test_loop.py.
3. DESIGN-3. A design job that touches any other file fails and says which, also by a rename, a deletion, a link or a changed mode, and when no design was written. Test: atlas/test_agents.py.
4. DESIGN-4. The owner sends a result back with words. A limited sign-in may not, a stale page may not, and a result that is running, accepted or cancelled cannot be sent back. The next try is told the words, marked as the owner's, and a second Atlas from the backup has them too. Test: atlas/test_send_back.py.
5. DESIGN-5. The page: the choice at a ticket, the design as text, and sending back, by keyboard and at 390 pixels. Test: atlas/smoke_design.py.

**Rollback target.** Revert the implementation commits. The one new table stays unused.
