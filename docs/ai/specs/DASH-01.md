# Atlas Development dashboard

*Last edited 31 December 2026.*

*State: installed. Waits for the first real feature recorded in it.*

## DASH-01 v1

28 December 2026. Issue #18, roadmap DASH, E3 and AG5a to AG5c. Proposed scope. Owner acceptance is pending. Issue #18 asks for the pilot review first. That review is still open, so this follows the gaps recorded in PR 21 and may need a new version after it.

**Outcome.** On phone or desktop, Cole and either assistant see what was agreed for a feature, what is proven, what still blocks it and whose turn it is. Atlas itself refuses to call it complete before that is true.

**Starting point.** Code: the head of the AGENT-01 branch, cb3be0cd6916. process/check.py judges a record kept in a file, by declared names. Atlas has tasks, attempts, reviews and usage but no feature, criterion or completion.

**Delivery.** Two pull requests. The first shows a sample and changes nothing else (DASH-1 to DASH-3). The second adds the transitions (DASH-4 and DASH-5).

**Affected files.** atlas/features.py, a shared rules file, atlas/index.html, the table setup, process/check.py and tests.

**Rules**

- Specs stay in Git, history in SQLite, private context in Docs. Atlas stores references, not contents.
- History is only added to. Stage and blockers are worked out from it each time and never stored.
- One set of decision rules serves process/check.py and Atlas.
- A check, review or decision counts only for the commit and spec version it was given for.
- Accepted on sample data is never shown as released. Atlas cannot see Git history, so it leaves the final release check to process/check.py --release.
- Atlas calls no outside service. It does not merge or deploy, and does not open evidence links.

**Exclusions.** GitHub or Drive connections, merge protection, deployment, notifications, editing a spec in Atlas.

1. DASH-1. The new tables carry a version. A populated database from PR 1 opens with every row kept, task and attempt numbers unchanged, and works after a restart. The new tables can be taken out again, after saving their history to a file, with every other record unchanged. A copy made before the upgrade still opens with its old records.
2. DASH-2. With JOB-02 as the sample, the page shows the outcome, exclusions, spec and version, branch, pull request, author, reviewer, stage, tested and current commit, next action and owner decision. Each criterion shows expected and actual result, state, environment, time, evidence and deviation. Acceptance, deployment and rollback are three separate lines.
3. DASH-3. It shows every attempt of the linked tasks with failures, plus handoff and demo. Unknown usage, estimates and observed cost are separate and labelled. Text shaped like a credential and links to private Docs are refused. Without the read scope nothing is returned. After disconnect the page is empty.
4. DASH-4. A direct API request to complete is refused, naming each blocker, when a check is missing, failed, skipped or for another commit, the criteria changed, a deviation is open, the reviewer is the author, or the owner has not accepted. Who acts comes from the credential, whatever name the text gives. For the same records Atlas and process/check.py give the same blockers.
5. DASH-5. With made-up actors a feature goes from blocked to evidence supplied, reviewed, accepted and complete. A new commit reopens checks, review and decision and keeps the history. A stale update is refused and a repeat changes nothing. After a restart both assistants read the same history. Checked in Chromium at 360, 390, 768 and 1440 pixels in both themes.

**Rollback target.** Revert each pull request, second one first. Take the tables out as DASH-1 describes, or restore the backup made before the upgrade.
