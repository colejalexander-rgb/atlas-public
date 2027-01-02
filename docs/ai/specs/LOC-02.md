# Work done, by model

*Last edited 2 January 2027.*

*State: planned. Waits for the server to install it, and for a key to the private memory before tokens can show.*

## LOC-02 v1

2 January 2027. Steps 2 and 3 of issue 229, batch P5 of issue 242, which the owner queued to build. Owner acceptance is pending.

**Outcome.** For a week or a month, Development shows by provider and model the pull requests merged, the lines still there and the lines soon replaced.

1. A line is credited to the commit that wrote it, in the chart too, not to the last commit of its merge. A removal stays with the last one.
2. A pull request counts once for each model that signed one of its commits, merges of main aside, and once in the total.
3. Still there means app code from that period that main holds now, with tests apart and documentation left out. Replaced means app code from that period removed or edited within 7 days, marked "so far" while they run.
4. Weeks start on Monday, times are UTC, and the history starts at the public copy.
5. No score and no ranking: models are listed by name. The owner asked to compare the work, so this replaces LOC-01's ban on that. Models get different tasks, and the page says so.

**Left out.** Tokens, which read unknown: they are in the private memory and Atlas has no key. Allowance, which stays on Usage. Issues closed and checks failed, which Git does not hold.

**Affected.** tools/loc.py, atlas/usage.py and the page. No dependency or stored data. **Way back:** revert the merge.

**Checks.**

- WORK-1: in a merge of two models' commits, each gets the lines it wrote.
- WORK-2: that pull request counts once for each and once in total, and a merge of main adds no model.
- WORK-3: of lines edited within and after 7 days, only the first count as replaced, and tests are counted apart.
- WORK-4: weeks and months start as rule 4 says, and Atlas refuses figures of the wrong shape.
- WORK-5: on a phone and a computer both periods show, tokens read unknown and nothing scrolls sideways.
