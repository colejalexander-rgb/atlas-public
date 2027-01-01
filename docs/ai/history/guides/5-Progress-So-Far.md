# Progress so far

*Last edited 31 December 2026.*

> **History.** Replaced on 31 December 2026 by the [five current pages](../../../Human%20Read-Me/README.md).

This page tells you what has been built, how well it has been checked, and what has not been proven.

## The short version

- **Built:** Atlas and its companion parts exist and work together on made-up data.
- **Checked:** the automatic tests pass. That includes the tests that open Atlas in a real web browser.
- **At home:** Atlas runs on your Windows desktop, since 31 December 2026 with everything built in the night before. You have signed in from your phone with Face ID.
- **New versions:** your desktop now gets them from GitHub, by itself while you are not using Atlas, or when you press the button. One that changes your data, its settings or a program on the computer waits for your press.
- **Your records:** Finance, Job Search, GigCheck and Burble have pages that can show your own records, once a copy is brought over.
- **Live data:** Finance can update itself from the bank, and Job Search can fetch new postings, once you switch each on.
- **Not done:** none of the older apps is replaced, no lamp is connected, and no AI works in Atlas by itself. Claude did one trial job, started by hand.
- **Waiting for you:** see [what is waiting for you](6-Roadmap.md#what-is-waiting-for-you).

## Four different kinds of "done"

A change can be further along in one way than another, so these pages keep them apart.

| Stage | What it means | Where Atlas is |
|---|---|---|
| Built and tested | The code exists and passes its tests on made-up data | **Yes** |
| Merged | It is part of the main version on GitHub | **Yes** |
| Accepted | You looked at it and said yes | Not recorded for any feature |
| Live | It runs at home with real data and has been seen working there | In part. Finance, Job Search and the list of open changes have been seen working with real data. No older app is replaced, and some checks are still open |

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

Numbers that are missing here were small fixes, were closed without being used, or are to-do items. GitHub numbers its to-do items, called issues, in the same series.

### In the public repository, on 30 December 2026

All of this is on your desktop. The numbers start again at 1 there.

| Pull requests | What they added |
|---|---|
| 5 | GitHub's checks take about two minutes instead of about six |
| 8, 10, 11, 13 and 16 | The list of open changes under Development |
| 4 and 7 | Burble's page, and your list of drop zones |
| 12, 14, 18, 19 and 20 | Live bank data, bills, budget and how long the cash lasts, and changing your finance records |
| 17, 21 and 43 | Changing a job decision, and Atlas fetching new postings itself |
| 26, 29, 41, 53 and 59 | Atlas's own ratings for the postings it finds |
| 27, 36 and 39 | An installed Atlas that shows only real things, the resale test page and a chart of lines of code |
| 28, 30 and 34 | The computer's state and backup age on Status, Atlas's own timed jobs on Services, and a comparison of the job search with the older app |
| 40 | Bringing back one app from a backup. It had not been tried on Windows on 30 December 2026 |
| 25, 42 and 60 | Alerts to the iPhone |
| 37, 51 and 58 | One private memory that Claude and ChatGPT share |
| 55 and 65 | A guarded way for an agent in its sealed container to reach one AI company, tried with a stand-in |
| 50, 54, 57, 61, 62, 64, 66 and 68 | The Orbit redesign: Today first, agents by topic, how a feature hangs together, and agents beside an app |

### Built in the night to 31 December 2026

This has been on your desktop since 31 December. Nearly all of it was tried on made-up data only, so the first days with your own records are the real test.

| Pull requests | What they add |
|---|---|
| 69 and 98 | Job Search picks at most five jobs a day, shows them one at a time and shows where each application stands |
| 107, 113 and 117 | Your limits changed on the page, one page to get ready to apply, and adding a job you found yourself |
| 119, 125 and 126 | Interviews and offers, which applications get answers, and jobs that are listed again |
| 74, 96 and 120 | Nine more kinds of employer sites are read, and closed jobs leave the list |
| 93 | A look-only check that nothing you decided in the older Job Search app is missing |
| 81, 100 and 105 | Finance shows what is left per day, the run rate, each day's spending and what you kept in each month |
| 99, 106 and 111 | Subscriptions, price rises and charges that are easy to forget |
| 110 and 115 | When each loan is paid off, and loans you add yourself |
| 118 and 127 | After a bank was away Finance gets the weeks it missed, without counting a purchase twice |
| 72, 88, 91 and 102 | One page for income experiments, with government surplus auctions as the second one |
| 86 | Links to Burble's live load boards |
| 82, 101, 114 and 116 | Agents can work on named projects, each with its own model. Two advisors can answer hard questions. What an agent changed is shown in full. Only the pretend AI runs |
| 67 and 70 | What Claude's own program needs to do one job started by hand, and the record of the first such job |
| 84 | A new project starts from a template with one command |
| 94 | The count of lines of code follows GitHub |
| 85, 92, 95, 109, 112, 121, 122 and 123 | The code tidied into smaller parts, ten faults of the page fixed, every page checked in the engine of Safari, and Atlas still quick with years of data |
| 71, 77, 78 and 83 | GitHub proposes newer versions of the outside code, and nothing changes until one is merged |
| 73, 75, 76, 80, 87, 89, 97 and 104 | Things that are ready and stay off until you say yes: [the list](6-Roadmap.md#ready-and-off-until-you-say-yes) |

### On 31 December 2026

This came with the second update of that day.

| Pull requests | What they add |
|---|---|
| 128 and 133 | Where Atlas looks for jobs: employers and search words changed on the page, and employers picked by name from a public list |
| 134 and 139 | A failed bank update says what went wrong. Atlas waits longer for a slow answer and asks again when the bank service is not ready |
| 135 | You can count hotels and flights as spending |
| 137 | Employers on Workday are read more slowly, each about once a day |
| 132 | A Product Owner for Job Search, an agent that proposes improvements and never decides. It is off |
| 136 | The program for LinkedIn and Indeed runs in a sealed container of its own |
| 129 and 138 | Fixes in the small program that updates Atlas, one of them for a false alarm at your first press |
| 131 | Small faults found by the second security check, among them one in how old backups are thinned out |

What is merged later arrives by itself, or waits for your press. The first of it is 140: Atlas finds jobs near home by itself, outside your own kind of work, and keeps them on a list of their own.

The numbers that are missing in these tables were guides, plans and small fixes.

## How well it has been checked

**On your desktop and phone.** Since 29 December Atlas has run on your Windows desktop. Your phone opened it privately, a cancelled sign-in was refused, and Face ID and Windows Hello both worked. Your older apps kept running.

**Automatic tests.** GitHub's computers run every test on each change, with made-up data, and nothing is merged until all pass. About 50 groups open Atlas in a real web browser. One more opens every page at iPhone size in the engine that Safari uses. That is close to an iPhone, but it is not one. None of the browser tests has run on Windows or a phone.

**On GitHub.** GitHub repeats the tests on every pull request, including the ones that open Atlas in a web browser. It also builds the sealed box that Atlas runs in and starts it with the desktop's own settings.

**The updates of 31 December.** Both were practised first on a computer in the cloud, with the desktop's own settings and made-up records, and going back worked there too. An assistant installed the first one. The second was the first that you started yourself with the button. The checks before and after showed the same records and the same money totals each time.

**A practice move.** On 29 December Atlas was installed on a simulated Linux computer from start to finish, and a backup was restored there. It shows that Atlas can move to another computer if you ever want that.

**A second opinion.** ChatGPT reviewed pull requests 21 to 29 and found three real problems, which Claude fixed. Separate Claude sessions then rechecked those fixes and other changes that had not been reviewed, and found more problems. One was that some private Google links could still get into the shared development records, so every Google address is now refused there.

**The gap that remains.** Since then a second Claude session reads every large or risky change before it is merged. It finds real faults, but it is the same AI model that wrote the change, so that is not an independent review. ChatGPT's last look, on 30 December, was at the older private copy. A review of today's code by another AI is still open.

## What nobody knows yet

These cannot be answered from the cloud. They need your devices.

- Whether Atlas ever slows down your games.
- How well the new app pages suit you on your own phone, and with your own records.
- Whether the things that are ready and off work with the real services, such as Google Drive or your AI accounts.
- Whether real lights, a TV or a radio receiver work with it.

What has been tried on your own computer is written in your private notes, with dates.

For the full list, item by item, see [STATUS.md](../../../process/STATUS.md).
