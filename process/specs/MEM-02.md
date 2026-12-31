# Session recovery and safe corrections

*Last edited 31 December 2026.*

*State: development.*

## MEM-02 v1

28 December 2026. Issue #15, roadmap A1 to A4 and F1 to F6. Follows MEM-1 of the P0 spec, which stays as it was. Proposed scope. Owner acceptance is pending.

**Outcome.** A new session, in either assistant, starts from the right documents, is told when they disagree with each other or with GitHub, and is told what to do by hand when one cannot be read.

**Starting point.** Code: the head of the JOB-02 branch, 8afb4cdc574c. `memory.resume` reads 07, 09 and the brief after checking the index. It does not read 08 or the latest handoff, and does not notice a disagreement. On 28 December the brief named plan v9 and main at 1b39be6, while 07 named v11 and 83f6c2ff3060.

**Affected files.** process/memory.py, process/MEMORY.md, process/REQUIREMENTS.md and their tests. Native Docs in the private project folder.

**Rules**

- Reading never writes. Every disagreement is reported, none is resolved by the code. GitHub decides what main is. The brief's writer decides the brief.
- The callbacks stay as they are: `format` is native or drive, and only drive text is decoded.
- The checks compare what a document says first about the plan version and the merged commit. They are hints for a person, not proof that documents agree.

**Exclusions.** No change to the canonical brief, 00 to 09 or anyone else's note. No automatic start-up inside either vendor's app. No private Doc links, personal details or credentials in Git. No new decision made on Cole's behalf.

1. MEM-1. A correction proposal for the brief is in the private project folder as its own Doc, in the five-line handoff format plus suggested text. It covers PR 11, what comes before a Docker rehearsal, hosted CI staying off, the checks still open, the instructions that conflict, and the P0 spec landing with its code. Questions only Cole can answer are listed as questions. The canonical brief keeps its revision.
2. MEM-2. Start-up returns 07, 08, 09, the brief and the newest handoff. It reports a plan version, merged commit or brief revision that disagrees, a handoff with no journal pointer, and a main that was not checked. A source that is missing, found twice or refused stops start-up with one step per source, naming all of them at once. Run on the documents as they read on 28 December, copied without private text into a fixture, it reports the v9 and v11 difference and the 1b39be6 difference.
3. MEM-3. Tests cover repeated keys, a correction, Windows paths, escaped Markdown, two writers, a stale revision, a write whose answer was lost, and restoring an earlier decision by a new entry that names it. After a write the journal is read again: the entry is there once and the earlier entries are unchanged. An unknown or repeated earlier key, a changed earlier entry, or an unknown reader format never leads to a write.
4. MEM-4. The private folder has a SYNC-03 sheet: a prompt that does not contain the answer, how to mark a reply, and one row for each of ChatGPT and Claude on iPhone and desktop. Clients that were not tried are marked pending. A cloud session does not count as one of the four.

**Rollback target.** Revert the implementation commits. Docs are separate notes and can be ignored or archived.
