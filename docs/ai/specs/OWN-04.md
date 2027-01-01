# Second opinions on the page

*Last edited 31 December 2026.*

*State: practice.*

## OWN-04 v1

29 December 2026. Cole agreed to let the checker follow written instructions too. OWN-03 does that, but only a program can ask for the second opinion that tries a new version. Owner acceptance is pending.

**Outcome.** On the Agents page the owner writes a version for the checker, asks it for a second opinion, reads the answer beside the verdict that stands, and puts the version in use.

**Starting point.** Code: OWN-03 (pull request 86). The page offers a trial job for every agent, and the checker cannot do one.

**Rules**

- The page adds no rule of its own. Atlas picks the result, and refuses what does not fit.
- The page offers each agent the kind of trial that counts for its work. The agent with the ID checker checks, as the page says already.
- An opinion is shown as an opinion, never as the verdict on the job.
- Only the owner is offered the buttons. Another sign-in with the read scope sees the opinions.

**Affected files.** atlas/index.html, atlas/versions.py for one more field, atlas/smoke_versions.py, atlas/test_versions.py and the Human Read-Me.

**Exclusions.** No choice of the result that is read, no real provider.

1. OWN-13. The owner asks a version of the checker for a second opinion with one press. The panel says that it is asked, given or given up, and a refusal is said beside the button. Test: atlas/smoke_versions.py.
2. OWN-14. A given opinion shows the job, its verdict, its reason, and whether it agrees with the verdict that stands. The list follows the check every 30 seconds. Test: atlas/smoke_versions.py.
3. OWN-15. "Use version" appears only after the kind of trial that counts for that agent. Test: atlas/smoke_versions.py and atlas/test_versions.py.

**Rollback target.** Revert the implementation commits. Opinions stay as OWN-03 keeps them.
