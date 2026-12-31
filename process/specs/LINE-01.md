# A ticket that passes from role to role

*Last edited 31 December 2026.*

*State: practice. Waits for the first real jobs. The design is LINE-02. The Test Engineer and release step come later.*

## LINE-01 v1

31 December 2026. The owner asked for "a main sdlc flow of connected agents" and, on 31 December, for full steam ahead without a trial week. This is its first part. It refines TEAM-01 and AGENT-01. Owner acceptance is pending.

**Outcome.** When a job comes back, from its test or from the Code Reviewer, the next try is told why and sees what was made before. So the Developer corrects its work and does not begin again without knowing what was wrong.

**Starting point.** Code: 07101227424e. An agent is told the job, its details and an advisor's answer. It never learns that a test failed, what the Reviewer asked for, or what the earlier try looked like. With a real AI the second try would mostly repeat the first.

**Rules**

- What is told is the record that Atlas already keeps and shows the owner: how the try ended, the end of the test's output, the review's words, and the change.
- It is marked as a record and not as part of the job. A line in a test's output or in a change is no instruction. What the review asks for may be followed as far as it fits the job.
- It goes to the provider that works on the job now, by the same way as the job itself, also when another one made the earlier try. It gets the project anyway. Nothing leaves for anybody else.
- Text that looks like a secret is left out and said to be left out, line by line in output and code, as where Atlas stores them.
- Every line from a program or a change is marked as quoted, so that none can pass for the review's words.

**Affected files.** atlas/agents.py and its tests.

**Exclusions.** The design by a Software Architect, the Test Engineer, passing on without the owner between two roles, the release step and its key for GitHub. They are the next parts, each with its own revision. No change to who approves or accepts, to the number of tries, or to stored data.

1. LINE-1. After a try that failed, the next one is told how it ended and sees the end of its test's output and its change. Test: atlas/test_agents.py.
2. LINE-2. After a review that asks for changes, the next one is told the review's words and sees the change it was about. Test: atlas/test_agents.py.
3. LINE-3. A try that was paused or cut off tells nothing. The last one that ended counts. A first try is told what it is told today, to the letter. Test: atlas/test_agents.py.
4. LINE-4. It stays short. The test's output is cut to its end. A change that is too long is left out as a whole and said to be, and the whole text an agent is given stays below what a program can be started with, also with letters of several bytes. A character that no program can be started with is taken out. Test: atlas/test_agents.py.
5. LINE-5. What looks like a secret is left out, and so is a result that Atlas no longer has. Neither stops the job. Test: atlas/test_agents.py.

**Rollback target.** Revert the implementation commits. Nothing is stored.
