# Folders that say what they hold

*Last edited 31 December 2026.*

*State: development. Waits for the owner's look at the result.*

## DOCS-02 v1

31 December 2026. The owner asked that it be clearer what each folder of the repository is, and that all documentation stand in one folder, split into what people read and what assistants read. The first part is all that the owner reviews by hand. The owner was shown the table of folders the same day. Acceptance of the result is pending.

**Outcome.** The front page of the repository shows a few folders whose use is clear. The owner finds everything to read in docs/human.

**Starting point.** Code: 2533e4e. 21 folders and 12 documents stand at the top, and documents lie in 17 folders.

**Layout.** docs/human: the guides, the goals, the roadmap and the home checklist. docs/ai: every other document, with specs, notes, history, designs, one page for each app in apps and each part of the setup in setup. atlas: the portal. apps: finance, jobs, gigcheck, burble, experiments, bridge, sdr, media and parked. home: home-assistant, network and monitoring. install: programs for Windows, with host-readiness. linux: programs for Linux. tools: the checks and scripts, with migration and template.

**Exclusions.** atlas, install and linux keep their names, because scheduled tasks, settings and backups on the owner's computer name them. Nothing changes in what Atlas does, shows or stores. No document is rewritten beyond what the move makes wrong, and none is deleted. The text of agreed specs, closed notes and history stays, with the folder names of their day.

1. FOLD-1. The top holds eight folders at most beside .github, and of documents only README.md, AGENTS.md and CLAUDE.md. README.md says what each folder is.
2. FOLD-2. Outside docs a Markdown file is only a short label of its folder, a part of the template for new projects, a file GitHub reads, or one of the three at the top. A longer or other one fails the check and is told where it belongs.
3. FOLD-3. Every link, path, limit and list the checks know works in the new places. The agreed text of each spec still counts as unchanged when only the folder of a linked file differs, and any other difference is still refused. Notes from before the move are still compared by their bytes.
4. FOLD-4. The image of Atlas holds the same programs and runs all its tests. An update of an installed Atlas from the version before keeps its data, the sign-ins and the way back, and the programs that Windows starts are at the same places.
5. FOLD-5. What agents may not change stays protected in its new place. A design job that was given before the move can still be finished and read.
6. FOLD-6. The counted lines of code, their credit to each model and their sorting by area stay the same through the move.

**Rollback target.** Revert the pull request. Nothing stored by Atlas is involved.
