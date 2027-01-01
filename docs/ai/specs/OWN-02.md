# Custom agents on the page

*Last edited 31 December 2026.*

*State: practice.*

## OWN-02 v1

29 December 2026. From Cole's request of the same day to create and deploy custom agents, not only the planned ones. OWN-01 lets the owner write, try and use a version of an agent, but only a program could ask for it. Owner acceptance is pending.

**Outcome.** In the Agents section, on a computer or a phone, the owner writes how an agent works, tries it on a job, puts it in use and goes back, without a command.

**Starting point.** Code: OWN-01 (pull request 75). The section already has a panel for the chosen agent, a form for its settings and a form for a job.

**Rules**

- The page adds no rule of its own. Atlas decides what counts as tried and refuses what does not fit.
- An agent's panel says what the agent works by now, and gives each version one state in words.
- Only the owner is offered to write, try or use a version. Another sign-in with the read scope sees the versions.
- Text being typed is never replaced without the owner asking for it.
- The page says that only a pretend AI does the work, and that instructions do not reach the checker yet.

**Affected files.** atlas/index.html, new atlas/smoke_versions.py, verify.py and the Human Read-Me. No change to the server.

**Exclusions.** No comparison of two versions side by side, no deleting of a version, no schedule, no real provider.

1. OWN-6. The owner writes a version in one form, new or starting from an earlier one. What is typed survives the check every 30 seconds and a refusal, which is said beside the button. Test: atlas/smoke_versions.py.
2. OWN-7. The agent's panel lists its versions, newest first, with whether each is in use, tried, being tried or not tried, and shows its text on request. Another sign-in sees this and no buttons. Test: atlas/smoke_versions.py.
3. OWN-8. The owner starts a trial from a version, puts a tried one in use, and goes back to an earlier one or to the fixed words. The keyboard stays in place. Test: atlas/smoke_versions.py.

**Rollback target.** Revert the implementation commits. Versions written here stay, and work as OWN-01 says.
