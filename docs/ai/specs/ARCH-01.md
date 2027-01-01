# Architecture audit and one duplication removed

*Last edited 31 December 2026.*

*State: development.*

## ARCH-01 v1

28 December 2026. Issue #14, roadmap P1. Proposed scope. Owner acceptance is pending.

**Outcome.** Cole and either assistant can see what each part of Atlas is for, who owns its data and what breaks if it fails, with a short ranked list of what to simplify. One duplication that nothing checked is gone.

**Starting point.** Code: the head of the INSTALL-01 branch, c76affb234ee. Five copied files are listed inside verify.py. A sixth copy, atlas/adapters/jobsearch/README.md, is identical to jobs/README.md and is not listed, so either could change alone. atlas/Dockerfile, .dockerignore and what Atlas reads at run time are three separate lists with no check between them.

**Affected files.** ARCHITECTURE.md, process/copies.py, verify.py, the copied README and tests.

**Exclusions.** No framework change, no change to an app's behaviour, API or data, no change to the pilot branches. The five checked copies stay, because the packages are meant to run alone.

1. ARCH-1. ARCHITECTURE.md maps each service to its entry point, data owner, trust boundary, dependencies, recovery path and tests. It separates what is in Atlas and tested on samples from installed programs that nobody has inspected.
2. ARCH-2. It ranks duplication and coupling by what fails, how often it is likely, effort and difficulty of going back. It covers the copied adapter files, drift checks, who retries, and overlapping status sources, and names the separations to keep.
3. ARCH-3. A check for identical files that are not declared fails on the starting point and names the README. After the change it passes: the README copy is a short pointer, and the copies are declared once, in one place that can both check and refresh them. A changed copy, a missing copy and a new undeclared copy each fail. A second check builds the image's file layout from atlas/Dockerfile and .dockerignore and runs Atlas's three sample pages in it.
4. ARCH-4. Existing tests are unchanged and pass before and after, and each package still runs alone. The backlog gives file references, dependencies and what is deferred and why.

**Rollback target.** Revert this branch. No data is involved.
