# Using Atlas

*Last edited 1 January 2027.*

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

What needs you, who is working and how far development is. Press a row to open it. **Coming up** has what is due within a week. What could not be read says so.

## Job Search

Atlas finds jobs and keeps track. You send every application.

- **Today** lists every job worth a look, best chance first. Sort or filter it; industry is guessed. **Copy the note** serves a due follow-up.
- **Search rules and results** has your limits and counts. A count opens its list. **Left out** shows what each rule dropped.
- **The open pick** shows pay, years and skills beside yours, where they come from, and reasons. The score is your chance of hire; press it for the sum. Press **Save**, **I applied**, **Not interested** or **Later**. Your reasons teach the picks. The rules can miss things, so read it.
- **Get ready to apply** says which resume fits best, has your usual answers to copy and keeps the posting as it read that day. **I sent it** sets a follow-up a week later.
- **Resumes** keeps your facts once. Tick what is right, then download versions as PDF or Word. Atlas keeps them with each application.
- **Applied** shows where each application stands. **Add an interview** and **Add an offer** are inside each one. **What gets answers** adds up what worked.
- **All jobs** searches every posting. Weak matches are hidden until you show them. **Local jobs**, under status, are jobs near home outside your own kind of work.
- **Add a job** takes one you found.
- **Settings** has everything you can change. Nothing counts until you press **Save**.

**Drafts** and a weekly look at your search are off until your yes, given after you read what is sent. A draft uses only your own facts and marks the rest. The check can miss things, so read it all. One that cannot reach Claude says why.

Atlas fetches every 12 hours. LinkedIn and Indeed are asked about once a day, as a trial. Their terms forbid this, so they may refuse. Workday refuses Atlas. Add the employer's own careers site instead. What you decide in Atlas does not go back to the older app. If both changed, Atlas shows both.

## Finance

- **At the top:** what is left to spend per day, what a month costs and brings in, and each day's spending. "Left per day" needs a monthly limit, set on the **Budget** card.
- **Below:** subscriptions and price rises, loans, accounts, bills, budget and every transaction with a search.
- **To change something,** press the button beside it. A category can change for one row or all with the same text. The bank's amounts, dates and names stay.
- **Balances the bank does not send,** such as retirement, you type under **Accounts and cards** or **Net worth**.
- **How long the cash lasts** lets you try another income, unsaved. **Today** shows the day and why it moved.
- **Bank data** comes every 6 hours through SimpleFIN Bridge, read only. Connect it under **Settings**. **Sync now** asks at once. After an outage Atlas gets up to 89 days back and names missing days.
- Hotels and flights count as work travel until you press the button on **Spending**.

A pending purchase can return as a new row once posted, without your changes.

## The other apps

- **Burble** scores the weather at your drop zones, with the reasons. **Open load board** opens Burble's own page. To add one, press **Get the directory** under **Load boards** and type its name. It is weather arithmetic, not a safety decision.
- **Food** shows what you can cook from what you have, and what to buy where. Tap what you have, and again when it is gone. **Add a receipt** takes prices by Scan Text on your iPhone.
- **Income experiments** tests ways of earning on paper. Each experiment ends with keep going, stop or promising. Your usual costs and the auctions to look for are under **Settings**. Atlas never buys or bids.
- **GigCheck** is set aside for now. It shows once a shift is stored.

## Agents

An agent is a helper with one job. All of them run a **pretend AI** until you connect Claude yourself, by [section 15 of the host guide](../ai/HOST.md#15-let-agents-work-with-claude).

<img src="images/atlas-agents.png" width="320" alt="The Agents section on a phone. Cole is at the top, Atlas at the bottom and four agents between them, two ready and two off. Lines show how many messages went between each pair.">

- **By topic** shows each agent beside the app it works on: what it does now, what is next and what stops it.
- Press an agent to switch it on or off, read its runs, change it or give it a job. A finished job waits for you.
- **Send it back** at a finished job tells the next try, in your words, what should be different.
- When you approve a large ticket, a Software Architect can write a design first. Nothing is built before you accept it. You add that agent yourself.
- A Test Engineer can write the tests before the work. They go on without asking you once a review approves them, and you can still send them back. The finished work always waits for you.
- You can write how an agent works. A new version counts only after a trial that the checker approved. **Go back to the fixed words** undoes it.
- **Advisors** answer a hard question. They are off, and nothing acts on an answer.

Agents work in a sealed container that cannot see your files, passwords or network. **Usage** appears after the first real job. Its fuel gauge keeps part of the weekly allowance for you.

## Development

- **Atlas's own version** says what runs here and what is newer. [Updates](3-At-Home.md#updates) has the details.
- **Accepted work** shows what became of results you accepted. Once set up, accepting one opens a pull request at GitHub, where anyone can read it. Nothing is merged.
- **Open changes** lists the changes waiting on GitHub, sorted by what they need. You cannot merge here. When its reader has stopped, it says so and shows when the last report came.
- **Features** shows for each feature what was agreed, what is proven, what blocks it and who acts next. **Accept this commit** appears when only your decision is missing.
- **Project index** shows each project’s next step and shared note.
- **Lines of code** shows the project's size by area or model. Press a row to hide it; drag the strip to zoom.

![A feature on a wide screen, as a drawing. The agreed plan leads to four jobs, then to the checks, the independent review, the owner's decision and the deployment.](images/atlas-chain.png)

## Status, Network and Settings

- An open app follows what changes in Atlas by itself, within seconds.
- **Status** shows the computer Atlas runs on, live and in graphs up to 1 year, its uptime, drive and copies, and the **services** Atlas runs by itself.
- To hear of a problem on your iPhone, open Atlas from the Home Screen and press **Turn on alerts** under **Settings**.
- **Network** shows NextDNS counts, once that is set up.
- **Settings** has **What’s new** after updates, Atlas's colors, the alerts on your phone, the devices that can sign in and the limited sign-ins, where **Revoke** cancels one. **Activity** lists what was done and refused. It links to each app's settings, and back.

**Chat** with ChatGPT is built and off. A practice copy with made-up data has more screens. [docs/ai/atlas.md](../ai/atlas.md) says how to start one.
