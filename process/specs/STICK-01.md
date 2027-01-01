# Agents that go easy on a slow disk

*Last edited 31 December 2026.*

*State: off. Waits for LINE-04, its reviews and the owner's press.*

## STICK-01 v1

31 December 2026. The owner chose to let the agents run on a server that starts from a USB stick. Such a stick is slow, wears out by writing and can fail without a warning. It refines TEAM-03. Owner acceptance is pending.

**Outcome.** An idle loop writes almost nothing. A slow moment of the disk costs no job. A copy of the project that a power cut damaged is replaced by itself. On a computer with a good disk nothing looks different.

**Starting point.** Code: 37d8b118ee82. Measured with the real program, a stand-in for its provider and a made-up slow disk: an idle loop writes about 1 GB a day. 650 MB are a whole new copy of the project each hour, 340 MB the loop's own state every ten seconds. A hundred more come from the log of Atlas's web server. A running job adds 42 MB an hour for its sign of life. The sandboxes themselves are in memory already.

**Rules**

- The loop asks the project's source for its newest commit and makes a copy only when it has none of that commit. What the list of projects protects is checked each time, as before.
- A copy counts only while Git finds it whole: its history, its files and the mark that it may be used. Otherwise a new one takes its place. What Git reads but disapproves of is no damage. If the new copy is not whole either, it is thrown away and the one before stays in use. The damaged one is left alone, and every result that can still be read comes along.
- The state of the loop is kept in the container's memory. Nothing else changes for the setup that reads it.
- A worker asks Atlas as often as before, so a stop, a drain or a lost lease is noticed as fast. Atlas writes the new end of a lease only when a third of its length is used up. A lease never gets longer than asked for or than the job's own limit.
- Atlas's log leaves out the good answers to the questions that are asked all day: its health, the overview, the state of the workers, a sign of life and what an advisor, an owner or a draft has next. Each line made the disk write. A refusal or a fault is still written, and so is everything else.
- The loop's leases are two minutes long instead of one, so that Atlas may be away as long as before. A worker that died is noticed up to a minute later.
- Docker gets two minutes to start a sandbox or the gateway instead of half a minute.
- On Linux the setup also names `compose.agents-memory.yaml`, which keeps the folders of running jobs in memory. The container may then take 1.2 GB. On Windows nothing is named, as its memory is scarcer and its disk is good.

**What happens to a job in progress at the update.** It ends with its container as at every update that makes it new, and its next try starts afresh. Results that were handed in stay.

**Affected files.** New: atlas/compose.agents-memory.yaml. Changed: atlas/projects_here.py, atlas/agents_home.py, atlas/worker_api.py, atlas/box.py, atlas/gate.py, atlas/isolated.py, install/connect_agents.py, HOST.md and their tests.

**Exclusions.** What Docker itself writes for each container. Atlas's own database beyond the leases. The move to the server.

1. STICK-1. Without a new commit no second copy is made. With one, it is. Test: atlas/test_projects_here.py.
2. STICK-2. An empty HEAD, index, settings, branch, file or history each lead to a new copy that works, and a readable result comes along, also one that a job hands in later in the damaged copy. A result with a file that Git disapproves of leads to no new copy. Test: atlas/test_projects_here.py, atlas/test_agents_home.py.
3. STICK-3. The state stays out of the work folder, and `--look` reads it. Test: atlas/test_agents_home.py.
4. STICK-4. Signs of life that bring nothing new write nothing. A lease never ends early or late because of it, and a stop is still seen at the next one. Test: atlas/test_worker.py.
5. STICK-5. The setup on Linux names both files and `--off` takes both out. On Windows it names one. Test: install/test_connect_agents.py, home/test_compose.py.
6. STICK-6. On the made-up slow disk a whole job with its check passes, and an idle loop writes under 20 MB a day. Measured by hand, recorded in the pull request.
7. STICK-7. Only the good answers to those questions stay out of the log. Test: atlas/test_worker.py.

**Rollback target.** Revert the implementation commits. No stored data changes.
