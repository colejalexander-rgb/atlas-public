# The record of a job shows all it did

*Last edited 31 December 2026.*

## BOX-02 v1

31 December 2026. A review found two ways in which an agent could hide what it changed. Cole chose "Merge two fixes that stop an AI agent hiding what it changed? Yes, merge once reviewed". This is one of the two fixes. Owner acceptance of the build is pending.

**Outcome.** What was tested is what is recorded, and what is recorded is shown. A job passes only on the files of its recorded commit, and its change shows every added and removed line, whatever the job wrote about its files.

**Starting point.** Code: BOX-01 and POOL-01, at d6a4fd0db822. Two defects, both also with a sandbox:

- Git skips the files a job tells it to ignore, but the test then ran in the same folder. A job could pass on a file that is in no commit.
- The recorded change followed the job's own `.gitattributes`. One line there turned a changed program into "Binary files differ", for the person who reviews, for the agent that checks and for the search for secrets.

**Rules**

- Git makes the commit, the test's folder and the change with an empty set of settings of its own. It reads no settings, attributes, replaced contents or submodule rules from the repository, the computer or the job. Files go in and out byte for byte.
- The test never runs in the folder the work was done in. It gets a new folder with the files of the recorded commit and nothing else, and without a sandbox also a new home folder.
- The recorded commit stands directly on what the job started from. Commits that the job made itself are not part of it.
- When in doubt a result is not handed on. The job is done again.

**Reuse.** Git's own plumbing and its documented rule that a repository's `info/attributes` comes before every `.gitattributes`. That works for both kinds of commit names, SHA-1 and SHA-256, and in older versions of Git too. Cleaning the work folder before the test was considered: it leaves nested repositories, filters, converted line endings and files that Git was told to skip.

**Affected files.** atlas/isolated.py, atlas/checker.py, their tests and atlas/ACTIVATION.md. No stored data changes.

**Exclusions.** Without a sandbox a job runs as the person who started it. It can still reach files outside its folder, so such a job is only for work that is trusted, as before. A file that Git itself takes for binary, such as a picture or a text with a zero byte in it, is still shown by name and not by content.

5. BOX-5. A test that needs an ignored file, a nested repository, a changed Git setting, a file left in the home folder, or contents that differ from the commit fails. One that needs only the recorded files passes, also when the job ignores other files. Test: atlas/test_isolated.py.
6. BOX-6. The stored change shows each added and removed line of a text file, although the job or the repository's settings say that it is binary, has another line ending or encoding, belongs to another diff program or is an ignored submodule. A lone carriage return never makes an added line look like an unchanged one. The search for secrets reads that same text. It holds for SHA-1 and SHA-256. Test: atlas/test_isolated.py.
7. BOX-7. A result is handed on to the next job by the same rules and arrives exactly. A result stored before this change is still handed on if it showed the same added and removed lines. If it left some out it is refused, and the refusal says that the job has to be done again. Test: atlas/test_workflow.py.
8. BOX-8. An agent that checks gives no verdict on a change with a part that is not shown as text, such as a picture. A person reviews it. Test: atlas/test_opinions.py.

**Rollback target.** Revert the implementation commits. No stored data changes. Results stored after this change that hold carriage returns, or files with attributes, would then not be handed on and their jobs would be done again.
