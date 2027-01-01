# A starting template for new projects

*Last edited 31 December 2026.*

*State: development. Waits for the first real project.*

## DEV-03 v1

30 December 2026. Phase P5 of [DEV-01](DEV-01.md). The owner agreed to it that evening, ahead of P3 and P4, which it does not need. Owner acceptance is pending.

**Outcome.** One command makes a folder for a new project that is ready to work in: a small program that runs, the agreed outcome in writing, the rules for assistants, the design rules, the check for private text, and the same check command on the computer and at GitHub. It is small enough for a first weekend project.

**Starting point.** Code: b03e249. Every new project starts empty, and the rules, checks and look that work in Atlas are copied by hand or forgotten.

**Reuse.** Atlas's own check for private text, design directive, line-ending rule and pinned actions are taken from their one place in Atlas when the project is made, so the template holds no second copy that can grow old. Cookiecutter and Copier fill in such templates too. Both must be installed first, for three blanks to fill. Copier can also bring later template changes into an old project. That is the gap, and the reason to look at it again once there are several projects. GitHub's template repositories copy a whole repository, fill in nothing, and would need a second repository to look after.

**Affected files.** New: the folder template, process/files.py (moved out of process/copies.py). Changed: process/copies.py and process/private.py for that move, verify.py, and the pages that name P5.

**Exclusions.** No repository at GitHub is made, no setting there is changed and nothing is sent anywhere. Each new repository still needs the owner's yes. No container, database, sign-in, release step or private checks by Atlas (P3), and no second kind of starter program. A project does not receive later changes to the template.

1. DEV-17. Passes from the start. A public and a private project made from the template each pass their own `python verify.py`, and the program starts and shows its page.
2. DEV-18. The check is real. In a new project each of these fails it: a broken test, no tests at all, private text in a file or its name, a word from the private list, a Markdown file without its date, and a blank that was not filled in.
3. DEV-19. Public or private is chosen. The command refuses to run without the choice. A public project gets the GitHub check, which runs the same command, can only read, uses the action versions Atlas pins, and has its updates proposed. A private one gets no GitHub check, so it cannot use paid minutes, and its rules say to run the check by hand.
4. DEV-20. The rules come along. AGENTS.md holds them all and CLAUDE.md only points to it. They cover the order of work, small and large changes, the design directive, private text, text from strangers and the actions that need the owner's yes. Merging stays with the owner in a new project until the owner changes that line.
5. DEV-21. Nothing is damaged. The command refuses a folder that holds anything and a place inside another repository. When the new project fails its check, nothing is committed and it says so.
6. DEV-22. Nothing personal in the history. The first commit, and later ones in that folder, use a no-reply address also when the computer's Git has a personal one. No remote is set.
7. DEV-23. The next steps are written down. The template's page lists what the owner does at GitHub, in order, and how the project gets its place in Atlas.

**Rollback target.** Revert the pull request. Projects already made do not depend on Atlas and keep working.
