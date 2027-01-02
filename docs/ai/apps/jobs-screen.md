# Job Search: the page, decisions and applying

*Last edited 2 January 2027.*

What binds a change to the page and the owner's records. Fetching and rating are in [jobs.md](jobs.md).

## On every view

- Only the owner's sign-in reads or changes anything. Others see a marked made-up page. Reading changes nothing.
- No address, log, audit text, request record or browser storage holds a note, answer, reason, name, stage, limit, town, employer, link or search. Signing out removes them from the page.
- What a posting or the owner types goes in as text. Only a plain http or https address without a sign-in becomes a link, opens apart and tells the site nothing. Text that looks like a password, token or key is refused without repeating it.
- A press whose answer is lost counts once. A save from an out-of-date view overwrites nothing and keeps what was typed. A save is reported only once Atlas confirms it.
- 320, 390, 768, 1440 and 1920 pixels in both themes: no sideways scroll, controls labelled and 44 pixels high, all reachable by keyboard, focus and typed text not lost on reload.
- Records are in backups and the recovery of Job Search alone.
- Atlas sends nothing, fills no form, signs in nowhere, reads no email and writes in no calendar.

## Views and lists (JOB-12, JOB-23, JOB-27, JOB-32)

Tabs: Jobs, Applied, Resumes, Settings. Jobs opens on Picked and switches to All jobs or Saved. From 900 pixels of the app's own width Picked shows picks beside the open one, buttons on the first desktop screen. Settings works with no postings.

- Picked and All jobs are each one list that loads 25 at a time, none twice or left out, and keeps its place after opening or deciding. No daily cap and no limit per employer.
- Worth a look means undecided, not a repeat, listed, rated other than long shot, and within the limits and earlier answers. Order: by chance, with long shots after the others, then local jobs, then dropped or unrated. A filter's omissions are never called missing.
- A "Not interested" reason teaches the picks for 90 days, by rules the page names: pay at or below the refused pay, senior, same place, or a kind refused three times. Unknown pay is never a reason.
- The limits stand above the jobs with every rule in words, how many each leaves out (a job counts under its first failed rule) and where to change it. The page never proposes or changes a limit by itself. Title, employer, place and address of a dropped posting are kept only if the title fits, until judged again.
- The open job says where pay, drive town and years came from, and says nothing it does not know. What is unknown says so, and the page never says a posting is open.
- At 390 by 844 the first job and the most urgent due follow-up, with Copy the note, show without a press.

## Decisions (JOB-06)

Ten stages, any may follow any. The first time of applying stays. Notes are added, never changed. "Not this company" hides the employer. Every change keeps history and can be undone in order, also back to no decision. A repeated posting has one decision. I applied sets a follow-up a week on. Later only moves the job to the end.

## Applying, adding, interviews (JOB-14, JOB-16, JOB-18)

- The closest resume by the rating's word counts is proposed, and the owner can change it. Saved answers (up to 40) and the follow-up note are copied, never sent. The posting is kept as it read when first marked applied.
- A job can be added by a Greenhouse, Lever or Ashby link (only that site's fixed address is asked, only while fetching is on) or by typing. One already held is opened, not added again. It is saved, never dropped by the rules, and kept through imports and fetches.
- An interview or offer moves the stage forward only, never back or reopening an ended one, and sets the next step unless the owner typed one. Up to 12 interviews.
- An offer shows pay beside the lowest and what goes out each month. After tax is the owner's share (75% until changed) and called rough. Finance is read on the page only: the Job Search server never reads it, and nothing of it is sent or stored.

## Resumes (JOB-31)

The page opens on two cards: the **Source document** (the record: how much is checked, what is left as one list, and the name and contact details for the files) and the versions, each with its Word and PDF files. The record holds the owner's work, schooling, certificates and skills, each line checked or to check. Import adds lines to check, drops no text and overwrites nothing. A version is a choice of lines with no text of its own. Checked lines can be unticked. Only checked lines reach a Word or PDF file, copied as written, and a character the PDF cannot show means no file. The files downloaded for a job are kept with the application and never change. Nothing of it uses AI or an outside request.

## Results (JOB-19)

Read only, each application counted once. No claim from little: under 15 applications are hints, and a group leads only with 8 or more in it and the next, 20 points apart and unlikely by chance (1 in 100). Applications under 14 days old are "still early". A "no" counts as an answer.

## Settings (JOB-13, JOB-20, JOB-21, JOB-26)

- Groups: What you want, Where to look, Applying. A group shows what each part holds, and one part's fields at a time. The Product Owner is on the Agents page.
- Limits, towns (the owner types minutes, no map service), local jobs, hidden employers, employers and searches are changed here. A save changes only what is shown and leaves the rest to the letter. Contradictions and words matching any title are refused. Limits can be tried first, changing nothing. The last save can be undone.
- Changed limits apply to the picks at once and to fetching from the next fetch. Weights, pattern rules, states to move to and agencies stay in the settings file. Switches stay on the server.
- A showing of a hidden employer survives later imports. Pausing or removing an employer removes no posting or decision.
- An employer is added by its jobs page link. The link is never fetched itself: Atlas reads that known board once, only while fetching is on and no fetch runs, never at a site that asked to be left alone. The same board is not added twice, and two employers at one site need two names.
- The public employer list (career-ops, CC BY 4.0, shown with its license) is downloaded only on a press, about 35 MB from a fixed GitHub address, sending nothing about the owner. It is not in the repository or backups. Only names and links are kept from it and nothing is run. A bad or much smaller download changes nothing.
