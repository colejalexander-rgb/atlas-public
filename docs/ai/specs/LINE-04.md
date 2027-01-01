# Accepted work becomes a pull request

*Last edited 1 January 2027.*

*State: off. Waits for its review, the update on the desktop and the owner's own key for GitHub.*

## LINE-04 v1

31 December 2026. The fourth part of "a main sdlc flow of connected agents". The owner chose "Atlas opens the pull request" that day: a small program without AI, with a key of its own for this one repository. It refines DEV-01 v2, "It reaches GitHub". Owner acceptance is pending.

**Outcome.** The owner accepts a finished result in Atlas. A minute later there is a pull request with exactly that change, and the job links to it. GitHub's checks run. Nothing is merged.

**Starting point.** Code: 2533e4e01418. An accepted result stays on the owner's computer, and somebody has to copy it to GitHub by hand.

**Rules**

- The program runs no AI and nothing from a change. It has no Docker control, no database and no sign-in of a provider. The loop never sees the key for GitHub, and neither do Atlas's database, logs, page and requests.
- Its sign-in to Atlas can do two things: ask what is to be sent, and say what became of it. It cannot be combined with another right.
- Only the owner's acceptance after the switch-on sends something, or the owner's own press on an older result. Designs and tests go along with the work they were made for, never alone. Typed-in results and results of the practice AI are never sent.
- A job outside a workflow was made without the jobs it waited for, so only its own change goes. If any part belongs to another project, nothing goes.
- A title or name does nothing at GitHub: it notifies nobody and closes no issue. A change to the programs that decide or send waits for the owner's press.
- The text that leaves is the change the owner could read. Where Git recorded what a file became, the file that is sent has to be exactly that. If main has moved on, a part goes in only where its surrounding lines are found once. Otherwise nothing is sent and the job says why.
- Before anything leaves, Atlas searches every added line, file name and the title for passwords, keys, private shapes and the owner's private words. Without the list of words nothing leaves. The reason never repeats the word.
- Not sent by itself: a change that was cut because it is long, pictures, links, and anything under `.github`, as that could change the checks. Nor what an assistant or an editor reads by itself, such as `CLAUDE.md`, `AGENTS.md` and names that begin with a dot, apart from Git's and Docker's own lists (SAFE-06).
- One result gives one branch of its own and one pull request, also after a crash or a lost answer. The program never writes to main, never forces a branch, never merges, closes or deletes.
- GitHub's key would allow a merge, because GitHub has no smaller right for opening a branch. So this rule is kept by the program and by main's own protection, and the owner is told so.
- "Stop all work", the switch, a taken-back acceptance or a signed-out program stop it, up to the moment before the branch is made.
- A restored copy has it switched off.

**Affected files.** New: atlas/deliveries.py, atlas/deliver.py, atlas/compose.deliver.yaml, install/connect_github.py and their tests. Changed: atlas/core.py, atlas/reviews.py, atlas/app.py, atlas/recovery.py, the pages for agents, jobs and sign-ins, HOST.md and the owner's guide.

**Exclusions.** Merging. Private repositories and more than one project. Sending a failed check at GitHub back to the agent: the Development page shows it, and the owner sends the job back. Closing an older pull request after a new try.

1. PULL-1. What is offered: accepted, finished, real work after the switch-on with all it was built on, in order, and nothing else. A taken-back or older result, a part alone, a hand-typed and a practice result are never offered. Test: atlas/test_deliveries.py.
2. PULL-2. A private word, a secret, a cut change or a missing list stops it before it leaves, with a reason that does not repeat it. Test: atlas/test_deliveries.py.
3. PULL-3. The files that are sent are byte for byte what Git recorded: new, changed, removed, renamed and executable ones. On a newer main a part fits in one place or not at all. Test: atlas/test_deliver.py.
4. PULL-4. Against a made-up GitHub: one branch and one pull request, also when the program ends or an answer is lost after any single request. A name that is taken by other work is left alone. No request ever writes to main, merges, forces or deletes. Test: atlas/test_deliver.py.
5. PULL-5. The key goes to GitHub alone, follows no redirect and is in no answer, log or error. A stop between two requests keeps the branch from being made. Test: atlas/test_deliver.py.
6. PULL-6. The setup takes only a key of the narrow kind for this repository that reaches no private one, never shows it, and `--off` takes everything back. Test: install/test_connect_github.py.
7. PULL-7. The page: the switch, what waits, the link or the reason at the job, and that accepting makes it public, by keyboard and at 390 pixels. Test: atlas/smoke_deliver.py.

**Rollback target.** `install/connect_github.py --off`, then revert the implementation commits. The new tables stay unused.
