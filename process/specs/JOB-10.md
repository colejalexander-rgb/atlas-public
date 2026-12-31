# Atlas searches LinkedIn and Indeed

*Last edited 31 December 2026.*

*State: installed. Waits for a look at its first real run, then a week beside the older app.*

## JOB-10 v1

31 December 2026. Follows [JOB-07](JOB-07.md), whose rules for fetching hold here too where this spec names no other. Requested by the owner on 30 December 2026: "Take in job spy for sure and queue it all", and the same evening a yes to building it left switched off. Refines CONTINUITY-01. Owner acceptance is pending.

**What it changes.** JOB-07 excluded "scraping of a large job site". The owner's request lifts that for LinkedIn and Indeed, through JobSpy, and for nothing else. JOB-07 stays as it was agreed.

**Outcome.** Once the owner switches it on, Atlas also finds postings on LinkedIn and Indeed with the owner's own search words, judges and rates them like any other and lists the ones kept. The older app is then no longer needed for these two sites, which gave most of what it kept.

**Starting point.** Code: defeff2. Atlas reads employers' boards and four remote boards. Only the older app searches the two large sites. How it does so was read from its source.

**Affected files.** New: atlas/word_search.py, atlas/word_search_child.py, atlas/test_word_search.py. Changed: atlas/job_fetch.py, atlas/job_records.py, atlas/job_search_import.py, atlas/requirements.txt, atlas/compose.yaml and the guides.

**Exclusions.** No sign-in or cookie of the owner, no proxy, no way around a refusal, no other site that JobSpy knows, no application, no message, no AI. No change to the page. No check whether a posting is still open. Nothing was asked of the real sites while building this.

**Reuse.** python-jobspy 1.5.1, MIT, https://github.com/speedyapply/JobSpy, which the older app uses too. It brings pandas and nine other packages, about 120 MB in the image, all pinned.

**What the owner should know before switching it on.** Both sites forbid automated reading in their terms. JobSpy does not say who it is: it tells LinkedIn that it is a Chrome browser, and Indeed that it is Indeed's own iPhone app, with the key of that app. Atlas leaves that as it is, because it is how JobSpy works. The sites can refuse the home's address for a while.

1. WORDS-1. Off until the owner switches it on with `ATLAS_JOBSPY=on` beside `ATLAS_JOB_FETCH=on`. Off, neither site is asked anything and the program is not started.
2. WORDS-2. The searches are private and are kept with the lists of JOB-07, in a part named `jobspy` with the older app's names. A wrong value is refused by name. Another site than the two is refused. Lists without the part stay valid and unchanged.
3. WORDS-3. The same posting. An ID, link, place and home-state search mean what they mean in the older app, so a posting that both apps bring is one posting with one decision. Pay is counted for a year, whatever the site pays by, and pay in another currency is left out.
4. WORDS-4. Kept apart and limited. JobSpy runs in a program of its own that gets none of Atlas's settings and sign-ins. Each of its requests goes to the one site it is there for, over https, without a proxy or a repeat. No redirect is followed, but for one step from a LinkedIn posting to its own other address, with the same ID. A request goes out at least 5 seconds after the last for LinkedIn and 3 for Indeed. In one run there are at most 80 requests to LinkedIn and 60 to Indeed, 12 minutes for each site, and 50 and 100 postings for a search. A program that hangs is ended.
5. WORDS-5. Judged like the rest. The rules of JOB-03 keep or drop, and JOB-09 rates. LinkedIn lists a posting without its text, so Atlas reads the text only of those the rules may keep. A search never shows what has gone, so a posting is marked as no longer listed after 30 days unseen. A job already listed from another source is not listed again.
6. WORDS-6. A refusal ends it. At the first refusal Atlas asks that site nothing more for a day, also when the site names a shorter wait. What was read before it is kept, the rest waits, and the page says why. A site that sends Atlas to a sign-in page has refused. A posting that cannot be read in full is left out and counted, and after three in a row the site is left for that run. A site that fails changes nothing and the other sources go on. No message repeats an address or a search.
7. WORDS-7. Fair turns. Each site is asked about once a day, also when the owner presses Fetch now. The search that waited longest comes first. A search that a limit left unasked or cut off keeps its turn, unless it was the first of its run. A search asks for postings since its last answer that left nothing unread and a day more, and never further back than the owner's list says. After the rules or lists change it asks that far back again.

**Different from the older app, on purpose.** One request at a time instead of several, and a stop for the day at the first refusal instead of a slower pace. Monthly, weekly and daily pay is counted for a year, where the older app does so only for hourly pay. A pay range that JobSpy guesses from the text is not taken, because the rules read the text themselves.

**Known limits.** The program runs as the same user as Atlas in the same container, so WORDS-4 keeps Atlas's sign-ins out of its settings but does not lock it away from files. Reading one LinkedIn posting uses an inner part of JobSpy, so the version is pinned and a test runs the real JobSpy against pretend sites. LinkedIn's text is read only when title and place may pass, as in the older app, so a plain title such as Assistant is dropped there although its text might have kept it. A search gives at most its number of postings and the rest is not seen. When LinkedIn's copy is found first and the employer's board brings the job later, the LinkedIn copy stays the one shown. The page calls a site that was only partly read an employer.

**Rollback target.** Remove the switch, then revert the implementation commit, after saving the lists without their `jobspy` part. The fetched postings stay.

## JOB-10 v2

31 December 2026. Before the search is switched on, the outside code gets a place of its own. Version 1 ran JobSpy as the same user as Atlas in the same container, and named that as a known limit. This version removes it. Outcome, exclusions, reuse and what the owner should know are those of version 1. WORDS-1 and WORDS-4 are changed, WORDS-8 is new, and the rest is repeated as it was.

**Starting point.** Code: 49d3e83.

**Affected files.** New: atlas/compose.words.yaml, install/test_words_docker.py. Changed: atlas/word_search.py, atlas/word_search_child.py, atlas/test_word_search.py, atlas/compose.yaml, atlas/compose.rebuild.yaml, the checks at GitHub and the guides.

**Exclusions.** Nothing is switched on, installed or asked of the real sites. The image stays one image, so the updater of UPDATE-01 needs no change.

1. WORDS-1. Off until the owner switches it on by naming atlas/compose.words.yaml beside the other Compose files, with `ATLAS_JOB_FETCH=on`. That one file starts the program and tells Atlas to use it. Off, neither site is asked anything, the program does not exist and Atlas's own container is what it was before. If the program is not there, the page says so and Atlas never runs JobSpy itself instead.
2. WORDS-2. The searches are private and are kept with the lists of JOB-07, in a part named `jobspy` with the older app's names. A wrong value is refused by name. Another site than the two is refused. Lists without the part stay valid and unchanged.
3. WORDS-3. The same posting. An ID, link, place and home-state search mean what they mean in the older app, so a posting that both apps bring is one posting with one decision. Pay is counted for a year, whatever the site pays by, and pay in another currency is left out.
4. WORDS-4. Kept apart and limited. JobSpy runs in a program of its own, apart as WORDS-8 says. Each of its requests goes to the one site it is there for, over https, without a proxy or a repeat. No redirect is followed, but for one step from a LinkedIn posting to its own other address, with the same ID. A request goes out at least 5 seconds after the last for LinkedIn and 3 for Indeed. In one run there are at most 80 requests to LinkedIn and 60 to Indeed, 12 minutes for each site, and 50 and 100 postings for a search. A program that hangs is ended.
5. WORDS-5. Judged like the rest. The rules of JOB-03 keep or drop, and JOB-09 rates. LinkedIn lists a posting without its text, so Atlas reads the text only of those the rules may keep. A search never shows what has gone, so a posting is marked as no longer listed after 30 days unseen. A job already listed from another source is not listed again.
6. WORDS-6. A refusal ends it. At the first refusal Atlas asks that site nothing more for a day, also when the site names a shorter wait. What was read before it is kept, the rest waits, and the page says why. A site that sends Atlas to a sign-in page has refused. A posting that cannot be read in full is left out and counted, and after three in a row the site is left for that run. A site that fails changes nothing and the other sources go on. No message repeats an address or a search.
7. WORDS-7. Fair turns. Each site is asked about once a day, also when the owner presses Fetch now. The search that waited longest comes first. A search that a limit left unasked or cut off keeps its turn, unless it was the first of its run. A search asks for postings since its last answer that left nothing unread and a day more, and never further back than the owner's list says. After the rules or lists change it asks that far back again.
8. WORDS-8. A place of its own. The program runs in a second container as another user, without any right of an administrator, with a file system it cannot change, and with limits on memory, processors and processes. It is given no setting, no sign-in and none of Atlas's data. It has no network. It shares one small folder with Atlas, in memory, which Atlas can only read, and it can start nothing by itself: Atlas asks and it answers. When it needs its site, Atlas itself opens the connection, to that site's one address and port, and carries the sealed bytes to and fro. So the program can reach neither the home network, nor the computer, nor another site. The number of connections and the time are counted by Atlas, not only by the program. What the program answers is treated like a page from a stranger: its size is limited, and an answer of another shape than agreed is refused and changes no record.

**Checks.** atlas/test_word_search.py with the real JobSpy and pretend sites, over the same path. install/test_words_docker.py builds the two containers and tries from inside the program's to reach Atlas's data, settings, processes and any network.

**Known limits.** As in version 1, without the first. The two containers share the computer's Docker, so a fault in Docker or in Linux itself is not covered. Within its connections to the one site, the pace of requests is kept by the program, because Atlas cannot see into sealed bytes. Needs Linux containers, as Atlas has on the desktop. Atlas started without Docker cannot use this search.

**Rollback target.** Take atlas/compose.words.yaml out of the Compose files, then revert the implementation commit. The fetched postings stay.
