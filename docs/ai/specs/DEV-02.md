# Real pull requests on the Development screen

*Last edited 31 December 2026.*

*State: installed. Waits for a look at the page on the iPhone with real data.*

## DEV-02 v1

30 December 2026. Phase P2 of [DEV-01](DEV-01.md). The owner chose this screen before private checks. Proposed. Building it on made-up data needs no further yes. Running it on the desktop needs the owner's.

**Outcome.** On the phone or the desktop, the owner opens Development in Atlas and sees every open pull request of their public projects: what it changes, whether its checks pass, which agent and task it came from, and which ones wait for the owner.

**Starting point.** Code: e087bafbaa71. The Features section shows agreed features with their evidence, on sample data. Nothing in Atlas knows a real pull request. Reporters outside Atlas already send it readings with a sign-in that can only report.

**What the owner sees**

- Features becomes Development. Open changes come first, and the features stay below them.
- Changes are sorted by what they need: failed checks, then ready for a decision, then checks running, then drafts.
- Each shows its project, title, author, age, checks passed out of those required, and the agent and task when there is one. Its link opens GitHub.
- One line says when GitHub was last asked. When everything is well, one line says so.

**Rules**

- A small reader outside Atlas asks GitHub and reports to Atlas. Atlas itself still calls no outside service.
- Public repositories only, and only those the owner has listed in Atlas. The reader has no GitHub key. Private projects follow in P3.
- Reading only. Nothing here merges, comments, starts a check or changes a setting.
- Passed means that every check GitHub requires passed on the newest commit. A missing, skipped, stopped or unknown check is shown as that. If the required checks cannot be read, the result is unknown.
- A reading older than 30 minutes is marked old, and its checks read as unknown until the next one. An unreachable GitHub is never shown as no open changes.
- Titles, branch names and account names can come from strangers. They are shown as plain text, shortened, and never given to an agent. A change from another account is marked as from someone else and never as ready for a decision.
- A change is tied to a task only when it comes from the owner's account and names a task that Atlas knows. Otherwise no agent is shown. GitHub shows the owner's account for assistants too, so the screen never claims that the owner wrote something.

**How often.** Without a key, GitHub answers [60 requests an hour](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api) for one internet address. The reader asks every ten minutes, uses at most 50 requests an hour, and asks again about checks only while they can still change. When it has to leave something out, the screen says which.

**Reuse.** GitHub's own API, linux/reporter.py for sending, and the list and age rules of atlas/services.py. GitHub's website and app already show pull requests. The gap is one place that also shows Atlas's agents, tasks and features.

**Affected files.** New atlas/changes.py, a reader program and their tests. Small changes to atlas/app.py, atlas/recovery.py, atlas/index.html, the page's checks and the Human Read-Me.

**Exclusions.** Private repositories, a GitHub key, history of closed changes, notices, deciding or merging from Atlas, and starting the reader on the desktop. A schedule for it on Windows comes with that yes.

1. DEV-10. The owner lists and removes a project. Another sign-in cannot. A reading for a project that is not listed, or that GitHub says is private, is refused and nothing of it is kept.
2. DEV-11. With a pretend GitHub, the reader reports open changes with their newest commit and required checks. Passed, failed, running, skipped, missing and unreadable each arrive as themselves. A new commit takes the old result away.
3. DEV-12. A GitHub that is slow, down, over its limit or sends nonsense changes nothing in Atlas but the age. The reader stays within 50 requests an hour with 20 open changes and says what it left out.
4. DEV-13. A hostile title, branch and account name show as plain text in every place, and reach no agent's instructions. A change from a stranger that names a real task is tied to nothing.
5. DEV-14. The page shows the order above, the age, an old reading, nothing open and GitHub unreachable, each different. Checked in Chromium from 320 to 1440 pixels in both themes.
6. DEV-15. A change that names its task shows the agent and leads to the task, and the task leads back.
7. DEV-16. A restored copy shows its old readings as old. Taking the reader away leaves the rest of Atlas working.

**Rollback target.** Stop the reader and revert the implementation commits. The new tables stay unused.
