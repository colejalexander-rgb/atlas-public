# Using Atlas

*Last edited 31 December 2026.*

This page says how to open Atlas and what each part of it does. Pictures show made-up data.

## Open it

1. Turn Tailscale on, on the phone or computer you use. The desktop must be on and signed in to Windows.
2. Open Atlas's private address, or its icon on your Home Screen.
3. Press **Sign in with Face ID or Windows Hello**.

To add a phone or computer, open **Settings** on a device that is signed in and press **Make a code for another device**. **Remove** locks a lost device out.

## Always on screen

<img src="images/atlas-today.png" width="320" alt="Today on a phone, with made-up data. Good evening, four things need a look, two agents work, no feature is blocked, and the first four rows of Needs attention.">

- **The menu.** On a phone the main sections are along the bottom and **More** has the rest. On a computer they are on the left. A section that has nothing real to show is hidden.
- **In an app** the app has the window, with one bar above it: the menu, a star back to Today, the app's name, which opens the other apps, and the app's own tabs where there is room. **Agents** there shows who works on the app.
- **Search** finds a section, app, feature or agent and takes you there. It never changes anything.
- **The status box.** Green: everything that reports is well. Red: at least one confirmed problem. Amber: Atlas cannot say, because something has not reported.
- **Stop all work** ends running work and refuses new work and every limited sign-in. You can still look. **Resume work** ends the stop.
- **Undo** takes back your newest change in most places.

| Key | What it does |
|---|---|
| Ctrl K, or / | Search |
| 1 to 9, then 0 | Open a section, in the order of the menu |
| S, A, X, L | In Job Search on the open pick: save, I applied, not interested, later |
| ? | All shortcuts, and a box to switch them off |
| Esc | Close what is on top |

## Words on every page

| Word | Meaning |
|---|---|
| **unknown** or **not known** | No reading Atlas can trust. It is not zero, and it is not fine |
| **stale** | A reading that is too old |
| **sample**, **simulated** or **pretend AI** | Made up |
| **waits for you** | Only your press moves it on |

## Today

What needs you, who is working and how far development is. Press a row to go to the thing itself. **Start review** opens the first one. **Coming up** has the steps due within a week. What could not be read says so.

## Job Search

Atlas finds jobs, helps you decide and keeps track. You send every application yourself.

- **Today** has every job that is worth a look in one list, best first. It goes on as you scroll. Above it stands what to do next: late steps, interviews, offers and applications that went quiet.
- **What Atlas looks for** stands above the jobs: titles, lowest pay, drive, years and how many places it reads. Press one to change it. **Left out** opens every rule with the number of jobs it left out, the jobs themselves and the towns that are not on your list.
- **The open pick** shows pay, years and skills beside yours, with the reasons for and against. Press **Save**, **I applied**, **Not interested** or **Later**. Your reasons teach the picks. Fixed rules read the posting and can miss something, so read it before you apply.
- **Get ready to apply** says which resume fits best, has your usual answers to copy and keeps the posting as it read that day. **I sent it** sets a follow-up a week later.
- **Applied** shows where each application stands. **Add an interview** and **Add an offer** are inside each one. **What gets answers** adds up what worked.
- **All jobs** is every posting, with search. Weak matches are hidden until you show them. **Local jobs**, under status, are jobs near home outside your own kind of work.
- **Add a job** takes in one you found yourself.
- **Settings** has everything you can change here: your limits, the drive to each town, local jobs, employers, hidden employers, searches, fetching, your answers, drafts and the **Product Owner**. Nothing counts until you press **Save**.

**Drafts** for an application and a weekly look at where your search is going are built and off. Each needs its own yes from you, after you read exactly what would be sent. A draft uses only what you wrote about yourself, and marks what your own lines do not say. The check compares words and can miss things, so read every part. Once drafts are on, the agents' loop on your computer fetches the draft you asked for. If it could not reach Claude, the draft keeps waiting and says why. Atlas never sends an application.

Atlas fetches every 12 hours. LinkedIn and Indeed are asked about once a day, as a trial. Their terms forbid automated reading, so they may refuse for a while. Employers on Workday refuse Atlas, so your older app still reads those. What you decide in Atlas does not go back to the older app. If both changed, Atlas keeps yours and shows both.

## Finance

- **At the top:** what is left to spend per day, what a month costs and brings in, and each day's spending. "Left per day" needs a monthly limit, set on the **Budget** card.
- **Below:** subscriptions and price rises, loans, accounts, bills, budget and every transaction with a search.
- **To change something,** press the button beside it. A category can change for one row or all with the same text. The bank's amounts, dates and names stay.
- **Balances the bank does not send,** such as retirement, you type under **Accounts and cards** or **Net worth**.
- **How long the cash lasts** lets you try another income, unsaved.
- **Bank data** comes every 6 hours through SimpleFIN Bridge, read only. Connect it under **Settings**. **Sync now** asks at once. After an outage Atlas gets up to 89 days back and names days that may be missing.
- Hotels and flights count as work travel until you press the button on **Spending**.

A pending purchase can return as a new row once posted, without your changes.

## The other apps

- **Burble** scores the weather at your drop zones, with the reasons. **Open load board** opens Burble's own page. To add one, press **Get the directory** under **Load boards** and type its name. It is weather arithmetic, not a safety decision.
- **Income experiments** tests ways of earning on paper. Each experiment ends with keep going, stop or promising. Your usual costs and the auctions to look for are under **Settings**. Atlas never buys or bids.
- **GigCheck** is set aside for now. It shows once a shift is stored.

## Agents

An agent is a helper inside Atlas with one job. All of them run a **pretend AI** until you connect Claude yourself, by [section 15 of the host guide](../HOST.md#15-let-agents-work-with-claude).

<img src="images/atlas-agents.png" width="320" alt="The Agents section on a phone. Cole is at the top, Atlas at the bottom and four agents between them, two ready and two off. Lines show how many messages went between each pair.">

- **By topic** shows each agent beside the app it works on: what it does now, what is next and what stops it.
- Press an agent to switch it on or off, read its runs, change it or give it a job. A finished job waits for you.
- **Send it back** at a finished job tells the next try, in your words, what should be different.
- When you approve a large ticket, a Software Architect can write a design first. You read it as plain text, and nothing is built before you accept it. You add that agent yourself.
- A Test Engineer can write the tests before the work. They go on without asking you once a review approves them, and you can still send them back. The finished work always waits for you.
- You can write how an agent works. A new version counts only after a trial that the checker approved. **Go back to the fixed words** undoes it.
- **Advisors** answer a hard question. They are off, and nothing acts on an answer.

Agents work in a sealed container that cannot see your files, passwords or network. **Usage** appears after the first real job. Its fuel gauge keeps part of the weekly allowance for you.

## Development

- **Atlas's own version** says what runs here and what is newer. [Updates](3-At-Home.md#updates) has the details.
- **Accepted work** shows what became of results you accepted. Once you set it up, accepting one opens a pull request at GitHub, where anyone can read it. You can switch that off there. Nothing is merged by it.
- **Open changes** lists the changes waiting on GitHub, sorted by what they need. You cannot merge here.
- **Features** shows for each feature what was agreed, what is proven, what blocks it and who acts next. **Accept this commit** appears when only your decision is missing.
- **Lines of code** shows the size of the project over time, and **Where the lines go** what they are for.

![A feature on a wide screen, as a drawing. The agreed plan leads to four jobs, then to the checks, the independent review, the owner's decision and the deployment.](images/atlas-chain.png)

## Status, Services, Network, Records and Settings

- **Status** shows the desktop: disk, Docker, Tailscale, and how old the last backup is. To hear of a problem on your iPhone, open Atlas from the Home Screen and press **Turn on alerts** under **Settings**.
- **Services** lists the jobs Atlas runs by itself and how each did this week.
- **Network** shows NextDNS counts, once that is set up.
- **Records** has the history.
- **Settings** has Atlas's colors, the alerts on your phone, the devices that can sign in and the limited sign-ins, where **Revoke** cancels one. It also leads to the settings of each app, and each app's settings lead back.

**Chat** with ChatGPT is built and off. A practice copy with made-up data has more screens. [atlas/README.md](../atlas/README.md) says how to start one.
