# The record of a job shows all it did

*Last edited 31 December 2026.*

*State: practice. Waits for a first real job recorded this way.*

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

## BOX-02 v2

31 December 2026. An independent reader compared version 1 with the build at 82660818 and found three gaps. Version 2 closes them. Everything else is as in version 1. Owner acceptance and the merge are pending.

**What was found**

- A long change is stored without its middle, and only what is stored was searched for secrets. With enough filler around it a key got through, and the stored change did not even name the file it was in.
- Without a sandbox, a recorded link could lead the test back into the folder of the work.
- Atlas trims the text of every request, so a stored change lost its last line break, and also a blank last line, and Git refused to apply it.

**Changed rules**

- The worker searches the whole change for secrets, before anything is cut. A change of more than 16 million characters cannot be searched in a reasonable time and cannot pass.
- A change that is cut begins with the names of all its files. The names get 12,000 characters. What does not fit is counted, and the text says that the list is not whole. The limits of what Atlas stores stay as they are.
- Before the test starts, everything the job could have left beside the test's folder is moved to a name that cannot be guessed. A job without a sandbox can still use other places on the computer, as version 1 says.
- The text of a change is stored as it was sent. A repeated request counts as the same with or without the outer white space, as before. Every other field is trimmed as before.

**Affected files.** As in version 1, and atlas/results.py and atlas/screen.py.

5. BOX-5. A test that needs an ignored file, a nested repository, a changed Git setting, a file left in the home folder, or contents that differ from the commit fails. One that needs only the recorded files passes, also when the job ignores other files. Test: atlas/test_isolated.py.
6. BOX-6. The stored change shows each added and removed line of a text file, although the job or the repository's settings say that it is binary, has another line ending or encoding, belongs to another diff program or is an ignored submodule. A lone carriage return never makes an added line look like an unchanged one. The search for secrets reads that same text. It holds for SHA-1 and SHA-256. Test: atlas/test_isolated.py.
7. BOX-7. A result is handed on to the next job by the same rules and arrives exactly. A result stored before this change is still handed on if it showed the same added and removed lines. If it left some out it is refused, and the refusal says that the job has to be done again. Test: atlas/test_workflow.py.
8. BOX-8. An agent that checks gives no verdict on a change with a part that is not shown as text, such as a picture. A person reviews it. Test: atlas/test_opinions.py.
9. BOX-9. A key between so many other lines that the stored change leaves it out still makes the job fail. A change that is cut names every changed file, or says how many names are missing, and fits in what Atlas stores. It is handed on as before, also when it was stored in an older form. Test: atlas/test_isolated.py and atlas/test_workflow.py.
10. BOX-10. Without a sandbox, a recorded link into the folder of the work, the job's home folder or a file beside them finds nothing during the test. The worktree is removed afterwards. Test: atlas/test_isolated.py.
11. BOX-11. Git applies the change that Atlas hands out, also when it ends in a blank line. A finish that is sent again is answered as the first time, also when the first one was stored without the last line break. Test: atlas/test_isolated.py.

**Rollback target.** As in version 1. A long change stored after version 2 would then not be handed on either.

## BOX-02 v3

31 December 2026. An independent reader compared version 2 with the build at e678384 and found four faults. Version 3 closes them. Everything else is as in version 2. Owner acceptance and the merge are pending.

**What was found**

- The small file by which a later worker knows whether this one still lives stayed beside the test's folder. A job without a sandbox could write in it, and a link led the test there.
- A change made of private-key marks took minutes to search. The run outlived its time and was recorded as nothing but a dead worker.
- The names above a cut change were limited before those that look like a secret were replaced by a longer note. The result could grow beyond what Atlas stores and was refused as a whole.
- Taking a private key away failed the job when its last line had been cut off.

**Changed rules**

- The worker's mark is moved away with everything else. A new one with a name that cannot be guessed is written first, so at every moment there is one that says whether the worker lives.
- The search runs in a program of its own, for at most 20 seconds and never into the last 2 seconds of the job's time. A change that is not searched by then cannot pass, and the attempt says so. A change of more than 4 million characters is not searched and cannot pass. In version 2 that was 16 million, which took up to a minute.
- The names of the files are limited to 12,000 characters after secrets are replaced.

5. BOX-5. A test that needs an ignored file, a nested repository, a changed Git setting, a file left in the home folder, or contents that differ from the commit fails. One that needs only the recorded files passes, also when the job ignores other files. Test: atlas/test_isolated.py.
6. BOX-6. The stored change shows each added and removed line of a text file, although the job or the repository's settings say that it is binary, has another line ending or encoding, belongs to another diff program or is an ignored submodule. A lone carriage return never makes an added line look like an unchanged one. The search for secrets reads that same text. It holds for SHA-1 and SHA-256. Test: atlas/test_isolated.py.
7. BOX-7. A result is handed on to the next job by the same rules and arrives exactly. A result stored before this change is still handed on if it showed the same added and removed lines. If it left some out it is refused, and the refusal says that the job has to be done again. Test: atlas/test_workflow.py.
8. BOX-8. An agent that checks gives no verdict on a change with a part that is not shown as text, such as a picture. A person reviews it. Test: atlas/test_opinions.py.
9. BOX-9. A key between so many other lines that the stored change leaves it out still makes the job fail. A change that is cut names every changed file, or says how many names are missing, and fits in what Atlas stores, also when many names look like secrets. A key that is taken away does not make the job fail. A change that cannot be searched in time is a recorded failure. It is handed on as before, also when it was stored in an older form. Test: atlas/test_isolated.py and atlas/test_workflow.py.
10. BOX-10. Without a sandbox, a recorded link into the folder of the work, the job's home folder or a file beside them, the worker's own mark included, finds nothing during the test. The worktree is removed afterwards, also by a later worker when this one was killed at any moment in between. Test: atlas/test_isolated.py.
11. BOX-11. Git applies the change that Atlas hands out, also when it ends in a blank line. A finish that is sent again is answered as the first time, also when the first one was stored without the last line break. Test: atlas/test_isolated.py.

**Rollback target.** As in version 2.
