# One master record for every resume, with files and a kept copy

*Last edited 1 January 2027.*

*State: development. Waits for the independent review and the update.*

## JOB-31 v1

1 January 2027. The owner asked for one document that is the source of several resumes, so that a resume built with help from an AI stays accurate, and later for analytics. The owner saw a design and chose to build its first two steps: the record with its versions, and the files with a kept copy. Follows [JOB-14](JOB-14.md), [JOB-24](JOB-24.md) and [JOB-30](JOB-30.md). Refines G2.

**Outcome.** The owner keeps their work, schooling, certificates and skills once. A resume version is a choice of lines from it. Atlas makes a Word and a PDF file of a version, and keeps with each application the files that belong to it.

**Starting point.** Code: 179e7e8, the branch of JOB-30. Atlas knows word counts of the owner's resumes and, for drafts, pasted texts. An application keeps only a resume's name.

**Affected files.** New: atlas/job_record.py, atlas/resume_files.py, atlas/test_job_record.py, atlas/smoke_jobrecord.py, one page script and one style. Changed: atlas/job_decisions.py where a decision becomes Applied, atlas/app.py, atlas/recovery.py, the pages of JOB-12 and JOB-14, atlas/requirements.in and requirements.txt, tools/check.py, the guides.

**Dependencies.** python-docx (MIT) writes the Word file and ReportLab (BSD) the PDF, both maintained and working without a network.

**Exclusions.** No AI and no outside request. Drafting (JOB-24) and what it sends are unchanged, as are ratings, scores, limits and search settings. No cover letter, no fitted resume per job, no reading of email and no new results page: those are later steps. Atlas sends no application.

1. RECORD-1. The record is a list of entries, each of one kind (work, education, certifications, skills, projects) with a heading and lines. An entry and each line is checked or to check. It is saved whole with a revision, what another tab saved is not overwritten, and something that looks like a password, token or key is refused. It never appears in a log, the audit list or a request record. Test: atlas/test_job_record.py.
2. RECORD-2. Import. A pasted resume becomes entries and lines that are all to check. Nothing of the text is dropped: what fits no entry is shown as left over. Importing adds to the record and never overwrites it. Test: atlas/test_job_record.py.
3. RECORD-3. Versions. A version is a name and an order of entries and lines of the record. It holds no text of its own, so a corrected line is corrected in every version. A version says when something it uses changed since it was last saved. Test: atlas/test_job_record.py.
4. RECORD-4. Only what is checked goes into a file. A heading that is to check keeps its whole entry out, and the version says what was left out. Test: atlas/test_job_record.py.
5. RECORD-5. Files. A version becomes a Word file and a PDF in one column, with the owner's name and contact details from their own facts. Headings, dates and lines are copied as written. The page says how many pages the PDF has. A character the PDF cannot show is named and no file is made. Test: atlas/test_job_record.py.
6. RECORD-6. Kept with the application. The files the owner downloaded for a job are the ones kept when that job is marked applied with that version. Without a download they are made on that day, and the page says which of the two it was. A later change of the record changes no kept file. With them are kept the day's score and verdict and when the posting was first found. Undo hides them as it hides the copy of the posting. Test: atlas/test_job_record.py.
7. RECORD-7. Copies. The record and the kept files are in the backup and come back when Job Search alone is restored. Test: atlas/test_recovery_tables.py and test_job_record.py.
8. RECORD-8. On the page. A tab named Resumes holds the record and its versions, and the page for applying offers a version's files. Both work at 320, 390, 768 and 1440 pixels in both themes, and typed words are not lost when the page is read again. Only the owner's sign-in reads or writes any of it. Test: atlas/smoke_jobrecord.py.

**Checks.** atlas/test_job_record.py for RECORD-1 to 7, atlas/smoke_jobrecord.py for RECORD-8 with pictures. All with made-up people.

**Rollback target.** Revert the implementation commits. The new tables stay and are ignored.
