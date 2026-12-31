# Progress so far

*Last edited 30 December 2026.*

This page tells you what has been built, how well it has been checked, and what has not been proven.

## The short version

- **Built:** Atlas and its companion parts exist and work together on made-up data.
- **Checked:** the automatic tests pass. That includes the tests that open Atlas in a real web browser.
- **At home:** Atlas runs on your Windows desktop, and you have signed in from your phone with Face ID.
- **Your records:** Finance, Job Search and GigCheck have pages that can show your own records, once a copy is brought over.
- **Live data:** Finance can update itself from the bank, and Job Search can fetch new postings, once you switch each on.
- **Not done:** none of the older apps is replaced, no lamp is connected, and no AI works for Atlas's agents.
- **Waiting for you:** see [what is waiting for you](6-Roadmap.md#what-is-waiting-for-you).

## Four different kinds of "done"

A change can be further along in one way than another, so these pages keep them apart.

| Stage | What it means | Where Atlas is |
|---|---|---|
| Built and tested | The code exists and passes its tests on made-up data | **Yes** |
| Merged | It is part of the main version on GitHub | **Yes** |
| Accepted | You looked at it and said yes | **Not recorded for any feature** |
| Live | It runs at home with real data and has been seen working there | **Not yet.** It is installed, but it replaces no older app and still needs its checks |

## What was built, in order

Each group arrived through pull requests, which are proposed changes. The ones listed here are kept in the private archive.

| Pull requests | What they added |
|---|---|
| 1 and 2 | Nine separate prototypes brought together, with the first working version of Atlas, its sign-ins, backups and app pages |
| 3 and 4 | Backups to the desktop, safe power rules, and a warning when a backup is over 48 hours old |
| 5 to 8 | App features, computer history, practice voice commands, the weather alert decoder, safe video imports, and a side-by-side view of AI costs |
| 9 and 10 | A status for every roadmap item, the Network page and a layout for wide screens |
| 11 | A written way of working: agree first, build, check, then decide |
| 21 | Job Search separates overdue follow-ups from those due today. This was the first feature built the new way |
| 22 | A method for a new assistant session to pick up where the last one stopped |
| 23 | A look-only check of the Windows desktop, and a rehearsed installation |
| 24 | A map of the software and a ranked list of things to simplify |
| 25 | A rehearsal in which one pretend assistant builds, another reviews, and repeated failures stop |
| 26 and 27 | The Features section, which refuses to call something complete without proof |
| 28 | Clearer screens when Atlas is offline, out of date or signed out |
| 29 and 30 | One ordered checklist for home |
| 31 and 32 | These guides, a tidy-up of the project documents, and the guide as a single file |
| 33 | Fixes found by a second look, corrected home instructions, a form for limited sign-ins and the GigCheck forecast comparison |
| 34 | These guides brought up to date |
| 35 | The browser checks work again on the newest screens, and more counts of one read properly, such as "1 attempt" |
| 36, 37 and 68 | Rules for changes, and status pages brought up to date |
| 38 and 41 | The status box no longer says healthy when the desktop is unknown, frozen or cut off |
| 39, 52, 63, 67 and 69 | The Services list, with 24 hours at a glance, a year of history, a notice when one stops, and counts of how often an app is opened |
| 40, 46 and 61 | Your design rules, the quiet look, a menu for desktop and phone, and search |
| 42 | A place for income experiments, on paper only |
| 43 and 70 | The fuel gauge, which keeps part of the weekly AI allowance for you |
| 44 and 60 | Home ad blocking made ready to install |
| 45 | GitHub's own test run works |
| 47, 49, 51 and 57 | Personal details taken out, and a check that refuses new ones |
| 48, 59, 73 and 81 | Notes and handoffs moved to GitHub, and shorter instructions for assistants |
| 50, 58, 62, 64, 65, 66, 71, 72 and 74 | Agents with their own switches, a map of who said what, and jobs you can give them. Only a pretend AI runs |
| 75 and 76 | Your own agents: write how one works, try it, use it and go back |
| 77, 78, 80 and 82 | Atlas checked against everyday questions: what needs you, why a shift falls short, and what happens when the connection drops |
| 79 | An estimate in Usage of which AI model wrote how much of the code |
| 86 and 95 | The checker can follow your own words, tried first by a second opinion |
| 87 | Every document shows when it was last edited |
| 88, 89, 90, 92, 93, 94, 96 and 97 | The screens compared with your design rules, and six gaps fixed: clearer labels for sample data, one look on every page, and exceptions first |
| 91, 103, 126 and 127 | GitHub also runs the tests that open a web browser, and a full run takes about half as long as before |
| 98 | Home instructions corrected after a full practice run on Linux |
| 99, 100, 101 and 109 | The new direction: Atlas takes over from all your older apps, and it lives on the Windows desktop |
| 102 | Checks that also run on Windows |
| 104, 107, 108, 110, 112, 113 and 114 | Several agents at once, jobs that build on each other, and a Gaming mode that holds heavy work back while you play |
| 105 | The page is called Atlas instead of Relay |
| 111, 116 and 117 | Signing in with Face ID or Windows Hello, and fixes from your first try on the phone |
| 115 | A new assistant session picks up shared work more reliably |
| 118 | GigCheck's shifts, weekly plan and settings kept in Atlas |
| 123 | Atlas installed on the desktop to stay, with a copy every night and a tested way back |
| 119 | Work that comes back on a schedule, and a warning when a backup is late |
| 122 and 129 | When many things are saved at once, each gets its turn in order |
| 124 | GigCheck's own page: offers, shifts, plan and settings |
| 125 | Every agent works in a sandbox, a sealed container that cannot see your files, passwords or network |
| 128 | Burble's weather scores, without a page |
| 130 | Atlas refuses requests that are far too large or come from another website |
| 131 and 132 | Finance records from the older app, and a page to read them |
| 133 and 134 | Job Search records from the older app, a page to read them, and that app's rules for postings |
| 135, 136 and 137 | Small fixes: the history no longer fills with signs of life, and a restore test counts only once its date has come |
| 138 | Every document describes Atlas on the desktop, without a second computer |

Later work, in the public repository, includes live bank data, changing your finance records, Atlas fetching job postings itself and the list of open changes. Then an installed copy that shows only real things, the computer's state and backup age on Status, a comparison of the job search with the older app, and bringing back one app from a backup. Then alerts to the iPhone, Atlas's own timed jobs on Services, its own ratings for fetched postings, the resale test page and a chart of lines of code. Bringing back one app had not been tried on Windows on 30 December 2026.

Numbers that are missing here were small fixes, were closed without being used, or are to-do items. GitHub numbers its to-do items, called issues, in the same series.

## How well it has been checked

**On your desktop and phone.** On 29 and 30 December Atlas ran on your Windows desktop. Your phone opened it privately, a cancelled sign-in was refused, and Face ID and Windows Hello both worked. Your older apps kept running.

**Automatic tests.** On 30 December all 50 groups of tests passed on a Linux computer in the cloud, with made-up data. They include opening Atlas in a real web browser. None of the browser tests has run on Windows or a phone.

**On GitHub.** GitHub repeats the tests on every pull request, including the ones that open Atlas in a web browser. It also builds the sealed box that Atlas runs in and starts it with the desktop's own settings.

**A practice move.** On 29 December Atlas was installed on a simulated Linux computer from start to finish, and a backup was restored there. It shows that Atlas can move to another computer if you ever want that.

**A second opinion.** ChatGPT reviewed pull requests 21 to 29 and found three real problems, which Claude fixed. Separate Claude sessions then rechecked those fixes and other changes that had not been reviewed, and found more problems. One was that some private Google links could still get into the shared development records, so every Google address is now refused there.

**The gap that remains.** The same AI model wrote and rechecked the 28 December fixes, so that is not an independent review. A review by ChatGPT is still open.

## What nobody knows yet

These cannot be answered from the cloud. They need your devices.

- Whether Atlas ever slows down your games.
- How well the new app pages suit you on your own phone.
- Whether real lights, a TV or a radio receiver work with it.

What has been tried on your own computer is written in your private notes, with dates.

For the full list, item by item, see [ROADMAP-STATUS.md](../ROADMAP-STATUS.md).
