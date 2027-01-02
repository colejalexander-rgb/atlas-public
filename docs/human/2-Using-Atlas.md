# Using Atlas

*Last edited 2 January 2027.*

How to open Atlas and what each part does. Pictures show made-up data.

## Open it

1. Turn Tailscale on, on the phone or computer you use.
2. Open Atlas's private address, or its icon on your Home Screen.
3. Press **Sign in with Face ID or Windows Hello**.

To add a device, open **Settings** on one that is signed in and press **Make a code for another device**. **Remove** locks a lost device out.

## Always on screen

<img src="images/atlas-today.png" width="320" alt="Today on a phone, with made-up data. Good evening, four things need a look, two agents work, no feature is blocked, and the first four rows of Needs attention.">

- **The menu** is along the bottom of a phone, with the rest under **More**, and on the left of a computer. A section with nothing real to show is hidden.
- **In an app** one bar has the menu, a star back to Today, the app's name, which opens the other apps, and the app's tabs. **Agents** there shows who works on it.
- **Search** finds a section, app, feature or agent. It changes nothing.
- **The status box.** Green: all that reports is well. Red: a confirmed problem. Amber: something has not reported.
- **Stop all work** ends running work and refuses new work and limited sign-ins. You can still look. **Resume work** ends the stop.
- **Undo** takes back your newest change in most places.

Press ? for the keyboard shortcuts. Ctrl K searches and Esc closes what is on top.

Atlas shows **unknown** for a reading it cannot trust, which is not zero and not fine, and **stale** for one that is too old. **sample**, **simulated** and **pretend AI** mean made up.

## Today

What needs you, who is working and how far development is. Press a row to open it. **Coming up** has what is due within a week.

## Job Search

Atlas finds jobs and keeps track. You send every application.

Job Search has four tabs: **Jobs**, **Applied**, **Resumes** and **Settings**. Jobs switches between **Picked**, **All jobs** and **Saved**.

- **Picked** lists every job worth a look, best chance first. Sort or filter it. The industry is a guess. **Copy the note** serves a due follow-up.
- **Search rules and results** has your limits and counts. A count opens its list, and **Left out** shows what each rule dropped.
- **The open pick** shows pay, years and skills beside yours, and reasons. The score is your chance of hire, and pressing it shows the sum. Press **Save**, **I applied**, **Not interested** or **Later**. Your reasons teach the picks. The rules can miss things, so read the posting.
- **Get ready to apply** picks the closest resume, has your usual answers to copy and keeps the posting as it read. **I sent it** sets a follow-up a week later.
- **Resumes** keeps your facts once, in the **Source document**. Check its lines, add your name and contact, then download PDF or Word versions. **Untick** on a checked line takes it out of the files.
- **Applied** shows where each application stands, with **Add an interview** and **Add an offer** inside. **What gets answers** adds up what worked.
- **All jobs** searches every posting, and **Add a job** takes one you found. **Local jobs** are near home, outside your own kind of work.
- **Settings** has three groups: **What you want**, **Where to look** and **Applying**. Each shows what is set now, and **Change** opens one part. Nothing counts until you press **Save**.
- The Job Search Product Owner is on the **Agents** page.

**Drafts** and a weekly look at your search are off until your yes, after you read what is sent. A draft uses only your facts and marks the rest. The check can miss things, so read it all.

Atlas fetches every 12 hours. LinkedIn and Indeed are asked about once a day, as a trial. Their terms forbid this, so they may refuse. Workday refuses Atlas, so add the employer's own careers site.

## Finance

- **At the top:** what is left to spend per day, what a month costs and brings in, and each day's spending. "Left per day" needs a monthly limit on the **Budget** card.
- **Below:** subscriptions and price rises, loans, accounts, bills, budget and every transaction with a search.
- **To change something,** press the button beside it. A category can change for one row or all with the same text. The bank's amounts, dates and names stay.
- **Balances the bank does not send** you type under **Accounts and cards** or **Net worth**.
- **How long the cash lasts** lets you try another income, unsaved. **Today** shows the day and why it moved.
- **Bank data** comes every 6 hours through SimpleFIN Bridge, read only. Connect it under **Settings**, or press **Sync now**. After an outage Atlas gets up to 89 days back and names missing days.
- Hotels and flights count as work travel until you press the button on **Spending**.

A pending purchase can return as a new row once posted, without your changes.

## The other apps

- **Burble** scores the weather at your drop zones, with the reasons. **Open load board** opens Burble's page. **Show boards inside Atlas** does so. To add a board, press **Get the directory** under **Load boards**. Weather arithmetic, not a safety decision.
- **Food** shows what you can cook from what you have, and what to buy where. Tap what you have, and again when it is gone. **Add a receipt** takes prices by Scan Text on your iPhone.
- **Income experiments** tests ways of earning on paper. Each ends with keep going, stop or promising. Your costs and auction searches are under **Settings**. Atlas never buys or bids.
- **GigCheck** is set aside. It shows once a shift is stored.

## Agents

An agent is a helper with one job. It runs a **pretend AI** unless real Claude has been set up where Atlas runs. There is no tried way yet to do that on the server ([host guide](../ai/HOST.md)).

<img src="images/atlas-agents.png" width="320" alt="The Agents section on a phone. Cole is at the top, Atlas at the bottom and four agents between them, two ready and two off. Lines show how many messages went between each pair.">

- **By topic** shows each agent beside its app: what it does, what is next and what stops it.
- Press an agent to switch it on or off, read its runs, change it or give it a job. A finished job waits for you.
- **Send it back** tells the next try, in your words, what should be different.
- For a large ticket you can have a design written first. Nothing is built before you accept it.
- A Test Engineer can write the tests before the work. They go on once a review approves them. The finished work waits for you.
- You can write how an agent works. A new version counts only after an approved trial.
- **Advisors** for hard questions are off.

Agents work in a sealed container that cannot see your files, passwords or network. **Usage** appears after the first real job, with what each AI has left.

## Development

- **Atlas's own version** says what runs and what is newer. See [Updates](3-At-Home.md#updates).
- **Accepted work** shows what became of results you accepted. Once set up, accepting one opens a pull request that anyone can read. Nothing is merged.
- **Open changes** lists what waits on GitHub. You cannot merge here. When its reader has stopped, it says so.
- **Features** shows what was agreed, what is proven, what blocks it and who acts next. **Accept this commit** appears when only your decision is missing.
- **Project index** shows next steps and shared notes.
- **Lines of code**, at the top, opens the project's size. Drag, pinch or turn the wheel on the graph to zoom, and drag to move along it.

![A feature on a wide screen, as a drawing. The agreed plan leads to four jobs, then to the checks, the independent review, the owner's decision and the deployment.](images/atlas-chain.png)

## Status, Network and Settings

- **Status** shows the computer Atlas runs on, its graphs, drive, copies and Atlas's own **services**. A reading needs its small program on the server, and shows unknown without it.
- Atlas raises a notice when a reader goes quiet, memory stays high, the disk is filling fast or the updater stops reporting. A reader you switched off raises none.
- For problems on your iPhone, open Atlas from the Home Screen and press **Turn on alerts** under **Settings**.
- **Network** shows NextDNS counts, once set up.
- **Settings** has **What’s new**, colors, phone alerts, devices and limited sign-ins (**Revoke** cancels one), **Activity** and each app's settings.

**Chat** with ChatGPT is built and off. [A practice copy](../ai/atlas.md) with made-up data has more screens.
