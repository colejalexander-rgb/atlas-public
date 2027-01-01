# Your apps

*Last edited 31 December 2026.*

> **History.** Replaced on 31 December 2026 by the [five current pages](../../../Human%20Read-Me/README.md).

This page tells you what each part of Atlas is for, what it can do today, and how to try it safely. You do not need to know how to code.

**What you can try on this page uses made-up data.** In the Atlas on your desktop, Job Search, GigCheck and Finance can also keep your own records, copied from the older apps. Only your own sign-in shows them. Atlas connects to your bank only if you switch that on, and to nothing in your home. Words you do not know are in the [glossary](8-Glossary.md).

## Before you try anything

Your own records for Job Search, GigCheck and Finance are inside Atlas, in the **Apps** section. See [Using Atlas](2-Using-Atlas.md). The steps below let you try each part on its own.

Work in a practice copy, because some commands create or replace files:

1. On the main page of the repository on GitHub, choose **Code**, then **Download ZIP**. Unzip it. This folder is yours to break.
2. Some parts are a page you open by double-clicking the file. Those need nothing else.
3. The other parts need Python, a free program that runs the code. Install version 3.12 or newer from python.org.
4. To run a command, open the folder named in that section in File Explorer. Click the address bar, type `powershell` and press Enter. Paste the command into the window that opens.

Results are printed as plain text, often with curly brackets. That is normal.

## Job Search

**What it is for.** Sorting job openings and remembering which ones you applied to and when to follow up.

**What it can do today**

- Put each job in one of four groups: ready, compromise, review or excluded, with the reasons. A job with missing facts goes to review. It never counts as a pass.
- Give ready and compromise jobs a score out of 100. It helps you decide. It is not your odds of an offer.
- Record each stage, such as applied or interview, and refuse a second application to the same job.
- List follow-ups that are due. Atlas also shows them as overdue and due today, and shows how many applications were answered each week.

**Try it.** In the `jobs` folder:

    python jobsearch.py screen synthetic_jobs.json

You should see three made-up jobs. One is ready with a score of 95, one needs review and one is excluded.

**In Atlas.** Job Search follows a job from the first look to an offer:

- **Finding.** It picks at most five jobs a day and shows them one at a time. You set your lowest pay, the drive, the years and the titles on the page, and which employers and search words Atlas uses. You can add a job you found yourself.
- **Applying.** One page says which of your resumes fits best, holds your usual answers to copy and keeps the posting as it read that day. You send the application yourself.
- **Afterwards.** Each application shows its stage, the next step, its interviews with what to get ready, and an offer beside what goes out each month. One page adds up which applications were answered, and by what.

You can search and read all postings, ratings and decisions copied from your older app, change a decision and undo it. A newer copy from the older app can be brought over every day without losing what you changed. Once you switch it on, Atlas also fetches new postings itself every 12 hours, from company job boards, more employers' own hiring sites and remote job boards. It keeps or drops and rates each one by the older app's rules, without AI. While it fetches, new postings stand first in the list of all jobs, and a card compares what Atlas found with what your older app found, with the reason for each difference. Give it three days before judging. [Using Atlas](2-Using-Atlas.md#apps) has the steps.

**LinkedIn and Indeed.** Atlas searches these by words too, as a trial since 31 December 2026. Both sites forbid automated reading. Atlas asks slowly, about once a day and without your sign-in, and stops for a day when a site refuses. The part that reads them is written by others, so it is locked in a place of its own. It cannot see your records or sign-ins, or reach anything but the one site it reads.

**Not yet.** It does not send applications or alert you about a follow-up. It only lists it. What you decide in Atlas does not go back to the older app. The follow-up split has been built, and your decision on that demonstration is still open.

## GigCheck

**Set aside for now.** Nothing was deleted, and it can be taken up again.

**What it is for.** Checking whether a delivery offer is worth it, and what a finished shift really earned.

**What it can do today**

- Work out the hourly result of an offer after driving costs, counting every mile and minute.
- Log real shifts and show what is left after costs and money set aside for tax.
- Draw a card of minimum payouts that you can save as a picture.
- Compare what you were paid for packing jobs with what you were owed.
- Compare a shift's forecast pay, miles and minutes with what happened. You see this part in Atlas.

**In Atlas.** Atlas has its own GigCheck page that keeps your shifts, weekly goal and costs, so they are still there after a reload.

**Try it.** Open `GigCheck-Lab.html` in the `gigcheck` folder with your browser. Press **Calculate** on the example offer. It should say it is below target, at $20.06 an hour, and that the minimum payout is $20.89. Use it only while parked.

**Not yet.** It cannot read offers from any delivery app. The practice page forgets your shifts when you close or reload it, so export them first. Neither page has been tried on a real iPhone.

## Finance

**What it is for.** Checking that your records match your bank statement, and planning ahead.

**What it can do today**

- Read transactions from a CSV file, a simple kind of spreadsheet file, without counting the same statement twice.
- Compare the calculated balance with the balance on the statement.
- Mark bills as paid, different, missing or upcoming, and show how long the cash lasts. If you paid less than a bill, the rest still counts as owed.
- Show simple plans for income, a move and paying off a loan.

**Try it.** Open `finance-demo.html` in the `finance` folder. The calculated balance should be $2,150.00, with a difference of $0.00. The figures are fixed examples, so there is nothing to type.

**In Atlas.** First comes what is left to spend per day, what a month costs and brings in and which way that is heading, a bar for each day of spending, and what you kept of your income in each month. What is left per day needs a monthly limit, which you set on the Budget card. You can also read the records copied from your older Finance app: net worth, accounts, two months of spending, how long the cash lasts, bills, budget, what needs attention and every transaction. If your records hold a loan, you see when it is paid off, what interest is still to come, what a larger payment would change, and how long the cash lasts when each loan stops once it is paid. Cash less cards shows how your balance moved over 7, 30 or 90 days, with the opening, lowest and highest. A day without a kept balance stays an empty gap. Atlas finds subscriptions and other repeating charges in these records, with those that went up in price. It cannot see whether you still use something, and it cancels nothing for you. The page always says how old they are. If you connect your banks there through SimpleFIN Bridge, Atlas reads them every 6 hours. If SimpleFIN is still getting the data ready, Atlas waits and asks again, for up to 8 minutes. After a bank was away, Atlas gets the weeks it missed, up to 89 days back.

**Changing things.** Press the button beside what you want to change. On a transaction you can set its category, or say that it is not spending, for that one or for every row with the same text. You can set the budget limits, add, change or remove commitments, bills, monthly income and loans, say that something is not a bill, and set an account's type or leave it out. A message says what happened, and Undo takes back the newest change. A pending purchase can come back as a new row when the bank posts it, and then it loses what you changed. A commitment has no last day: mark it cancelled with a date when it ends. A loan needs a name, an interest rate and a balance with its day, and the text your bank shows on its payments, so that they come off the balance. You add one on the card Accounts and cards.

Your older app counts every hotel and flight as work travel, so they are not in spending. The card Spending says how much that is, and one press counts them, in past months too.

**Not yet.** You cannot change amounts, dates or names that came from the bank, the list of categories or the private settings. Once you have changed something or the bank has added rows, Atlas refuses a new copy from the older app. It does not give tax advice.

## Finance and GigCheck bridge

**What it is for.** Carrying finished shifts from GigCheck to Finance without counting any twice.

**What it can do today.** It reads a GigCheck export, checks every sum again, and stores each shift once. If a shift has changed since the last import, it refuses the whole file and changes nothing. It keeps shifts apart from bank deposits, so the same money is not counted as income twice.

**Try it.** In the `bridge` folder:

    python -c "import sqlite3, bridge; c=sqlite3.connect(':memory:'); bridge.setup(c); print(bridge.import_csv(c,open('sample-GigCheck-shifts.csv').read())); print(bridge.summarize(c))"

The first line should say 4 shifts were added. The next one shows `spendableCents` as 9271, which is $92.71.

**Not yet.** There is no button for bringing in your own export, and it does not match shifts to bank deposits. GigCheck and Finance also set tax money aside in different ways. For the same $100 shift, GigCheck shows $59.00 to spend and the Finance demo shows $63.20. That is known and is not a sum gone wrong. You will need to choose one rule before real use.

## Media

**What it is for.** Bringing in video files you own safely, playing one by its exact title, and working out what cancelled subscriptions save.

**What it can do today.** It holds a new file in a separate folder, called quarantine, until it is complete, is the kind of file it claims to be, and has passed a virus scan. It never replaces a file already in the library. Playing uses a pretend player.

**Try it.** In the `media` folder:

    python -c "import media; print(media.play(media.SamplePlayer(['Sample Film']),'Sample Film'))"

It should say the pretend screen is awake and playing Sample Film. Change the last `Sample Film` to another title and it refuses.

**Not yet.** No TV or media server is connected, and there is no page for adding files. Jellyfin, the program planned for real playback, has a settings file but has never been started. It would play only while the desktop is on. A real import also needs a virus scanner installed.

## Radio

**What it is for.** Reading public weather alerts from a radio receiver. It only listens.

**What it can do today.** It decodes the short digital message at the start of a weather alert from a sound file. Atlas has a page for these alerts and never keeps the sound.

**Try it.** The project has no sound file, so the first command makes one. In the `sdr` folder:

    python -c "import sdr; sdr.write_wav('sample.wav', sdr.encode(['ZCZC-WXR-RWT-000000+0015-3621200-SAMPLE  -']))"
    python sdr.py sample.wav

It should print the message, with `"copies": 3` and `"minutes": 15`. This is a made-up weekly test, not an alert.

**Not yet.** No receiver is connected and it has never heard a real broadcast. Never use it as your warning system. No alert on the page does not mean there is no danger.

## Home and voice scenes

**What it is for.** Setting lights to suit a moment, such as evening, movie or goodnight, and later asking for it by voice.

**What it can do today.** Nine scenes exist for pretend lights in five rooms. Atlas understands a small set of typed phrases that stand in for speech, but only in its tests. There is no box for them on the page. The **Home** section in Atlas has pretend light and desktop buttons.

**Try it.** In the `home` folder:

    python validate.py

It runs nine checks on the scenes and should end with `OK`. It shows no picture of the lights.

**Not yet.** No lamp, TV, speaker or microphone is connected. The scenes have never run in Home Assistant, the free home control program they are written for.

## Monitoring

**What it is for.** Seeing whether your computers and backups are well, and never showing an old reading as if it were new.

**What it can do today.** The demo page shows made-up computers, power and weather. A second tool, `watch.py`, is meant to run on another computer and notice if Atlas goes silent. It says so after three failed checks in a row.

**Try it.** Open `dashboard.html` in the `monitoring` folder. Change **Scenario** from Mixed state to Known outage and see how the cards change.

**Not yet.** The page never refreshes and watches nothing real. `watch.py` is not scheduled on any computer, and it cannot send you a message. It would need a second computer, because Atlas runs on the desktop. A third tool, `checkin.py`, lets a free outside service email you when Atlas goes silent. It is made for Linux. The desktop has one of its own: see [When the desktop is off](4-Home-Setup.md#when-the-desktop-is-off).

## Pi-hole home DNS

**What it is for.** Blocking many adverts for every device at home. DNS is the internet's address book, and Pi-hole is a free program that refuses to look up known advert addresses.

**What it can do today.** The settings file and an install guide are ready, and the settings have started a real Pi-hole once, in a throwaway test in the cloud. Atlas's **Network** section can display Pi-hole readings and practise changes, but it sends nothing to a Pi-hole.

**Try it.** There is no practice version. Read [the guide](../../../network/PIHOLE.md), and do not run its commands to experiment. They need a computer that is always on.

**Not for now.** It has never run at home. If the computer running it stops, devices that rely on it alone lose the internet. Your desktop is sometimes off, so it is not the right place. This waits until there is a reason to have a computer that is always on.

**Instead: NextDNS.** An outside service that does the same job without a computer at home. It sees which names your devices look up. A small program is ready to show its counts in Atlas, and it waits for your yes. [HOST.md section 12](../../../HOST.md#12-show-what-nextdns-blocked) has the steps.

## Income experiments

**What it is for.** Finding out which ways of earning are worth your time, on paper, before any money is spent.

**What it can do today.** Under **Apps**, then **Income experiments**, you write experiments, add results and get one of three answers: keep going, stop or promising. Retail arbitrage is the first: you look items up one at a time, and 20 finished items decide it. Surplus auctions collects what the government sells off in the states you choose, once you type a free key. It has not read the real list yet. Nothing here buys, bids, posts or uses AI. [Using Atlas](2-Using-Atlas.md#apps) has the steps.

## Burble

**What it is for.** Scoring the weather at a drop zone for skydiving.

**What it can do today.** It gives the same scores and No-Go limits as your older app, on made-up weather. When weather is missing or old it says Not known. It is weather arithmetic, not a safety decision.

**In Atlas.** Under **Apps**, then **Burble**, your drop zones stand in one list, with a word, a score and the reasons, and you can change your settings. Weather comes only where you switched it on. Without it every drop zone says Not known.

**Load boards.** Under **Load boards** stand the drop zones you marked **Always list it**. **Open load board** opens Burble's own live page in a new tab. The same link is in each drop zone when you open its row. Some drop zones don't show their board to the public.

**Try it.** In the `burble` folder, with Node, a free program that runs this kind of code:

    node test.js

**Not yet.** Your drop zone list has to be brought over from the older app first. You can bring your settings with it or type them in on the page. The load boards are not shown inside Atlas, because Burble's terms don't let another program copy them without written consent.

## Parked projects

**What they are for.** Pilot Dashboard, Verbal Dashboard and a GPS device are older ideas on hold. The [parked notes](../../../parked/README.md) say what is known.

**What it can do today.** Only one small file check exists, for the GPS idea.

**Try it.** In the `parked` folder:

    python archive_fixture.py

It should report 3 rows, 1 of them invalid on purpose.

**Not yet.** None of the three can be used from here. Work restarts only if you decide so.

## Your older programs

These may still run on your Windows desktop. Each keeps its own data.

| Program | What Atlas has of it |
|---|---|
| Finance | Its records can be copied over, and a page to read and change them. The bank can keep them current |
| Job Search | Its postings, ratings and decisions can be copied over, with pages from the daily picks to an offer. A look-only check says whether anything you decided there is missing |
| GigCheck | Its shifts and settings can be copied over, and a full page |
| Burble | Its settings and drop zone list can be copied over, and a page with the weather scores. Weather fetching is off until you switch it on |
| Host Metrics | None of its code or records. Atlas keeps its own history of the computer |
| Gig Gateway, Pilot Dashboard, the old controller | Nothing. Nobody working on Atlas has read their code |
| Harness | Nothing. You decided not to bring it over |

**Atlas does not replace any of them yet.** Keep using them. Do not delete, move or copy over them because something here has the same name. [Home setup](4-Home-Setup.md) explains how each is saved and checked first.
