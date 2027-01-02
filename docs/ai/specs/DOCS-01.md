# Short documents that stay correct

*Last edited 1 January 2027.*

*State: development. Waits for the first weekly read and the owner's look at the result.*

Since 1 January 2027 the list of DOC-1 and the joined guide are built on demand and not committed (issue 216).

## DOCS-01 v1

31 December 2026. The owner asked for documents that are more concise, accurate, regularly updated and useful, and approved this plan the same day. Refines MEM-1 and SYNC-03 v1. Owner acceptance of the result is pending.

**Outcome.** The owner and an assistant each find a fact in one place, in few words, and a pull request that makes a document wrong fails where a program can tell.

**Starting point.** Code: ea01a5f. About 250,000 words in 254 Markdown files. The state of one feature stands in up to five of them. The register was edited in 38 of the last 45 merges. 60 handoff notes read as pending, most of them for finished work. Only dates, copied files, the joined guide and some links are checked.

**Exclusions.** No change to what Atlas does or shows, to a rule of the owner, or to the agreed text of a spec. No file is deleted without a copy in docs/history, except files a program builds. DESIGN.md keeps the owner's directive word for word.

1. DOC-1. One home. Each spec says above its agreed text what state it is in, whether the installed copy uses it and what it waits for. process/STATUS.md is built from those lines. The register and the tables of the roadmap and SPEC.md that said the same move to docs/history. An unknown state, a spec without these lines or an old list fails the check.
2. DOC-2. Open work only. process/handoffs holds notes whose next step is still open. A finished one moves to docs/history/handoffs with the same bytes. A changed or lost note is refused, as before.
3. DOC-3. Links and names. The check fails for a link or heading that does not exist in this repository, for a file path in a current document that does not exist, and for a button or section named in the owner's guides that the page no longer has. Specs, notes and history are left out of the last two.
4. DOC-4. Built from the code. The list of switches with their meaning and default comes from the Compose files. An old list fails the check.
5. DOC-5. Short. Each current document has a word limit in one list, and a new one gets the usual limit. Over the limit fails and says by how much.
6. DOC-6. The owner's guides are five pages: Start here, Using Atlas, At home, Status and next, Help and words. They describe the installed Atlas. The joined web page is built from them. The joined Markdown copy ends.
7. DOC-7. The rules for assistants stand in AGENTS.md, with the way of working in DEVELOPMENT.md and the start and close of a session in process/MEMORY.md. Every rule of the owner in the older text is found in the new one, shown by a list in the pull request. BRIEF.md ends, and its content stands in GOALS.md and the roadmap.
8. DOC-8. A weekly read. Once a week an assistant compares the guides with what was merged and opens a pull request only when something is wrong.

It comes in several pull requests, in this order: DOC-1 and DOC-2, DOC-3 to DOC-5, DOC-6, DOC-7 and DOC-8.

**Rollback target.** Revert the pull request. Nothing stored by Atlas is involved.
