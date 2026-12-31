# Every agent works in a sandbox

*Last edited 31 December 2026.*

*State: practice. Waits for a trial of the whole sandbox on the desktop.*

## BOX-01 v1

30 December 2026. Cole decided that everything in the agent system runs in a sandbox that protects the computer, so that work inside it needs no approval, and that what breaks is put back from a backup. Owner acceptance of this build is pending.

**Outcome.** An agent's program, the test of its work and the checker's program each run in a throwaway container. Whatever they do there, the computer, Atlas and the repository's own history stay as they were.

**Starting point.** Code: AGENT-01, LOOP-01, OWN-03 and POOL-01. Today a job has its own folder, but its program runs as the person who started the worker and can reach all that person can.

**Rules**

- Nothing of the computer is shared with the container: no folder, no token, no network, no Docker control. The job's files are copied in and its result is copied out.
- What comes out is untrusted. It is limited in size, and it can never write outside the job's own folder or change how Git behaves on the computer.
- The container has limits on memory, processor, processes, disk and time. It ends with its worker, also when the worker is killed.
- Without a working sandbox nothing starts and nothing is claimed. There is no quiet way back to running without one.
- No approval is asked for inside. Leaving the sandbox keeps its rules: the owner accepts, and merging, deploying, spending, accounts and deleting real data are not reachable from inside.
- Only fake programs run.

**Reuse.** Docker, which already runs Atlas. It is the boundary here; on Windows its containers also sit inside Docker's own virtual machine. A container shares that machine's kernel, so it is a strong wall and not a perfect one.

**Affected files.** New atlas/box.py, atlas/box.Dockerfile and atlas/test_box.py. Small changes to atlas/isolated.py, checker.py, agents.py, loop.py, their tests, atlas/ACTIVATION.md and the GitHub workflow.

**Exclusions.** No real provider, so no route to a provider's address: that needs its own gateway and spec. No new backup: a failed job is thrown away with its container, and Atlas's data keeps its existing backup and restore. Nothing is installed or started on Cole's computer.

1. BOX-1. With a sandbox, the program, the sign-in check, the test and the checker all run in fresh containers without network, folders of the computer, tokens, extra rights or a writable system. A job passes, fails and is retried as before. Test: atlas/test_box.py.
2. BOX-2. A hostile job cannot reach outside: it finds no secret, host folder, network or Docker control, and what it leaves behind (links, paths, a changed .git, huge or endless output) neither writes outside the job's folder nor runs anything on the computer. Test: atlas/test_box.py.
3. BOX-3. A stop, a time limit, a used-up memory limit and a killed worker each end the container. The job counts as released only once its container is gone. A program that can save its state still can, and still stops when asked. Test: atlas/test_box.py.
4. BOX-4. The loop refuses to start without a sandbox unless it is told to rehearse without one, and a worker told to use one that is missing claims nothing. Test: atlas/test_box.py.

**Rollback target.** Revert the implementation commits. No stored data changes.
