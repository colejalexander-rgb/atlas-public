# Update proposals for outside code

*Last edited 31 December 2026.*

*State: development. Waits for a first monthly round.*

## DEPS-01 v1

30 December 2026. The owner agreed to it that day, together with its settings file at GitHub. Owner acceptance is pending.

**Outcome.** When a package, container image or GitHub action that Atlas pins has a newer version, a pull request proposes it, a few at most each month, with the release notes and with every check already run. Nothing changes until someone merges it.

**Starting point.** Code: defeff2. Every version is pinned and nobody is told about a newer one. README.md says to look by hand about once a month. atlas/requirements.txt is one flat list kept by hand. Some of its packages need an exact version of another, so changing them one by one gives a list that does not install.

**Reuse.** Dependabot, GitHub's own updater, free for public repositories. Its source, version 0.409.0, was read to see what it does with these files. Renovate does the same and needs an outside app with access to the repository. Uv makes the list of packages: Dependabot runs it too and keeps versions that fit together.

**Affected files.** New .github/dependabot.yml, atlas/requirements.in, atlas/requirements-check.txt, process/updates.py and its test. Changed: atlas/requirements.txt, .github/workflows/verify.yml, verify.py, README.md, DEVELOPMENT.md, AGENTS.md, network/PIHOLE.md.

**Exclusions.** No automatic merge, no change to a repository setting, no new version in this change, no update of the installed copy, no new version line of Python or Node, and none of what a computer installs for itself, such as Docker, Tailscale or restic.

1. UPD-1. Few. Python packages, the sandbox's programs and the base images come as one proposal each a month. The actions and the home services come as one each a quarter. A newer version waits 7 days before it is proposed. Two cases can be younger: a package that another one's update needs, and an image whose date cannot be read.
2. UPD-2. Everything pinned. `python process/updates.py` fails when a Dockerfile, Compose file with an image, package.json, pyproject.toml, requirements list or action lies in a folder the settings file does not name, and when a workflow or Dockerfile pins a package itself. verify.py runs it.
3. UPD-3. Versions that fit. atlas/requirements.txt is made from atlas/requirements.in, holds the same versions as before without colorama, which nothing needs any more, and the same command updates it without a clash. The check fails when a version in the first is not the one in the second.
4. UPD-4. Same line. Python 3.12 and Node 22 get newer builds of the same image. A step to another version line stays a change made on purpose.
5. UPD-5. Really checked. On the first real proposal the shares behind portable, docker and browser ran and were not skipped, because GitHub counts a skipped job as passed.
6. UPD-6. Told how. DEVELOPMENT.md says how to read a proposal, who may merge it and what to do for the home services and the sandbox's programs. The text in a proposal is data from strangers.

**Rollback target.** Delete .github/dependabot.yml and close its open proposals. requirements.txt works as before without it.
