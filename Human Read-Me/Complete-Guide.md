# The complete Atlas guide

*Last edited 31 December 2026.*

All the Human Read-Me pages in one file.

<!-- Built by combine.py. Edit the separate pages, then run: python combine.py --write -->

## Contents

- [Start here](#start-here)
- [1. What is Atlas?](#1-what-is-atlas)
- [2. Using Atlas](#2-using-atlas)
- [3. Your apps](#3-your-apps)
- [4. Home setup, explained](#4-home-setup-explained)
- [5. Progress so far](#5-progress-so-far)
- [6. Roadmap](#6-roadmap)
- [7. How to contribute without coding](#7-how-to-contribute-without-coding)
- [8. Glossary](#8-glossary)

## Start here

*Last edited 31 December 2026.*

These pages explain Atlas in everyday language. They are for anyone who wants to understand the project, try it or help shape it without writing code.

**In one sentence:** Atlas is a private project that will give you one web page for your home computers, your small apps and the work your AI assistants do.

**Where it stands on 31 December 2026:** Atlas runs on your Windows desktop, and your phone can open it privately. It can keep a copy of your Finance, Job Search and GigCheck records, and once you switch it on, Finance can update itself from your bank. Everything built in the night to 31 December has been on it since that day. No older app is replaced yet.

### Pick what you need

| I want to... | Read | Time |
|---|---|---|
| Understand what this is | [1. What Is Atlas?](#1-what-is-atlas) | 6 minutes |
| Open Atlas and click around, or look up one page of it | [2. Using Atlas](#2-using-atlas) | 10 minutes to start. All of it takes about 40 |
| Know what each app does | [3. Your Apps](#3-your-apps) | 14 minutes |
| See how it runs at home, and what is left to do there | [4. Home Setup](#4-home-setup-explained) | 9 minutes |
| Know what is finished | [5. Progress So Far](#5-progress-so-far) | 10 minutes |
| Know what comes next, and what is waiting for me | [6. Roadmap](#6-roadmap) | 5 minutes |
| Suggest an idea, report a problem or approve a change | [7. How To Contribute](#7-how-to-contribute-without-coding) | 8 minutes |
| Look up a word | [8. Glossary](#8-glossary) | As needed |

New here? Read page 1, then page 6.

### Three things to remember

1. **"Works on sample data" is not "works at home".** These pages always say which one they mean.
2. **At home, follow [HOME.md](../HOME.md) and nothing else.** Page 4 explains it, but HOME.md is the instruction list.
3. **You can stop at any point.** No step is urgent, and leaving a decision open breaks nothing.

### Keeping these pages true

Pages 5 and 6 go out of date fastest. Whoever changes the project should update them in the same pull request. The technical version of the same facts is [ROADMAP-STATUS.md](../ROADMAP-STATUS.md). If the two disagree, trust that one and fix this one.

---

## 1. What is Atlas?

*Last edited 31 December 2026.*

After reading this page you will know what Atlas is, how the parts fit together, where your information lives, and what the software deliberately will not do.

**The state today:** Atlas runs on your Windows desktop, and you can open it on your phone. It can keep a copy of your Finance, Job Search and GigCheck records, and can fetch new bank and job information once you switch that on. Your older apps still run, and no home device is connected. No AI works by itself in Atlas yet. Claude did one trial job on 30 December 2026, started by hand with your yes.

### The short answer

**Atlas** is one folder of software, stored on GitHub, a website that keeps code and every past version of it.

Its front door is a web page, also called Atlas, that you open on a phone or computer. The page was called Relay until 30 December 2026. It is meant to show whether your home computers are healthy, what work is going on, and what is waiting for your decision.

Atlas exists to solve three everyday problems:

- **Too many separate places.** Several small apps and computers each have their own screen. Atlas is meant to give you one.
- **Lost context.** Different AI assistants, on different devices, need to pick up the same work without you explaining it again.
- **Uncertain answers.** A page that says "all fine" when it does not know is worse than no page. Atlas is built to say "unknown" instead.

### How the parts connect

Solid lines work today. Dotted lines are planned and not in use yet.

```mermaid
flowchart TD
    You["You, on phone or desktop browser"]
    AI["AI assistants: Claude and ChatGPT"]
    Atlas["Atlas, on your Windows desktop"]
    GitHub["GitHub: code, plans and decisions"]
    DB[("Atlas's database: history")]
    Apps["Your older apps, on the same desktop"]
    Copy["Backup, away from the desktop"]

    You -->|"private connection"| Atlas
    You -->|"decide and approve"| GitHub
    AI -->|"propose changes, add notes"| GitHub
    GitHub -->|"tested version is installed"| Atlas
    Atlas --> DB
    Apps -.->|"move in, one at a time"| Atlas
    DB -.->|"every night"| Copy
```

In words:

1. You open Atlas from your phone or desktop. The connection goes through Tailscale, a private network that only your own devices can join.
2. Atlas runs on your Windows desktop, in a sealed box of its own beside your older apps. When the desktop is off or asleep, Atlas is off too. Nothing at home may depend on it, so lights keep their switches and the internet keeps working.
3. Atlas keeps its history in one file. A copy goes to a second disk every night. A copy must also go to a place outside the computer before Atlas replaces any of your older apps.
4. Your older apps keep running until Atlas has a proven replacement for each, one at a time.
5. The assistants work on the code in GitHub and keep shared notes there. Atlas does not start a real assistant today.

**It can move.** Atlas is not tied to this desktop. It is built so that a backup can bring it back on another computer. No second computer is planned.

### Where information lives

Each kind of information has one home, so two copies cannot quietly disagree.

| Kind of information | Its home | Example |
|---|---|---|
| Decisions and plans | GitHub | Which app moves first |
| Code and its tests | GitHub | The program that draws the Atlas page |
| History of what happened | Atlas's database, a single file on the desktop | Who tried a task, and whether it passed |

Real bank statements, personal exports and passwords do not belong in GitHub.

### What each folder is

| Folder | What it is |
|---|---|
| `Human Read-Me` | These guides, written for people who do not code |
| `atlas` | The web page, its rules and its history |
| `jobs` | Job Search: tracks applications and follow-up dates |
| `gigcheck` | GigCheck: works out what a delivery shift or offer really pays |
| `finance` | Finance: a ledger, bills, and how long cash would last |
| `bridge` | Carries shift results from GigCheck to Finance without counting any twice |
| `media` | Checks video files before they enter a library |
| `sdr` | Decodes public weather alert signals from sample audio. It only listens |
| `home` | Practice lighting scenes, and setup files for smart home and video software |
| `network` | Setup guide for Pi-hole, a tool that blocks adverts for the whole home |
| `linux` | What Atlas needs on a Linux computer: status readings, encrypted backups and a setup guide. On the desktop only its pull request reader is used. The rest keeps a later move possible |
| `install` | A look-only check of the Windows desktop, a rehearsed installation, and the small programs that look after an installed Atlas, such as its backup |
| `migration` | Checks that nothing is lost when an app moves to a new place |
| `host-readiness` | A look-only list of what a Windows computer has and runs |
| `monitoring` | A watcher that notices, from another computer, when Atlas goes silent |
| `process` | The working rules, agreed specifications and list of requirements |
| `burble` | Burble: weather scores for a drop zone. The page in Atlas uses them |
| `experiments` | Ideas for earning money, their limits and the rules for stopping. The Income experiments page uses them |
| `template` | Starts a new software project with its rules and checks in place |
| `parked` | Older projects set aside for later |
| `.github` | Settings GitHub uses when someone proposes a change |

For what each app does, read [Your Apps](#3-your-apps).

### The safety rules, and why they exist

| Rule | Why |
|---|---|
| Old or missing readings show as **unknown** | An old "all fine" could hide a real problem |
| One red button, **Stop all work**, stops work in Atlas | You should never have to find out which part to stop |
| Each helper or assistant gets its own limited sign-in | One leaked sign-in should not open everything, and you can cancel it alone |
| The same request sent twice counts once | A weak phone signal must not create two of anything |
| Risky actions need your approval, once, for a short time | A "yes" from this morning must not still work tonight |
| Whoever did the work cannot approve it as the reviewer | People and assistants miss their own mistakes |
| A computer is never power-cycled on a guess | A lost network connection can look the same as a frozen computer, and cutting power can lose work |
| No paid fallback | When an AI allowance runs out, work pauses instead of spending money |
| Backups count only after a test restore | A backup nobody has opened may be empty |

Some of these rules are enforced by the software. Others, such as testing a restore at home, still depend on a person doing them.

### What Atlas does not do

- It does not control a real light, plug, TV or computer. In the Atlas on your desktop, the buttons change your real records there. In a practice copy they only change made-up ones.
- Its agents do not run Claude, ChatGPT or any paid service by themselves. A pretend program stands in for them. Your own chat with ChatGPT, and two advisors you can ask a hard question, are built and off until you switch them on.
- It does not connect to your bank or to job boards until you switch that on. With the bank it only reads, through a service called SimpleFIN Bridge. It never connects to your email and does not apply for jobs.
- It can ring on your iPhone when something breaks, once you turn that on. It sends no email itself. An outside service can send you one when the desktop is off, [once that is set up](#when-the-desktop-is-off).
- It does not replace your existing Windows apps yet. They are separate and unchanged. A copy of their records can come in. A newer copy has to be brought over again, which for Job Search can be done every day.
- It does not listen to you. The voice feature is tested with typed sentences, and no microphone is connected.
- It is not finished. Most of its tests use made-up data. They are useful evidence, but not the same as real use.

### Where to go next

- To try it, read [Using Atlas](#2-using-atlas).
- To see how it runs at home, read [Home Setup](#4-home-setup-explained).
- To see what is done and what is next, read [Progress So Far](#5-progress-so-far) and [Roadmap](#6-roadmap).
- If a word is unfamiliar, look in the [Glossary](#8-glossary).

---

## 2. Using Atlas

*Last edited 31 December 2026.*

This page shows you how to open Atlas on sample data, what every section means, and what to do when something looks wrong.

**In a practice copy you cannot break anything.** Atlas has no connection to a real computer, lamp, bank or AI service. In the Atlas installed on your desktop, these are real: your own records under **Apps**, such as a shift you log or remove, the open changes under **Development**, and any connection you switched on.

The pictures were taken on 30 December 2026 in a practice copy, so newer boxes may be missing from them, and some show screens that your installed Atlas hides.

- [Open Atlas](#open-atlas)
- [Words you will see everywhere](#words-you-will-see-everywhere)
- [The parts that are always on screen](#the-parts-that-are-always-on-screen)
- [The sections](#the-sections)
- [What only you can do](#what-only-you-can-do)
- [If something looks wrong](#if-something-looks-wrong)

### Open Atlas

Atlas is not on the internet. If it is already installed on your desktop, open its private address on the phone or the desktop, with Tailscale on, and press **Sign in with Face ID or Windows Hello**. The desktop has to be on and signed in to Windows. You can then skip to [the next part](#words-you-will-see-everywhere).

The steps below start a separate practice copy, which you open in a browser **on that same computer**. Do not start one while the installed Atlas runs, because both use the same address.

If your real apps run on the same computer, finish steps 1 and 2 of [HOME.md](../HOME.md) first. Step 2 makes a backup of them.

#### 1. Get ready

You need:

- A copy of the Atlas project folder on the computer.
- **Docker Desktop**, a free-to-download program that runs other programs in a sealed box. If you do not want Docker, use the [other way](#without-docker) below.
- A long random password, called the **owner token**. Ask your password manager for 40 or more letters and digits, without symbols. Atlas ignores an owner token shorter than 32 characters. Never put it in a file in the Atlas folder or in a chat.

#### 2. Start it

Open PowerShell, the Windows window for typed commands. Go to the Atlas folder with `cd` and its location, for example `cd C:\Atlas-check`. Then run these lines one at a time:

    $env:ATLAS_OWNER_TOKEN = Read-Host "Paste the owner token"
    docker compose up --build -d
    docker compose ps

The first line asks for your token and remembers it only in this window. The second builds and starts Atlas, which can take a few minutes the first time. The third should list `atlas` as running and, after about half a minute, `healthy`.

If you start Atlas later from a new window, run the first line again. Otherwise Atlas starts without an owner and your token is refused.

#### 3. Sign in

1. Open <http://127.0.0.1:8876>. That address always means "this computer".
2. Under **Sign in**, paste the token into **Sandbox credential**.
3. Press **Connect / refresh**. You should see "Signed in to Atlas".

<img src="images/atlas-sign-in.png" width="320" alt="The Atlas page before signing in. It has a tag saying Sandbox, Sample data, a Sandbox credential box, and the buttons Connect / refresh and Disconnect.">

The page forgets the token when you reload or close it, so you sign in again each time. With Face ID or Windows Hello that is one press. Atlas starts in dark or light to match your device. The button at the top right switches, and this browser remembers your choice. These pictures use dark.

Before you sign in there is also a small practice demo with **Overview**, **Task**, **Usage** and **Home** along the top. It needs no password and walks through one scripted task. **Reset demo** starts it over. It disappears once you sign in.

#### 4. Stop it

Press **Disconnect** in the page. Then, in PowerShell, run:

    docker compose down

Your sample history is kept for next time. Do not add `-v` to that command, because `-v` deletes the history.

#### Without Docker

You need Python 3.12, the language Atlas is written in. In PowerShell, starting in the Atlas project folder, which has another folder called `atlas` inside it:

    cd atlas
    py -3.12 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    $env:ATLAS_OWNER_TOKEN = Read-Host "Paste the owner token"
    .\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8876

The second and third lines are needed only once. Leave the window open while you use Atlas, and press Ctrl+C in it to stop. This way keeps its own separate history.

### Words you will see everywhere

| Word | What it means |
|---|---|
| **sample data** or **simulated** | Made up. Nothing real happened |
| **unknown** | Atlas has no reading it can trust. It is not zero, and it is not "fine" |
| **stale** or **last reading too old** | A reading did arrive, but too long ago to rely on. The limit is 2 minutes for the desktop and plug, and 5 minutes for the sample computer, scanner and home DNS |
| **Atlas cannot be reached** | The page lost contact with Atlas. This is what being offline looks like |
| **paused** | Held on purpose until the owner resumes it |
| **planned** | A shutdown announced in advance, so silence is not reported as a problem |
| **revision** | A counter that goes up with every change. It stops an old page from overwriting newer work |

### The parts that are always on screen

One section shows at a time. How you switch depends on the screen:

- **On a phone,** Today, Apps, Development and Agents sit along the bottom, and **More** opens the others.
- **In an app,** the app has the window, with one bar above it. From the left: the **Atlas menu** with all sections, the star back to Today, the app's name, which opens the list of the other apps, and on a computer the app's own tabs. On the right are search, the state of your computers, **Agents** and **Stop all work**. Press the state to read the lines behind it. On a phone the sections stay along the bottom instead of the menu.
- **Agents** in that bar shows who works on the app. On a wide screen they open beside the app, on a small one over it. What you typed in the app stays.
- **Back** and **Escape** close what is on top first: the search, a menu, then the agents. Then Back goes to the last place in Atlas, where you left it.
- **On a computer,** all of them are in a menu on the left. The small button beside the name folds the menu to its symbols, and Atlas remembers your choice in that browser. Press the name **Atlas** to go back to Today.
- **In between,** such as on a tablet, the menu on the left shows the symbols alone.

![Atlas on a wide desktop screen, with made-up data. The sections are in a menu on the left with Today selected. The top shows Status unknown and the Stop all work button. Below, Good evening with three counts and the Start review button, then four things that need attention.](images/atlas-desktop.png)

![Job Search on a wide screen with its agents beside it. The panel names the topic and shows Scout working, on what, what came last and what comes next.](images/atlas-app-agents.png)

**Search** at the top finds a section, a service, an app, a feature or an agent and takes you there. It never starts, stops or changes anything. Even "Go to Stop all work" only takes you to that button.

On a keyboard:

| Keys | What they do |
|---|---|
| Ctrl K, or / | Open search |
| Up, Down, Enter | Choose a result and go there |
| 1 to 9, then 0 | Open a section, in the order of the menu |
| S, A, X, L | In Job Search on the open pick: save, I applied, not interested, later |
| ? | Show the shortcuts, with a box to switch the single keys off |
| Esc | Close search |

**The status box** at the top has three forms:

| Text | Look | Meaning |
|---|---|---|
| All reporting and healthy | Green dot | Every machine that reports is up to date and has no problem, and the desktop card shows no problem or unknown reading |
| Needs attention | Red square and red outline | At least one confirmed problem, listed underneath |
| Status unknown | Amber ring and dashed outline | Atlas cannot say. Something has not reported, or a reading is too old |

On sample data the machines are one pretend computer and the pretend desktop. If the desktop's Windows, network or smart plug reading is unknown, the box says which. A smart plug that was never read does not count. A frozen desktop or a network that is down turns the box to "Needs attention".

**Stop all work** ends running work, refuses new work, cancels approvals and refuses every limited sign-in. You can still sign in and look. Status readings still arrive. The stop survives a restart of Atlas. Press **Resume work** when you are ready.

**Connect / refresh** loads everything again. The status box also checks by itself every 30 seconds, but most lists below change only when you refresh or press a button.

**Requests for approval** also appear here, with **Approve for 10 minutes** and **Deny**. You will see none on plain sample data, because only a second, limited sign-in can ask.

### The sections

This part describes a practice copy, which has all twelve.

**An installed Atlas shows only real things.** Practice screens and buttons are switched off there. **Today**, **Apps**, **Development**, **Agents**, **Status**, **Records** and **Settings** are always listed. **Services** appears once a service is listed, **Network** once a resolver has reported, **Home** once a radio receiver has, and **Usage** once a real AI has done a job. **GigCheck** appears in Apps once a shift is stored. A limited sign-in does not see Apps, Agents or Settings. To bring the practice parts back, set `ATLAS_PRACTICE` to `on`.

#### Today

<img src="images/atlas-today.png" width="320" alt="Today on a phone, with made-up data. Good evening, four things need a look, two agents work, no feature is blocked, and the first four rows of Needs attention.">

Atlas opens here. It says what needs you, who is working and how far development is.

- **The three counts** at the top say how many things need a look, how many agents work now and how many features are blocked. Press one to go to what it counts. The line above them says when Atlas was last read.
- **Needs attention** lists what waits for your decision, then follow-ups from Job Search that are due, then what failed. Press a row to go to the thing itself, where its buttons are. **Start review** opens the first one. Today itself decides nothing. In the installed Atlas there is no Work section, so a finished job is accepted or cancelled beside its agent, under **Open jobs**.
- **Development** shows each feature that is under way: its stage, what is missing next and how many of its agreed checks are proven. A feature counts as **blocked** when a check failed, when the reviewer asked for changes, or when it waits for a review or for you. Below it stand the open changes at GitHub.
- **Agents** says for each one whether it is working, waiting, idle or off, on what and since when. An agent counts as working only while Atlas holds a running job for it. **No answer** means that its time ran out without a word.
- **Coming up** has the next steps due within a week, and **Cash less cards** has the figure from Finance with the date of its records. Only your own sign-in sees these two.
- **Recent outcomes** lists what passed or failed last. **Proven** means that an independent review or your own acceptance stands behind it, not only a passed try.

What could not be read says so and is never counted as zero. When Atlas cannot be reached, no agent reads as working.

The moving drawing is only decoration and says nothing about activity. The button in its corner stops it. It also stands still when your device asks for less motion.

#### Status

This shows how the machines are doing.

**Is the backup recent?** In the installed Atlas, open **Status**. The desktop is listed with how full its disk is, whether Docker, Tailscale and Google Drive are running, and how old the last backup is. You see a problem there when the newest copy is over two days old, when the last backup failed, or when no restore has been tested for a month. It goes away once that is put right. **After a night off** there is nothing to do. The missed backup is made within about an hour of signing in, and Atlas waits a quarter of an hour before it mentions that it has heard nothing. To hear of a problem without opening Status, turn on alerts on your iPhone, below.

This needs the two tasks in [HOST.md](../HOST.md) sections 6 and 9 on the desktop.

<img src="images/atlas-status.png" width="320" alt="The Status section on a phone, showing Status unknown because Windows has no current reading, the section buttons along the bottom, and a sample computer with backup age 5 hours, restore test passed, disk 72 percent and temperature unknown.">

It starts empty. Press **Send sample readings** to add a pretend computer. The box still says "Status unknown" until the desktop has readings too. In **Home**, open **Practice: pretend to be the sensors** and press **Windows is running** and **Network is up** to add them. The desktop's readings count for two minutes and the pretend computer's for five. After that the box turns back to "Status unknown". That is correct, because nothing is sending new readings.

- **Backup age** is how old the newest copy is. Anything over 48 hours is flagged.
- **Restore test** says whether somebody has proved that a backup opens.
- **Notices** lists problems and recoveries. Each says whether it was sent to your phone. To turn that on, open Atlas from the iPhone's Home Screen and press **Turn on alerts** under **Settings**. [HOST.md section 10](../HOST.md#10-alerts-on-your-iphone) has the steps and says what Apple can see. If a service with an open problem disappears from the readings, that is not treated as a recovery. After a day it is marked **No longer checked**.
- **Host history** adds up the past days. An hour without a report counts as missing, not as fine.
- **Plan 8 hours off for sample-computer** tells Atlas to expect silence. **End planned shutdown of sample-computer** cancels that.

#### Services

In the installed Atlas, Services lists the jobs Atlas runs by itself once they are set up and live readings are on (`ATLAS_LIVE_STATUS=on`). Bank sync is not well after 13 hours without a good sync, job fetching after 25 hours without a run or when every source failed, the daily copy after 48 hours, and the pull request reader after an hour. After the computer was off, a job gets time to catch up. Retire one to stop hearing about it.

This is the list of your services, each with its own history. Your real apps are not on it yet. The program that checks them is ready, but nothing starts it on the desktop yet. [Its guide](../linux/SERVICES.md) has the details.

Press **Add sample services** to see five made-up ones. One is fine, one failed for two hours, one is stopped now, one went silent two days ago and one has never reported. After five minutes all of them read **unknown**, because nothing sends new readings. **Remove sample services** deletes only the made-up ones.

Each service is one row, grouped into Apps, House, Agents and Experiments, with trouble first in each group. Press a row to open it.

<img src="images/atlas-services.png" width="320" alt="The Services section on a phone. Finance is stopped and comes first, then GigCheck and Job Search running, each with a strip of bars for the last 24 hours.">

- **The strip** is the last 24 hours in half hours, oldest on the left. A taller bar means you opened it more, a hollow bar means the opens are not known, a red block at the top means it was down or unhealthy, and a thin line means nothing was reported.
- **7 days** is how it did this week.

Inside a row:

- **Now** is whether it runs. A reading older than five minutes reads **unknown**, with the last known state beside it. A stopped service says why, if that is known.
- **Up** is the share of checks that found it running. **Hours checked** says how much of the time anything was looking.
- **A stopped or unhealthy service** also shows in the status box and in the notices on Status. If readings stop coming, the silent services share one line. A service whose **Runs on** is the exact name of a machine stays quiet while that machine is off.
- **History of** a service shows what changed and each day, kept for a year.
- **Add or change a service** adds a name and an address to the list. It does not start anything.
- **Retire** takes a service off the list and keeps its history. **Bring back** undoes that.

#### Work

This is the list of tasks, and every attempt at each one. The first line says how many need you. Those come first, then what is still open, then the finished ones. Each task says why it stopped and what you can do. Of the finished ones only the newest are listed. **Show older closed tasks** below the list brings the next 50.

<img src="images/atlas-work.png" width="320" alt="The Work section on a phone. It says one task needs you. Below it a sample task waits for you, with why, when it was last tried, and the buttons Cancel task and Accept reviewed result.">

Try the whole cycle:

1. Press **Create sample task**. It is **not started**.
2. Press **Record sample failure**. It says **last try failed** and how many tries are left. The failure stays on record.
3. Press **Record sample pass**. It now **waits for you**.
4. Press **Accept reviewed result**. It is **accepted**.

Other buttons:

- **Create task that waits for the last one** makes a task that cannot start until the newest task is accepted. Cancelled tasks are skipped.
- **Cancel task** ends a task for good.
- **Pause heavy jobs** holds back large jobs, for example while you use the computer. **Allow heavy jobs** lets them run again.
- **Computer use** says how much Atlas may use the computer. Press **Switch to Gaming** before you play. Heavy jobs then wait until you change it back. Atlas does not notice a game by itself.
- **Turn the automatic hold on** is for later, when a sensor on the computer can say that a game runs. No such sensor exists yet. Leave it off for now. While it is on, all heavy jobs wait.
- **Switch on claude** and **Switch on codex** change a practice setting. They do not start a real AI service or spend money.
- **All attempts as data** and **Scripted worker** are for whoever is fixing Atlas. You can ignore them.

**Scheduled work** appears once there is some. A schedule adds a job when its time comes, and one that is late comes first. If the computer was off for a while, one job covers the latest time and the others count as missed. A backup marked on time has only finished. That does not prove it can be restored. Nothing starts schedules by itself yet.

While **Stop all work** is on, the buttons for making and running tasks are hidden.

#### Agents

This lists your AI agents by topic. For now they only run a pretend AI. Each run says **pretend AI** or **real AI**, and the two are never counted together. Agents work in a sandbox: a sealed container that cannot see your files, passwords or network and is thrown away after each step. The test runs on exactly the files that the job recorded, and the change you are shown lists every line of text it added or removed.

**By topic** gives every app a place, and Development and Recipes too. A topic without an agent reads **Not configured**. You choose the topic of an agent with **What it works on**, and one without a topic stands under **Unassigned**. Its name decides nothing. Each card says:

- what the agent does **now**, and for which feature
- the **last** thing that happened to its work, with the time
- what comes **next**
- what it is **stopped by**, and whether you, a reviewer, another job or only time can change that.

Search by agent, feature or task, or choose a state or a topic. Press a card for the rest: its jobs, its **Runs** with what they ran on, its limits, how it works and its messages. On a phone these open below the list, and **Back to the list** returns.

**Map of messages** shows who talks to whom:

<img src="images/atlas-agents.png" width="320" alt="The Agents section on a phone. Cole is at the top, Atlas at the bottom and four agents between them, two ready and two off. Lines show how many messages went between each pair.">

- **You** are at the top and **Atlas** is at the bottom. Atlas hands out the jobs.
- **ready** means the agent may start a job now, and names the AI company it would use. **waiting** means it is on but may not start yet. **off** means you switched it off.
- **A dashed outline** is an experiment. It only uses capacity that is left over.

Press an **agent**, on the map or in the list, to see why it may or may not work, what its job is, which company it uses, and which one it moves to if the first is full, paused or switched off. **Switch off** and **Switch on** are there too.

**Add or change an agent**, below the list, makes a new one or changes its name, topic, job, company, second choice, group and share of the week. A new agent is off until you switch it on. To move an agent to another AI company, press it, press **Change**, pick the company and press **Save agent**. Its history stays. If you pick its second choice, the two swap places.

**Give an agent a job**, below the list, writes one job for one agent. Say what should be done and how soon, and press **Give this job**. You can also press an agent and then **Give ... a job**. The agent with the ID **checker** checks the results, so do not give that one a job. A checked result waits for you. The agent reads your text, and so does anyone who may see Atlas's tasks, so Atlas refuses text that looks like a password or key. **Details** has room for a longer description. **Project** and **Its test** are for work on a real project later, so leave both empty for now. The pretend AI only repeats the text and does the same sample work. **Open jobs**, in an agent's own box, shows what is not finished yet, with the jobs that need you first. Accept or cancel them in **Work**.

**Write how an agent works**, below the list, makes an agent your own. Write in plain words how it should work, choose how much effort it takes and, if you like, which model, then press **Save version**. Atlas keeps every version and never changes one. To correct a version, press **New from** beside it and save a new one.

A new version is not used right away. Press the agent, then **Try version 1**, and give it a job as a trial. When the job passed and the checker approved it, **Use version 1** appears. The agent works by it from its next job on. You can press **Use version** on an earlier one that was tried at any time (**Show older versions** lists them all), or **Go back to the fixed words**. Only a pretend AI reads your words for now.

The **checker** can follow your words too. It cannot check its own work, so its new version is tried another way. Press **Ask version 1 for a second opinion**. The new version reads a result that was checked already, and you see its answer beside the real one. The second opinion changes nothing. When it has answered, **Use version** appears.

Press a **line**, or the number on it, to read the messages between those two, newest first. A result goes to the checker. The checker asks for changes or approves, and an approved result comes to you. Agents never talk to each other directly. Atlas works these messages out from the records it keeps of each job.

**Messages from** chooses the last 7 days, 30 days or year. New messages appear by themselves every 30 seconds.

**Advisors** are for a few hard questions a week. **Fable** is one of Claude's models, and **Astra** stands for a ChatGPT model you choose. Both are off. Under **Ask an advisor** write one question and, if you like, what you would do. No note, record or file of yours goes with it, and you can read exactly what was sent. The answer is advice, and nothing acts on it. **Astra** would use your ChatGPT plan, so it needs the sign-in under **Chat** and asks for your agreement when you switch it on. Questions to Fable wait for now, because no real Claude works for Atlas yet. Neither has answered a real question so far.

#### Development

**Atlas's own version** comes first. It says which version runs here and what is newer on GitHub. **Pull from main** installs the newest one: a backup and a trial on a copy come first, Atlas is away for about half a minute, and the version before comes back if the new one does not work. A small program on the desktop does this. A version that changes your data, Atlas's settings or a program on the computer always waits for your press, and the page names which. If the program is missing the page says so. [HOST.md section 13](../HOST.md#13-stay-on-the-newest-main) has the details.

**Open changes** come next. A change is a proposed edit to a project's code that waits on GitHub, also called a pull request. This list shows them for the public projects you choose, up to the newest 100 of each. A small program asks GitHub every ten minutes once it is switched on, by [HOST.md](../HOST.md#8-show-your-real-pull-requests). Until then, open **Choose the projects** and press **Add sample changes** to try the page.

The changes are sorted by what they need:

- **Checks failed** needs a repair.
- **Ready for your decision** passed every check that GitHub requires, and comes from your own GitHub account. Assistants use that account too, so Atlas cannot say who wrote it. Checks can be run again later, so a pass counts for at most two hours after it was read. Press the change to see when that was.
- **Waiting** has checks that are still running, missing or unknown. A change from **someone else** also stays here, even when its checks passed.
- **Drafts** are not finished.

**Unknown** means that Atlas cannot tell right now, never that all is well. The line at the top says when GitHub was last asked. If GitHub cannot be reached, or the list is older than 30 minutes, the page says so. Press a change to see each check, open it at GitHub, or go to the Atlas task it belongs to. You cannot merge anything here.

**Features** shows whether a new piece of software is really finished: what was agreed, what was tested, and what still blocks it.

Each feature says, before you open it, its stage, how many of its agreed checks are proven, who works on it, what changed last, what blocks it and who acts next. Open it to see **How it hangs together**: the agreed plan, each job, the checks, the independent review, your decision and the deployment. On a wide screen this is also a drawing, and pressing a box opens it in the list. Each stage says who did it, how many tries it took, what came out, the evidence, what it was made from and where it goes next.

- **What went back** keeps every failed try and check, also after the correction.
- **Made from an outdated result** means that something it rests on was opened again. When a job behind the current commit is opened or tried again, the proof and approvals for that commit no longer count until a new commit is recorded, or the job passes again with the same one.
- **Deployment** stays **unknown** until somebody has recorded evidence. Accepting a feature does not install it.
- **Everything recorded** holds the agreement, the decisions, the use of tokens and the whole history.

In a practice copy, **Add a made-up feature to follow** adds a recipe filter that you can take from a failed check to your own decision, one press at a time.

![The same feature on a wide screen, as a drawing. The agreed plan leads to four jobs, then to the checks, the independent review, the owner's decision and the deployment. A dotted line goes from the failed check back to the job.](images/atlas-chain.png)

<img src="images/atlas-features.png" width="320" alt="The made-up feature Add recipe filters on a phone. Two of three criteria are proven and one failed. A list says who must act on each of five blockers, and How it hangs together lists the plan, four jobs and the checks with their state.">

Press **Add the JOB-02 sample**, then press its title to open it. Read the **Next** line first. **What blocks completion** then names each missing item and whose turn it is:

- **implementer** is whoever builds it.
- **reviewer** is somebody else, who checks it.
- **owner** is you.

A **commit** is one saved version of the code. If the code changes after a check or a review, the old result says **out of date** and must be done again.

**Accept this commit** appears only when your decision is the last thing missing. **Mark complete** comes after that. The sample stays blocked because its checks and review are missing. **Reject this commit** is available earlier. Accepting here does not install anything.

**Lines of code** shows how large the project is over time, by date, with day totals and which model wrote how much. With the reader that fills **Open changes** running and Atlas's own project on its list, it follows GitHub within about ten minutes of a merge and says when it last checked. Without it, the count is from the last update of Atlas. If an update could not count, it shows the recorded figures and says so. **Where the lines go**, under the chart, shares the code and the documentation out between tests, Atlas itself, each app and the setup tools, and shows how each grew.

#### Usage

This shows how much AI help was used and what it cost.

Most values say **unknown** until you type them in. Two forms let you do that:

- **Add a reading** records a subscription's cost and how much allowance is left.
- **Add usage from a real session** records one piece of work. Leave a box empty if you do not know the answer. Do not type 0.

**Fuel gauge** keeps agents from using up your week. It is off until you press **Switch on the gauge for** a company. Then:

- **The gauge lets agents start**, or **holds agents back**, is what it decides now, with the reason. Other switches can still stop them. A reading older than an hour does not count, and then agents wait.
- **Kept for you** is the part of the week agents cannot touch. It gets smaller as the reset comes closer, so little is wasted. **What is kept for you on** a company changes the amounts.
- **Forecast** and **At this week's pace** estimate whether the week lasts. They say "not measured yet" until there are enough readings.

The figures come from the readings you type in, so for now this is practice. A small program can send them every 20 minutes instead. It asks Claude's and ChatGPT's own programs what is left, which uses none of the allowance. It is not set up yet and waits for your yes: [HOST.md section 14](../HOST.md#14-read-the-ai-allowance-by-itself).

**This month, side by side** compares the two assistants. Its "API equivalent" is only an estimate, not money spent.

#### Apps

This has a page each for **Job Search**, **GigCheck**, **Finance**, **Burble** and **Income experiments**. What you see depends on how you signed in:

- **With your own sign-in** you see your own records, kept in Atlas. Until some are brought over, the pages say that there are none yet.
- **With a limited sign-in** the pages show made-up examples, marked as sample data. Your records never reach it.

**Job Search** has four tabs. Today and Applied come once it holds postings:

- **Today** picks at most five jobs worth deciding about, and lists what to do next: late steps, open offers, today's steps and applications that went quiet. The ring beside a job is its rating of 100, green when it was found today. On a computer the open pick stands beside the list. On a phone press a pick to open it, and **All picks** to go back. The line above says when Atlas last looked for jobs.
- **The open pick** shows its pay beside your lowest, the years it asks beside yours, the skills it names, and the reasons for and against. Press **Save**, **I applied**, **Not interested** or **Later**, and the next one follows. **Undo** shows at the top right after. Afterwards you find it when you open the job. **I applied** also notes a follow-up for a week later, which then stands under **What to do next**. Atlas sends nothing: you apply on the employer's own site. Fixed rules read the posting and can miss what it asks, so read it before you apply.
- **Applied** has a line for each application over the last four weeks, with each stage and its day. After seven days without news or a next step it is called quiet. Press one to change it. Beside them stands what gets answers.
- **All jobs** is the list of every posting. Weak matches are hidden there until you press **Show ... weak matches too**. A search looks through all of them.
- **Settings** has everything you can change about Job Search: **Your limits**, **Drive to each town**, **Local jobs**, **Employers**, **Hidden employers**, **Searches**, **Fetching**, **Answers for applying**, **Drafting** and the **Product Owner**. What you type stays when you look at another part, until you save it or sign out.

Your answers teach the picks. For 90 days after **Pay too low**, jobs that pay no more than that one are left out. **Too senior for me** leaves out jobs marked senior, a refused place leaves out that place, and three times **Not the kind of work I want** leaves out that kind. Today says how many were left out and why, and Undo brings them back.

**Your limits**, under Settings, holds what the picks must keep to: your lowest pay and the pay you hope for, how far you drive, the years a job may ask, words that leave a title out, and the titles you look for. While you change something, the box with **Save** says how many of the jobs worth a look would stay and what leaves the others out. Nothing counts until you press **Save**, and **Undo** right after brings the earlier limits back. The picks follow at once. New postings are judged by your limits from the next fetch. A job that does not state its pay, years or drive is never left out for it, and everything left out is still under **All jobs**.

**Employers**, under Settings, lists the employers whose jobs Atlas reads and how the last fetch went at each. To add one, find it by name: **Get the list** fetches a public list of about 36,000 employers once, and after that you type a part of the name and pick. Or paste the link of its jobs page and press **Look it up**. Atlas says how many jobs it lists there, and you check the name before you add it. **Pause** stops reading an employer and keeps it in the list. Under **Searches** stand the words that LinkedIn, Indeed and Himalayas are asked: press one to take it away, or add your own. **Undo** brings back the last change. Changes count from the next fetch. Whether Atlas fetches at all, and whether it asks LinkedIn and Indeed, is still switched on the PC.

**Drive to each town**, under Settings, holds the minutes you drive to each town, one way. Atlas asks no map, so you type them. Towns that open jobs name and your list lacks stand at the top: press one and type its minutes. A change counts from the next fetch, for the jobs Atlas found before too. A job that the older app brought keeps the drive that app gave it.

**Hidden employers**, under Settings, lists the employers whose jobs are never picked, with how many jobs each hides now. **Show again** takes one off the list, and **Undo** puts it back. You can also hide one by typing its name.

**Local jobs** are jobs near home that would bring in money soon but are not your own kind of work. Atlas keeps them on a list of their own: choose **Local jobs** under status in All jobs. They have their own lowest hourly pay and longest drive, which you set under Settings, **Local jobs**, with the kinds of work and their titles. A kind can be switched off, and with every kind off Atlas looks for none. A change counts from the next fetch. Among the day's picks they stand last, and only those within **Your limits** get there: one that is known to pay less than your lowest pay is on the local list only.

To apply, press **Get ready to apply** on a job. The page says which of your resumes is closest and why, and what the posting asks for that only another resume says. Atlas knows only the words of each resume, not the resume itself. Beside it are your answers to the usual questions, each with a **Copy** button. Fill them in once in Settings, under **Answers for applying**, or here under **Change answers and wording**. Then open the original and send it yourself. **I sent it** marks the job as applied, notes the resume and sets a follow-up a week later. Atlas also keeps the posting as it read that day, because employers take them down. When a follow-up is due, the same page has a note ready to copy, in your own wording.

**Drafts** for an application are built and switched off. Nothing goes to Claude yet, and only a pretend AI has written one. This is how they work. Under Settings, **Drafting**, you paste the text of your resumes and anything else that is true about you, and read what is sent before you say yes. Your name and contact details are taken out first. A saved answer is used only if you tick **Drafts may use this answer**. Then, on the page to apply from, you paste the form's questions and press **Ask for a draft**. You get changes to your resume, answers and a cover letter. Questions about pay, permission to work or you as a person are not sent: Atlas puts your saved answer there, or leaves them to you. A part that says something your own lines do not is marked, and it can be copied once you changed it or said that it is true. The check compares words and can miss things, so read every part. Atlas never fills in a form and never sends an application.

Found a job yourself? **Add a job**, on Today and under All jobs, takes it in. Paste its link. For a job at Greenhouse, Lever or Ashby, **Read the link** fills in the rest while fetching is switched on. For any other site, type the title and the employer, and paste what the posting says. **Save this job** saves it, rates it and opens the page to apply from. A job that Atlas holds already is opened and not added twice.

When an employer answers, open your application and press **Add an interview**. Give the day and, if you know it, the time. Atlas moves the stage and your next step, and Today shows it. **Get ready** lists what the posting names, whether the resume you sent says it and which of your own stories to tell. Fill in your stories once under **Change stories and questions**. After the interview a thank-you note is ready to copy.

Got an offer? **Add an offer** shows it beside your lowest pay, what goes out of your accounts each month, and your other offers. What reaches your account is a rough figure: you set the share of your pay that is left after tax, and it starts at 75%. **I accepted** makes the first day your next step. Atlas sends nothing and decides nothing.

**What gets answers**, beside your applications on Applied, adds up your applications: which were answered, by where the job came from, the resume you sent, how soon you applied and the kind of work. Until you have sent 15 it calls these hints. It also shows why you said no most often, with a way to your limits, and what good jobs ask for that your resumes do not say. A no counts as an answer. It changes nothing by itself.

**Where your search is going** stands above it once you have set up the Product Owner. Once a week it suggests which kinds of jobs, search words or skills to try or drop, with the numbers behind each. A number that Atlas did not count is marked. It is off, has a yes of its own under **Product Owner**, and changes nothing: each suggestion only leads to the setting you would change.

A job that closed and is listed again is picked again, unless you decided about it before. It says **listed again** and when it was first found. A closed posting leads to where the job is listed now.

**All jobs** shows a copy of the postings from your older app. The copy is as new as the last time it was brought over, which can be every day, so a posting may be gone by now. **About this list**, at its end, says how old the copy is. Once you have switched it on, Atlas can also fetch new postings itself from company boards and four remote boards, every 12 hours or when you press **Fetch now** in Settings, under **Fetching**. Atlas rates them the way your older app does without AI, and each says **rated by Atlas**. Choose **Best rating first** to see them by rating, and open one for the reasons for and against. If nothing is rated, the New postings card there says why. Your older app is still the one that looks on LinkedIn and Indeed, until you switch that on in Atlas. While Atlas fetches, the list starts with the newest found. Otherwise it starts with the best rating, and you can choose either order.

**Compared with your older app.** While Atlas fetches, Settings shows a card under **Fetching**. It counts the postings both apps found, those only Atlas found and those only the older app found, with the reason for each, and you can open any of them. A posting on a job board that Atlas could not read is counted apart, not as missed. Give it three days before judging.

**To find a posting,** search looks in title, employer and place, and a filter shows one status, such as Applied. Press a posting to read its text, the reasons for and against, and what you decided.

To decide about a posting:

- **Save** and **Applied** beside a posting take one press. **Undo** appears above the list right after.
- **Not interested** opens the posting and asks why. Pick any reasons, or none to only hide it. **Not this company** hides every posting of that employer. **Show this employer again** brings them back.
- Press a posting, then **Change status, next step or notes**, for everything else: any stage, the next step and its day, the resume you sent, and a note. A note is added below the earlier ones.
- **Undo the last change** goes back one step at a time. **Changes made in Atlas** lists every step.

What you decide here stays in Atlas. Your older app does not learn of it, so use one of the two for deciding. A newer copy from the older app never replaces what you changed here. If both changed, the posting shows what each one says and Atlas keeps yours. Undo your changes there to take the older app's.

**When a posting is gone from the older app.** The older app closed it or no longer wants it, and Atlas stops offering it. Nothing is deleted, and one you decided about stays where it is. To see the others, choose **Left the older app's copy** under **Your status**. They come back by themselves if a later copy or a fetch has them again. If a copy lacks unusually many, Atlas says so and keeps them all in the list.

**GigCheck** has four parts:

- **Offer** says whether an offer meets your hourly goal, how much time it is worth, and the least pay to ask. Use it only while parked.
- **Shifts** logs what you earned. A removed shift can be put back. GigCheck is set aside for now. If you log shifts again, log them in your older app too until step 7 of [HOME.md](../HOME.md) has passed. One that is only in Atlas is lost if Atlas is lost. **Compare a shift with its forecast**, below the list, shows the difference and saves nothing.
- **Plan** shows which weekdays, times and platforms earned the most per hour.
- **Settings** holds your weekly goal, hourly goal and driving cost per mile.

What is left of your weekly goal always comes first.

<img src="images/atlas-apps-gigcheck.png" width="320" alt="The GigCheck page in the Apps section with made-up shifts. The weekly goal comes first, then the parts Offer, Shifts, Plan and Settings, with the offer form filled in and answered.">

**Finance** starts with what is left to spend per day, the run rate, which is what a month costs and brings in, and what each day cost. Touch a bar to read that day. Below it each month shows what came in, what went out and what you kept. If you have a loan, you see when it is paid off and what a larger payment would change. **Subscriptions and repeating charges** shows what they cost a month, which went up and which are worth a look because they are easy to forget. **Not a repeating charge** leaves one out. It also shows what you own and owe, each account with the date of its balance, this month's and last month's spending, how long the cash lasts, bills, budget, what needs attention, and every transaction with a search. **Not known** means that the records do not say. It does not mean zero. You can change categories, limits, commitments, bills, income and account types, and **Undo** takes back the newest change. If you connect your banks through SimpleFIN Bridge under **Settings**, Atlas reads them every 6 hours, and **Sync now** reads them now. If one bank stops answering, the others go on. When it answers again, Atlas gets the weeks it missed, up to 89 days back. If that is not enough, the bank card names the account and the days that may be missing. A purchase that seems to be here already, such as from an import, is not added twice. The card lists each one for 30 days, so you can check.

**Burble** shows only with your own sign-in. It lists your drop zones with a word, a score and the reasons, and starts with the ones that need a look. Weather comes only where you switched it on. Without it they all say **Not known**. **Open load board** opens a drop zone's live board at Burble in a new tab. Under **Settings** you can change your home position, distance, wishes and single drop zones. It is weather arithmetic and not a safety decision.

**Income experiments** (Apps, then **Income experiments**). A place to try ways of earning on paper first. It has three parts, and **Settings**.

- **Experiments** lists every one with how far it is and what Atlas says: keep going, stop or promising. Press **New experiment** to write your own. Save it unfinished if you like, and it says what is missing. **Start** begins it. Then press **Add a record** each time you know a result. One that needs your time and two that do not can run at once. Changing what decides the answer starts a new round, and the page says so first. **End** asks for a sentence about what came of it, and keeps everything.
- **Retail arbitrage** is the first test, described next.
- **Surplus auctions** collects goods the government sells off, in the states you type under **Settings**, with a highest bid and words to skip. It is off until you type a free key. The page links to the sign-up at api.data.gov, and the key goes into Atlas, never into a chat. Atlas never bids. The last bid it saw is not a final price.

**Retail arbitrage** (Apps, then **Income experiments**). Set your usual costs once, under **Settings**. In a shop, press **Check an item**, type the item and its price, press **See what it sold for**, then type a low sold price with shipping and how many sold in 14 days. **Save item** gives the answer and why. If the phone reloads Atlas while you look, the item is in the list as not finished: press **Change**. The first 20 finished items count, also ones you take out. At the top is the verdict: keep going, stop or promising. Nothing is bought, and only you decide to buy anything.

[Your Apps](#3-your-apps) explains each one.

#### Home

This is a practice version of controlling a light and the desktop's power. Every button is simulated.

<img src="images/atlas-home.png" width="320" alt="The Home section on a phone. The pretend desktop is running. A list shows Restart, Shut down and Sleep as allowed, each with its button, and Start as blocked because the desktop already answers.">

**Desktop power** lists each action as **allowed** or **blocked**. An allowed one has its button. A blocked one says why. To try them, open **Practice: pretend to be the sensors** and press **Windows is running** ("the desktop is on"). Readings expire after two minutes, and then the actions are blocked again.

- **Off, wait, on** is a careful power cycle after a confirmed shutdown.
- **Stop waiting** appears while an action runs, and gives up on one that never confirmed.
- **Emergency: frozen desktop** holds the forced power cut. It needs a confirmed freeze and a plug that reads as on.

The one real item is **Open Chrome Remote Desktop**, an ordinary link to Google's website. **Radio scanner** is empty, because no receiver is connected.

#### Network

This is meant to show home DNS, the service that turns website names into addresses, and the adverts blocked by Pi-hole. It says "No resolver has reported", because nothing is connected yet.

**NextDNS**, the outside service chosen instead of a Pi-hole for now, can show its counts here too: lookups and blocked names in the last 24 hours, this month's lookups beside the free 300,000, and one line a day. It waits for your yes.

Once a Pi-hole is connected, each day gets a line: how often home DNS answered, how many names were looked up and how many were blocked. Five weeks are kept. Each line covers the 24 hours before that day's last reading, so do not add the days up. Only you see these figures, when you connect with the owner token. Anyone else you give access to Atlas sees whether home DNS answers, whether blocking is on, when it last reported, and the practice pause and lists, but none of these figures.

You can practise **Pause blocking for 5 minutes**, **Turn blocking back on**, and adding a website to the allow or block list. Atlas writes down what you asked and sends it nowhere.

#### Records

This is the paper trail.

- **View recent events (owner)** lists the latest actions.
- **View denied requests (owner)** lists what was refused.
- **Project index** and **Shared notes** hold short notes. The index appears only once it has an entry.

#### Settings

Atlas's own settings. You see this section only with your own sign-in.

- **Each app** opens the settings of that app. There, **Atlas settings** brings you back here.
- **Look** has the colors, and a box to switch the single keys off.
- **Alerts on this phone** is where you turn alerts on, on the iPhone.
- **List identities** shows every limited sign-in. **Revoke** followed by a name cancels one at once. You will see none until one is made.
- **Add a limited sign-in** makes one. Give it a name, tick only what it needs and press **Create sign-in**. Its token is shown once, so copy it into your password manager, then press **Hide it**.
- **Devices that can sign in** appears only when passkeys are switched on. It lists each phone or computer that signs in with Face ID or Windows Hello. **Make a code for another device** gives a short code that works once, for ten minutes. **Remove** locks a lost device out at once. [HOST.md](../HOST.md) says how to switch this on.
- **Set beside what it changes** leads to the few things you set elsewhere, such as automatic updates under **Development**.

An app keeps its own settings under its last tab, **Settings**. For Finance that is the bank connection, and what your limits, commitments, income and travel are now, with **Change** beside each. For Income experiments it is your usual costs and what auctions to look for.

#### Chat

This section appears only for you, and only once the chat is switched on. [HOST.md](../HOST.md) says how. On a phone it is behind **More**.

- **Continue with ChatGPT** signs in with your own plan. Do it on the computer that runs Atlas.
- Pick a model, write, and press **Send**. With a keyboard, Enter sends and Shift with Enter starts a new line.
- The whole conversation goes to the AI you pick. The chat has no tools, so it cannot open files or start work.
- **Stop** ends an answer and keeps what was written. You may close the page meanwhile: Atlas goes on writing.
- An answer that was not finished says why. **Try again** asks once more. Atlas never does that by itself.
- When ChatGPT says that the allowance is used up, Atlas pauses it, for your agents too. Press **Resume ChatGPT** when it is back. Atlas cannot see how much is left.
- Claude is shown as off. It waits for Anthropic to confirm that a private app may use the plan.

### What only you can do

These need the owner token:

- Stop and resume all work.
- Approve or deny a request.
- Accept a finished task or feature.
- Switch an AI provider or an advisor on, or resume one that was paused.
- Ask for a newer version of Atlas, once that is set up.
- Create or cancel a limited sign-in, under **Settings**.
- Shut down the desktop, put it to sleep or use the emergency power cut. Today these are pretend.

### If something looks wrong

<img src="images/atlas-unreachable.png" width="320" alt="A box with a dashed outline and an amber ring saying Status unknown. Atlas cannot be reached, so nothing here is current. Atlas did not answer. The Stop all work button is below it.">

| What you see | What it means | What to do |
|---|---|---|
| The browser cannot open the page | Atlas is not running, or you are on another device | Run `docker compose ps` on the computer that runs it. Start it again if needed |
| Unknown or revoked identity | The token is wrong or too short, or Atlas was started without it | Paste it again. If that fails, stop Atlas and repeat [step 2](#2-start-it) |
| Bearer authentication required | The token box was empty | Paste the token, then press **Connect / refresh** |
| Status unknown, "No host has reported yet" | Normal on a fresh start | Press **Send sample readings** |
| Status unknown, "No current reading from sample-computer" | The sample is over five minutes old | Press **Send sample readings** again |
| Status unknown, "No current desktop reading for Windows, network" | The pretend desktop has no reading, or it is over two minutes old | In **Home**, open **Practice: pretend to be the sensors** and press **Windows is running** and **Network is up** |
| A bar saying "this may be old", or "Atlas cannot be reached" | Atlas stopped, or the connection dropped. The page keeps your place and what you typed | Do not trust the figures until it is gone. Start Atlas if it stopped, then press **Refresh** on the bar |
| "Atlas was updated after this page was opened" on a bar | A newer version of Atlas runs now | Press **Load the new page** |
| "Work has changed since" on a bar | Tasks changed somewhere else after this page loaded | Press **Refresh** on the bar |
| "That went through. Only the page could not be refreshed" | Your action was done | Do not repeat it. Press **Refresh** on the bar |
| "Stale" or "Refresh first" in a message | Something changed after this page loaded | Press **Connect / refresh**, look again, then repeat the action |
| Work is stopped by the owner | **Stop all work** is on | Press **Resume work** when you are ready |
| Another website may not send this | Atlas refuses changes that another site tries to make in your name | Open Atlas from its own address and try again |
| Database busy. Retry shortly. | Two things happened at once | Wait a few seconds and try again |
| "Atlas did not answer. Check the connection and try again" | It is not certain that your action arrived | Press the same button again without reloading. For most buttons Atlas counts it once |
| Docker says port 8876 is in use | Something else already uses that address, perhaps another Atlas | Stop here and ask for help. Do not close programs you do not recognise |

If you are stuck, take a screenshot without the token in it and show it to an assistant. [How To Contribute](#7-how-to-contribute-without-coding) explains how to report a problem.

---

## 3. Your apps

*Last edited 31 December 2026.*

This page tells you what each part of Atlas is for, what it can do today, and how to try it safely. You do not need to know how to code.

**What you can try on this page uses made-up data.** In the Atlas on your desktop, Job Search, GigCheck and Finance can also keep your own records, copied from the older apps. Only your own sign-in shows them. Atlas connects to your bank only if you switch that on, and to nothing in your home. Words you do not know are in the [glossary](#8-glossary).

### Before you try anything

Your own records for Job Search, GigCheck and Finance are inside Atlas, in the **Apps** section. See [Using Atlas](#2-using-atlas). The steps below let you try each part on its own.

Work in a practice copy, because some commands create or replace files:

1. On the main page of the repository on GitHub, choose **Code**, then **Download ZIP**. Unzip it. This folder is yours to break.
2. Some parts are a page you open by double-clicking the file. Those need nothing else.
3. The other parts need Python, a free program that runs the code. Install version 3.12 or newer from python.org.
4. To run a command, open the folder named in that section in File Explorer. Click the address bar, type `powershell` and press Enter. Paste the command into the window that opens.

Results are printed as plain text, often with curly brackets. That is normal.

### Job Search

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

You can search and read all postings, ratings and decisions copied from your older app, change a decision and undo it. A newer copy from the older app can be brought over every day without losing what you changed. Once you switch it on, Atlas also fetches new postings itself every 12 hours, from company job boards, more employers' own hiring sites and remote job boards. It keeps or drops and rates each one by the older app's rules, without AI. While it fetches, new postings stand first in the list of all jobs, and a card compares what Atlas found with what your older app found, with the reason for each difference. Give it three days before judging. [Using Atlas](#apps) has the steps.

**LinkedIn and Indeed.** Atlas can search these by words too, but this is off, and it has not been tried on the real sites yet. Both sites forbid automated reading. Atlas asks slowly, about once a day and without your sign-in, and stops for a day when a site refuses. The part that reads them is written by others, so it is locked in a place of its own. It cannot see your records or sign-ins, or reach anything but the one site it reads. Until you switch it on, your older app is the one that looks there.

**Not yet.** It does not send applications or alert you about a follow-up. It only lists it. What you decide in Atlas does not go back to the older app. The follow-up split has been built, and your decision on that demonstration is still open.

### GigCheck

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

### Finance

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

### Finance and GigCheck bridge

**What it is for.** Carrying finished shifts from GigCheck to Finance without counting any twice.

**What it can do today.** It reads a GigCheck export, checks every sum again, and stores each shift once. If a shift has changed since the last import, it refuses the whole file and changes nothing. It keeps shifts apart from bank deposits, so the same money is not counted as income twice.

**Try it.** In the `bridge` folder:

    python -c "import sqlite3, bridge; c=sqlite3.connect(':memory:'); bridge.setup(c); print(bridge.import_csv(c,open('sample-GigCheck-shifts.csv').read())); print(bridge.summarize(c))"

The first line should say 4 shifts were added. The next one shows `spendableCents` as 9271, which is $92.71.

**Not yet.** There is no button for bringing in your own export, and it does not match shifts to bank deposits. GigCheck and Finance also set tax money aside in different ways. For the same $100 shift, GigCheck shows $59.00 to spend and the Finance demo shows $63.20. That is known and is not a sum gone wrong. You will need to choose one rule before real use.

### Media

**What it is for.** Bringing in video files you own safely, playing one by its exact title, and working out what cancelled subscriptions save.

**What it can do today.** It holds a new file in a separate folder, called quarantine, until it is complete, is the kind of file it claims to be, and has passed a virus scan. It never replaces a file already in the library. Playing uses a pretend player.

**Try it.** In the `media` folder:

    python -c "import media; print(media.play(media.SamplePlayer(['Sample Film']),'Sample Film'))"

It should say the pretend screen is awake and playing Sample Film. Change the last `Sample Film` to another title and it refuses.

**Not yet.** No TV or media server is connected, and there is no page for adding files. Jellyfin, the program planned for real playback, has a settings file but has never been started. It would play only while the desktop is on. A real import also needs a virus scanner installed.

### Radio

**What it is for.** Reading public weather alerts from a radio receiver. It only listens.

**What it can do today.** It decodes the short digital message at the start of a weather alert from a sound file. Atlas has a page for these alerts and never keeps the sound.

**Try it.** The project has no sound file, so the first command makes one. In the `sdr` folder:

    python -c "import sdr; sdr.write_wav('sample.wav', sdr.encode(['ZCZC-WXR-RWT-000000+0015-3621200-SAMPLE  -']))"
    python sdr.py sample.wav

It should print the message, with `"copies": 3` and `"minutes": 15`. This is a made-up weekly test, not an alert.

**Not yet.** No receiver is connected and it has never heard a real broadcast. **Never use it as your warning system.** No alert on the page does not mean there is no danger.

### Home and voice scenes

**What it is for.** Setting lights to suit a moment, such as evening, movie or goodnight, and later asking for it by voice.

**What it can do today.** Nine scenes exist for pretend lights in five rooms. Atlas understands a small set of typed phrases that stand in for speech, but only in its tests. There is no box for them on the page. The **Home** section in Atlas has pretend light and desktop buttons.

**Try it.** In the `home` folder:

    python validate.py

It runs nine checks on the scenes and should end with `OK`. It shows no picture of the lights.

**Not yet.** No lamp, TV, speaker or microphone is connected. The scenes have never run in Home Assistant, the free home control program they are written for.

### Monitoring

**What it is for.** Seeing whether your computers and backups are well, and never showing an old reading as if it were new.

**What it can do today.** The demo page shows made-up computers, power and weather. A second tool, `watch.py`, is meant to run on another computer and notice if Atlas goes silent. It says so after three failed checks in a row.

**Try it.** Open `dashboard.html` in the `monitoring` folder. Change **Scenario** from Mixed state to Known outage and see how the cards change.

**Not yet.** The page never refreshes and watches nothing real. `watch.py` is not scheduled on any computer, and it cannot send you a message. It would need a second computer, because Atlas runs on the desktop. A third tool, `checkin.py`, lets a free outside service email you when Atlas goes silent. It is made for Linux. The desktop has one of its own: see [When the desktop is off](#when-the-desktop-is-off).

### Pi-hole home DNS

**What it is for.** Blocking many adverts for every device at home. DNS is the internet's address book, and Pi-hole is a free program that refuses to look up known advert addresses.

**What it can do today.** The settings file and an install guide are ready, and the settings have started a real Pi-hole once, in a throwaway test in the cloud. Atlas's **Network** section can display Pi-hole readings and practise changes, but it sends nothing to a Pi-hole.

**Try it.** There is no practice version. Read [the guide](../network/PIHOLE.md), and do not run its commands to experiment. They need a computer that is always on.

**Not for now.** It has never run at home. If the computer running it stops, devices that rely on it alone lose the internet. Your desktop is sometimes off, so it is not the right place. This waits until there is a reason to have a computer that is always on.

**Instead: NextDNS.** An outside service that does the same job without a computer at home. It sees which names your devices look up. A small program is ready to show its counts in Atlas, and it waits for your yes. [HOST.md section 12](../HOST.md#12-show-what-nextdns-blocked) has the steps.

### Income experiments

**What it is for.** Finding out which ways of earning are worth your time, on paper, before any money is spent.

**What it can do today.** Under **Apps**, then **Income experiments**, you write experiments, add results and get one of three answers: keep going, stop or promising. Retail arbitrage is the first: you look items up one at a time, and 20 finished items decide it. Surplus auctions collects what the government sells off in the states you choose, once you type a free key. It has not read the real list yet. Nothing here buys, bids, posts or uses AI. [Using Atlas](#apps) has the steps.

### Burble

**What it is for.** Scoring the weather at a drop zone for skydiving.

**What it can do today.** It gives the same scores and No-Go limits as your older app, on made-up weather. When weather is missing or old it says Not known. **It is weather arithmetic, not a safety decision.**

**In Atlas.** Under **Apps**, then **Burble**, your drop zones stand in one list, with a word, a score and the reasons, and you can change your settings. Weather comes only where you switched it on. Without it every drop zone says Not known.

**Load boards.** Under **Load boards** stand the drop zones you marked **Always list it**. **Open load board** opens Burble's own live page in a new tab. The same link is in each drop zone when you open its row. Some drop zones don't show their board to the public.

**Try it.** In the `burble` folder, with Node, a free program that runs this kind of code:

    node test.js

**Not yet.** Your drop zone list has to be brought over from the older app first. You can bring your settings with it or type them in on the page. The load boards are not shown inside Atlas, because Burble's terms don't let another program copy them without written consent.

### Parked projects

**What they are for.** Pilot Dashboard, Verbal Dashboard and a GPS device are older ideas on hold. The [parked notes](../parked/README.md) say what is known.

**What it can do today.** Only one small file check exists, for the GPS idea.

**Try it.** In the `parked` folder:

    python archive_fixture.py

It should report 3 rows, 1 of them invalid on purpose.

**Not yet.** None of the three can be used from here. Work restarts only if you decide so.

### Your older programs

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

**Atlas does not replace any of them yet.** Keep using them. Do not delete, move or copy over them because something here has the same name. [Home setup](#4-home-setup-explained) explains how each is saved and checked first.

---

## 4. Home setup, explained

*Last edited 31 December 2026.*

This page explains how Atlas runs at home, why the steps come in that order, and where to be careful.

**Do not install from this page.** [HOME.md](../HOME.md) is the only instruction list to follow. This page explains and HOME.md instructs. If the two ever differ, HOME.md is right.

Atlas runs on your Windows desktop. The times below are estimates. What has been done on your own computer, step by step, is in your private notes.

### The idea in one minute

Atlas lives on the Windows desktop, next to your older apps, in a sealed box of its own. Your phone reaches it through Tailscale, a private network for your own devices. A copy of its history is saved every night. Your older apps stay where they are until Atlas has a proven replacement and you choose to switch.

The desktop is also your gaming computer, and it is sometimes off. Three things follow:

- **Games come first.** Atlas has a small limit on memory and processor, and heavy work waits when you switch Atlas to Gaming before you play.
- **When the desktop is off, Atlas is off.** Your phone then cannot reach it. That is expected and does no harm.
- **Nothing essential depends on it.** Light switches, the TV remote and the home's internet work without it.

Atlas is not tied to this computer. If you ever want it somewhere else, a backup brings it back on another Windows or Linux computer. [Moving to another computer](../HOME.md#moving-to-another-computer) says how that is kept possible. Nothing like it is planned.

### When the desktop is off

A night off does no harm, and most things catch up after you sign in to Windows again:

- **Atlas** starts with Docker.
- **Bank and job updates**, if you switched them on, run about a minute after the start when one was missed.
- **The backup** that was missed is made within about an hour of the computer and Docker being ready, once the desktop has the hourly task from [HOST.md section 6](../HOST.md#6-installed-on-the-desktop). Open **Status** to see how old the newest copy is.
- **Your phone** cannot reach Atlas while the desktop is off.

**An email when it is off by accident.** Atlas cannot tell you that its own computer is off. A free outside service, Healthchecks.io, can. It is ready but not switched on: it needs a free account that only you can make, and one Windows task. [HOST.md section 11](../HOST.md#11-an-email-when-this-computer-is-off) has the steps. If the desktop goes silent between 8:00 and 20:00, the email comes about 20 minutes later. If it goes silent later than that, the service waits until the next day, so that a night off sends nothing.

### Getting a newer version

A small program on your desktop brings what is merged on GitHub, once all of GitHub's tests have passed. While automatic updates are switched on, it does so by itself when nobody uses Atlas. You can also press **Pull from main** on the Development page, which is where the switch is.

1. A backup is made just before, and the new version is tried on a copy of your data.
2. Atlas is away for about half a minute. Your records stay as they are.
3. If the new version does not work, the version before comes back.

A version that changes your data, Atlas's settings or a program on the computer never comes by itself. The page names which of the three it is and waits for your press.

Going back means the older version together with that backup, so anything recorded since is lost. It also signs out your devices and the limited sign-ins.

The steps by hand and the switch are in [HOST.md section 13](../HOST.md#13-stay-on-the-newest-main).

### Bring back one app

If the records of one app are damaged, that app alone can go back to a backup. The other apps keep everything, and you stay signed in. It had not been tried on Windows on 30 December 2026.

1. In `C:\Atlas\atlas`: `docker compose down`, never with `-v`.
2. In `C:\Atlas`: `python install/restore_app.py D:\AtlasBackup finance --dry-run` says how many rows would go and come. It changes nothing. The other names are `job-search`, `gigcheck`, `burble`, `resale` and `income`.
3. In `C:\Atlas`: the same without `--dry-run` does it. It takes the newest copy. For an older one add `--copy` and the name of the file.
4. Back in `C:\Atlas\atlas`: `docker compose up -d --wait`. In `C:\Atlas` the same words would start another, empty Atlas. Then reload pages that were open.

Before it changes anything it keeps a copy of everything in `D:\AtlasBackup\before-one-app`, and it says how to go back with it. These copies, and the replaced database inside Docker, are never removed by themselves. If the backup folder goes to Google Drive, they go there too.

**Finance afterwards.** The bank sync asks again from the newest bank row in the copy, with a week to spare, but at most 89 days back. From a copy older than about 11 weeks some transactions can be missing. What you changed yourself since the copy, such as categories and bills, is gone.

**Job Search afterwards.** What you decided in Atlas since the copy is gone. The next copy from the older app adds the postings and decisions that are missing. Where it differs from what came back, all of it is refused unless it runs with `--update`.

### The nine steps

A **hard gate** is a step you must finish before going past it. There are three: steps 2, 4 and 7.

| Step | What it achieves | Time | Hard gate? |
|---|---|---|---|
| [1. Clean checkout and plan](../HOME.md#1-clean-checkout-and-plan) | A command that only reads tells you what to fix first on the desktop | 30 minutes | No |
| [2. Save what exists](../HOME.md#2-save-what-exists-and-prove-it-comes-back--hard-gate) | Every existing app has a copy that has been opened and counted | One to several hours | **Yes** |
| [3. Docker rehearsal](../HOME.md#3-docker-rehearsal-with-sample-data) | Atlas runs on the desktop with sample data | 45 minutes | No |
| [4. Private access and recovery](../HOME.md#4-private-access-and-recovery--hard-gate) | Your phone reaches Atlas and strangers cannot | 45 minutes | **Yes** |
| [5. Install Atlas to stay](../HOME.md#5-install-atlas-to-stay) | Atlas starts by itself and is copied every night | 45 minutes | No |
| [6. Try sleep, restart and sign-in](../HOME.md#6-try-sleep-restart-and-sign-in) | You know what happens when the desktop sleeps or restarts | 30 minutes | No |
| [7. Three backup checks](../HOME.md#7-three-backup-checks-before-atlas-replaces-an-app--hard-gate) | You have proved you can get your data back, even without this computer | 90 minutes, after a few good days | **Yes** |
| [8. Move one app](../HOME.md#8-move-one-app--optional) | One real app runs inside Atlas. Optional | Depends on the app | No |
| [9. Observe for 48 hours](../HOME.md#9-observe-for-48-hours-then-the-physical-checks) | Atlas and your games get along | 2 days, a few minutes at a time | No |

### What each step means

**Step 1. Look before touching.** You download a fresh copy of Atlas and run the [first command](../HOME.md#first-command). It changes nothing. It names one thing to fix, and you run it again until it says ready. *What can go wrong:* Git, the program that downloads the copy, may be missing. GitHub may ask you to sign in. If the plan reports an unhealthy disk, stop and ask. Do not try to repair it.

**Step 2. Save what you have.** A backup you have never opened is only a hope. Here each app is backed up, restored to a separate folder and compared with the original. *What can go wrong:* the counts differ, or a password is missing. The old app keeps running, so you lose nothing by stopping.

**Step 3. Rehearse.** Docker is a program that runs software in its own sealed box. You start Atlas in one, with made-up data. Install Tailscale on the desktop and phone first, because this step asks for the desktop's Tailscale name. *What can go wrong:* the build fails, or another program already uses the same door into the computer, called a port. Shut the rehearsal down and try later.

**Step 4. Open the private door.** You check four things with the phone on mobile data. The same task shows on both devices, changes travel both ways, a cancelled sign-in is refused, and everything survives a restart of Atlas. *What can go wrong:* a device outside your private network can open the page. Then switch access off at once.

**Step 5. Let it stay.** The rehearsal is replaced by a lasting copy with its own storage, a private address that stays after a restart, and a nightly copy on a second disk. It starts with made-up data. *What can go wrong:* another app stops working. Then stop Atlas and look first.

**Step 6. Sleep and restart.** You lock the desktop, let it sleep, wake it and restart Windows, and see each time whether Atlas comes back. It starts after you sign in to Windows, not before. *What can go wrong:* Docker does not start. Open it from the Start menu.

**Step 7. Prove the backups.** You restore a copy and compare it. You restore again using only the copy kept outside the computer, as if the desktop were gone. That copy is best encrypted. One in Google Drive without encryption can be read by anyone who gets into that account. A program that sends an encrypted one is ready but not set up, because it needs a password that only you keep: [HOST.md section 7](../HOST.md#an-encrypted-copy-in-google-drive). Then you confirm that a backup fails loudly when its destination is missing. *What can go wrong:* any of the three fails. Then your older apps stay in use. Until this step passes, Atlas may hold a copy of their records, but never the only one. Until then keep the older app up to date too. What you change or fetch only in Atlas, such as changes in Finance, decisions in Job Search and postings Atlas found, can be lost with it.

**Step 8. Move one app, if you want.** One app, one day, with an assistant helping. The old one is stopped and kept untouched. *What can go wrong:* the copy does not match, or both apps write at once. If you go back later, you have to copy new entries to the old app by hand.

**Step 9. Live with it.** For 48 hours you use the desktop, the phone and your games as usual. *What can go wrong:* games stutter more than before, or memory runs short. Afterwards you try lights, TV and the other devices one at a time.

### What cannot be undone

- **Losing a backup password.** Nobody can open an encrypted backup without it. Save it in your password manager when it is made, before relying on any backup.
- **Upgrading Atlas without a backup.** An older version cannot read data that a newer one has opened. Going back means restoring the backup, and later entries are lost.
- **Deleting an old app.** No step here does that. It needs your separate yes, after its replacement is proven.

Everything else has a "Go back" line in HOME.md.

### Three rules that keep you safe

1. When a step says stop, stop. Waiting costs nothing.
2. Never let the old and new copy of an app run at the same time.
3. Type passwords and access tokens only into the device or your password manager. Never paste them into a chat or GitHub.

### Extra lines, whenever you like

HOME.md also has three lines outside the steps. [Line A](../HOME.md#a-can-each-assistant-pick-up-the-thread) checks whether ChatGPT and Claude can pick up where you left off. [Line B](../HOME.md#b-see-the-job-search-demo) asks you to accept or reject the Job Search demonstration. [Line C](../HOME.md#c-ai-providers--optional-off) is about letting AI programs work through Atlas. It is optional, switched off, and comes last.

Ready to go on? Open your private notes, find the first step without a result, and do that one in [HOME.md](../HOME.md).

---

## 5. Progress so far

*Last edited 31 December 2026.*

This page tells you what has been built, how well it has been checked, and what has not been proven.

### The short version

- **Built:** Atlas and its companion parts exist and work together on made-up data.
- **Checked:** the automatic tests pass. That includes the tests that open Atlas in a real web browser.
- **At home:** Atlas runs on your Windows desktop, since 31 December 2026 with everything built in the night before. You have signed in from your phone with Face ID.
- **New versions:** your desktop now gets them from GitHub, by itself while you are not using Atlas, or when you press the button. One that changes your data, its settings or a program on the computer waits for your press.
- **Your records:** Finance, Job Search, GigCheck and Burble have pages that can show your own records, once a copy is brought over.
- **Live data:** Finance can update itself from the bank, and Job Search can fetch new postings, once you switch each on.
- **Not done:** none of the older apps is replaced, no lamp is connected, and no AI works in Atlas by itself. Claude did one trial job, started by hand.
- **Waiting for you:** see [what is waiting for you](#what-is-waiting-for-you).

### Four different kinds of "done"

A change can be further along in one way than another, so these pages keep them apart.

| Stage | What it means | Where Atlas is |
|---|---|---|
| Built and tested | The code exists and passes its tests on made-up data | **Yes** |
| Merged | It is part of the main version on GitHub | **Yes** |
| Accepted | You looked at it and said yes | **Not recorded for any feature** |
| Live | It runs at home with real data and has been seen working there | **In part.** Finance, Job Search and the list of open changes have been seen working with real data. No older app is replaced, and some checks are still open |

### What was built, in order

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

#### In the public repository, on 30 December 2026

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

#### Built in the night to 31 December 2026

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
| 73, 75, 76, 80, 87, 89, 97 and 104 | Things that are ready and stay off until you say yes: [the list](#ready-and-off-until-you-say-yes) |

#### On 31 December 2026

This came with the second update of that day.

| Pull requests | What they add |
|---|---|
| 128 and 133 | Where Atlas looks for jobs: employers and search words changed on the page, and employers picked by name from a public list |
| 134 and 139 | A failed bank update says what went wrong. Atlas waits longer for a slow answer and asks again when the bank service is not ready |
| 135 | You can count hotels and flights as spending |
| 137 | Employers on Workday are read more slowly, each about once a day |
| 132 | A Product Owner for Job Search, an agent that proposes improvements and never decides. It is off |
| 136 | The program for LinkedIn and Indeed runs in a sealed container of its own. It is off |
| 129 and 138 | Fixes in the small program that updates Atlas, one of them for a false alarm at your first press |
| 131 | Small faults found by the second security check, among them one in how old backups are thinned out |

What is merged later arrives by itself, or waits for your press. The first of it is 140: Atlas finds jobs near home by itself, outside your own kind of work, and keeps them on a list of their own.

The numbers that are missing in these tables were guides, plans and small fixes.

### How well it has been checked

**On your desktop and phone.** Since 29 December Atlas has run on your Windows desktop. Your phone opened it privately, a cancelled sign-in was refused, and Face ID and Windows Hello both worked. Your older apps kept running.

**Automatic tests.** GitHub's computers run every test on each change, with made-up data, and nothing is merged until all pass. About 50 groups open Atlas in a real web browser. One more opens every page at iPhone size in the engine that Safari uses. That is close to an iPhone, but it is not one. None of the browser tests has run on Windows or a phone.

**On GitHub.** GitHub repeats the tests on every pull request, including the ones that open Atlas in a web browser. It also builds the sealed box that Atlas runs in and starts it with the desktop's own settings.

**The updates of 31 December.** Both were practised first on a computer in the cloud, with the desktop's own settings and made-up records, and going back worked there too. An assistant installed the first one. The second was the first that you started yourself with the button. The checks before and after showed the same records and the same money totals each time.

**A practice move.** On 29 December Atlas was installed on a simulated Linux computer from start to finish, and a backup was restored there. It shows that Atlas can move to another computer if you ever want that.

**A second opinion.** ChatGPT reviewed pull requests 21 to 29 and found three real problems, which Claude fixed. Separate Claude sessions then rechecked those fixes and other changes that had not been reviewed, and found more problems. One was that some private Google links could still get into the shared development records, so every Google address is now refused there.

**The gap that remains.** Since then a second Claude session reads every large or risky change before it is merged. It finds real faults, but it is the same AI model that wrote the change, so that is not an independent review. ChatGPT's last look, on 30 December, was at the older private copy. A review of today's code by another AI is still open.

### What nobody knows yet

These cannot be answered from the cloud. They need your devices.

- Whether Atlas ever slows down your games.
- How well the new app pages suit you on your own phone, and with your own records.
- Whether the things that are ready and off work with the real services, such as LinkedIn, Google Drive or your AI accounts.
- Whether real lights, a TV or a radio receiver work with it.

What has been tried on your own computer is written in your private notes, with dates.

For the full list, item by item, see [ROADMAP-STATUS.md](../ROADMAP-STATUS.md).

---

## 6. Roadmap

*Last edited 31 December 2026.*

This page shows where Atlas is going, in what order, and what is waiting for you.

### Where it is heading

One private page that you open on your phone or computer, which takes over from your older apps one at a time. The five goals, and what "finished" means, are in [GOALS.md](../GOALS.md).

The limits you set stay in place: no extra spending without your yes, existing apps and data stay safe, and essential home controls do not depend on AI.

### What is waiting for you

None of these is urgent.

| What | Why it matters | Time |
|---|---|---|
| Set your monthly limit on the Budget card in Finance | "Left per day" stays empty without it | 1 minute |
| Use Job Search and Finance in Atlas for a normal week, and say what is missing | It decides whether they can take over from the older apps | A few minutes a day |
| Turn on alerts on your iPhone, if you have not yet: [HOST.md section 10](../HOST.md#10-alerts-on-your-iphone) | Atlas can then tell you when a backup, the bank or the job search stops | 5 minutes |
| Shut the desktop down for one night, when it suits you | It shows that everything missed catches up by itself | None of yours |
| Finish what is still open in steps 6, 7 and 9 of [HOME.md](../HOME.md). An assistant can guide you | No older app is replaced before step 7 has passed | About two hours, in parts |
| Answer the open rule questions, under [Waiting on a decision](../ROADMAP-STATUS.md#waiting-on-a-decision) | Each keeps its current behaviour until you say | A few minutes |

### Ready, and off until you say yes

Each of these is built and does nothing yet. You can take them one at a time, or leave them.

| What | What it gives you | What it needs from you |
|---|---|---|
| [An email when the desktop is off](../HOST.md#11-an-email-when-this-computer-is-off) | You hear of it by day after about 20 minutes. A night off stays quiet | A free account at Healthchecks.io |
| [An encrypted copy in Google Drive](../HOST.md#an-encrypted-copy-in-google-drive) | A copy that nobody can read who gets into your Google account. The one there now is not encrypted and stays until you say otherwise | A new password that only you keep, and a Google connection of your own |
| [AI allowance read by itself](../HOST.md#14-read-the-ai-allowance-by-itself) | The fuel gauge knows how much of your week is left, without typing | Your yes. It reads four figures and no sign-in file |
| [NextDNS counts](../HOST.md#12-show-what-nextdns-blocked) | Lookups and blocked names on the Network page | Your yes and a key |
| [LinkedIn and Indeed](../HOST.md#new-job-postings) | The two sites that only your older Job Search app reads today | Your yes to switch it on as a trial, as a step of its own |
| [Surplus auctions](#apps) | A second income experiment to look at | A free key, typed into its page |

The chat with ChatGPT, the two advisors and real AI agents are off too. Each needs a sign-in and your own written yes.

### Optional, whenever you like

- See the first Job Search demonstration and say yes or no: [HOME.md, line B](../HOME.md#b-see-the-job-search-demo).
- Test whether each assistant can pick up the work: [HOME.md, line A](../HOME.md#a-can-each-assistant-pick-up-the-thread).
- Have the browser checks run on your computer. They pass on Linux but have never run on Windows.
- Ask ChatGPT for a second opinion. The assistant that wrote a fix should not be the only one to check it. A request to copy:

> Review the main branch of the GitHub repository colejalexander-rgb/atlas-public. Claude wrote nearly all of it, and so far only Claude has checked the newest parts. Start with what could lose or leak data: install/desktop_backup.py, install/offsite_backup.py, install/updater.py and atlas/bank_merge.py. Also confirm that the three problems you found earlier stay fixed: the backup drive check, private Google links, and an old approval coming back. Tell me in plain words what is wrong, if anything, and what you could not test. Do not change or merge anything.

### The order

There are seven milestones. Each is done only when you can see the result yourself. No dates are promised.

| Milestone | On 31 December 2026 |
|---|---|
| 1. **Safe to rely on.** You can get everything back, even without this computer | Built and on your desktop. A night off, sleep and wake are still to be tried |
| 2. **Useful every day.** You use Job Search and Finance in Atlas instead of the older apps | Built and on your desktop. One normal week decides |
| 3. **Tells you when something breaks**, on your phone | Alerts are on your desktop, and you turn them on from the iPhone. The email for a desktop that is off is ready and not set up |
| 4. **Older apps retired**, one at a time, Job Search first | Not started. It follows milestone 2 |
| 5. **Agents do real work**, inside limits you set | One trial job ran, started by hand. The first two agents are built and work with the pretend AI only |
| 6. **Home and network.** One lamp, and ad blocking | Nothing is connected. NextDNS is chosen for ad blocking |
| 7. **An income experiment** with a clear answer, on paper first | The page is built. No real item has been looked up |

[The roadmap](../ROADMAP-STATUS.md#what-is-next) has the current work, and [its milestone table](../ROADMAP-STATUS.md#milestones) says when each is done. What has been proved on your own desktop is in your private notes.

### Decisions that can wait

Each has a safe default, so doing nothing is fine. The full table is in [HOME.md](../HOME.md#decisions).

| Decision | If you do nothing |
|---|---|
| Which app moves first. The plan says Job Search | None moves |
| How GigCheck and Finance should set money aside for tax. They differ today | Both stay as they are, on sample data only |
| Whether to buy anything, such as a plug or a lamp | Nothing is bought |
| Whether to let a real AI service work through Atlas | It stays off |

### Where this comes from

The technical status is in [ROADMAP-STATUS.md](../ROADMAP-STATUS.md). Use the GitHub project brief for current decisions. Older wording is kept in [docs/history](../docs/history/ROADMAP-2026-12-28.md).

---

## 7. How to contribute without coding

*Last edited 31 December 2026.*

This page shows how to turn an idea or a problem into a finished change, what your part is, and how to stay safe on GitHub.

Your most useful contributions are clear descriptions, honest reactions to demonstrations, and decisions. Assistants such as Claude and ChatGPT write the code.

### Describe an idea or a bug

Copy this into a chat with an assistant and fill it in. Short answers are fine. "I don't know" is a useful answer too.

    What I want or what went wrong:
    Why it matters to me:
    Where I see it (app and page):
    What happens today:
    What should happen instead:
    One example with made-up details, and the exact answer I expect:
    What this should NOT do or change:
    How I will know it is done:

For a bug, add what you clicked, the date and time, and a screenshot without private details.

The example with an exact answer matters most. It leaves no room for guessing.

#### A worked example

This is how the Job Search follow-up feature could have been asked for:

> **What I want:** See which follow-ups are late and which are due today.
> **Why it matters:** One combined list makes me open every job to check.
> **Where I see it:** Atlas, Apps, Job Search.
> **What happens today:** Everything due is in one list.
> **What should happen instead:** Two groups, Overdue and Due today.
> **One example:** Today is 28 December. Three jobs have follow-ups on the 27th, 28th and 29th. I expect one overdue, one due today, and the third in neither group.
> **What this should not do:** Send messages, set reminders or use real applications.
> **How I will know it is done:** The page shows those two groups, and no job is in both.

An assistant turned the agreed idea into a [spec](../process/specs/JOB-02.md), a written agreement about what will be built. Read its "Outcome" and "Exclusions" parts to see how close they are to plain words.

### What happens to your idea

A small fix is lighter: the assistant makes it, tests it and describes it in a few lines. A large or risky change takes all of these steps. [The rule](../DEVELOPMENT.md#small-changes-and-large-ones) says which is which.

1. **Agree.** The assistant writes the spec with numbered checks, before any code. You read the outcome and say yes, no or change this.
2. **Build.** The assistant works on a [branch](#8-glossary), a separate copy of the project, so the main version is untouched. Then it runs the automatic tests.
3. **Review.** A different assistant compares the result with the spec. The one that built it should not be its only judge.
4. **Accept.** You look at the demonstration and decide.
5. **Merge.** The change joins the main version on GitHub. You can do it, and you let Claude do it once every check passes. Large or risky changes also need a second review first.
6. **Hand off.** The assistant writes down what was done, what is unproven and what comes next.

The full rules are in [DEVELOPMENT.md](../DEVELOPMENT.md) and [AGENTS.md](../AGENTS.md). Most are habits that people must keep. GitHub does not enforce them, so it will let you merge something nobody reviewed.

| You decide | Assistants do |
|---|---|
| What is worth building, and what is not | Ask questions and write the spec |
| Whether a demonstration is accepted | Build, test and fix |
| Any merge you want to keep for yourself | Review each other's work. Claude also merges once every check passes |
| Anything on a real device or account | Explain steps and read results you paste |
| Any spending, and any use of real data | Report what is unproven |

### Read a pull request

A pull request is a proposed change waiting for your yes. On GitHub, open the **Pull requests** tab and choose one.

- **Conversation** has the summary and comments. Start here.
- **Commits** lists the saved steps.
- **Files changed** shows the edits. Green lines were added and red lines were removed.

Before merging, check:

- [ ] I understand the outcome in one sentence. If not, ask for a plainer summary.
- [ ] The change does what I asked, and lists what it left out.
- [ ] The tests are reported as passing on the newest commit, and skipped tests are explained. GitHub runs them itself, including the ones that open Atlas in a web browser.
- [ ] Someone other than the builder reviewed it, or it says plainly that nobody has.
- [ ] I have seen the demonstration, if there is something to see.
- [ ] "Files changed" has no passwords or personal details, and no files that seem unrelated.
- [ ] GitHub reports no conflicts, and older pull requests it depends on are merged first.

Not sure? Leave it open. Waiting does no harm.

**To merge,** click the small arrow beside the green button and choose **Create a merge commit**. Then click the button and confirm. Never choose squash or rebase. They rewrite the saved steps, and Atlas looks up each agreed spec by its original step.

Merging changes the code on GitHub, and it can reach the Atlas on your desktop within minutes. While automatic updates are on, your desktop installs it by itself when nobody uses Atlas, after a backup. Otherwise it waits for you to press **Pull from main**. A version that changes your data, Atlas's settings or a program on the computer always waits for that press.

### Edit one of these documents yourself

You can fix words in the `Human Read-Me` folder directly:

1. Open the file on github.com and click the **pencil** at the top right of the text.
2. Make your edit. Use **Preview** to see the result.
3. Click **Commit changes** and write a few words about what you changed.
4. Choose **Create a new branch** and start a pull request. Do not commit directly to `main`.
5. Click **Propose changes**, then **Create pull request**. Read it once more, and merge it as above.

Edit the numbered pages, not the two `Complete-Guide` files. Those are built from the pages, and GitHub's checks fail until they are built again. Ask an assistant to do that before you merge your edit.

For files outside this folder, ask an assistant. Some are checked word for word, and some have copies that must match.

### Prompts to copy

**Start a session.** The assistant needs access to Atlas on GitHub and, for personal context only, your private memory repository.

> Resume Atlas. In the GitHub repository, read README.md, AGENTS.md, DEVELOPMENT.md and process/MEMORY.md, and follow the start steps in MEMORY.md. If you cannot open something, tell me which one. Do not guess. Before changing anything, tell me in plain words what is finished, what is waiting for me, and the one next step you suggest, with sources and dates. Then wait for my answer.

**Ask for a change.**

> Here is my filled-in idea. Ask me what is unclear. Write a short spec with numbered checks and what is left out, and show me the outcome before you write code. Work on a new branch, use sample data only, run the tests and open a pull request. Do not merge it.

**Ask for a review, in the other assistant.**

> Review this pull request against its spec. You did not write it. Compare the whole change, rerun the key checks, and list problems by check number. Say what you could not check. Do not change or merge anything.

**End a session.**

> We are stopping. Push finished work to its branch and do not merge. Follow the closing steps in process/MEMORY.md and write a new dated handoff with the tested commit, what is proven, what is not, and one next action. Then tell me in five plain sentences what changed and what I need to decide.

### Never put these in GitHub

GitHub keeps every past version. Deleting a file later does not remove it from the history, and private does not mean safe.

- Passwords, access tokens, recovery keys, or any file named `.env`
- Real bank statements, pay details or tax papers
- Exports from your real apps, or copies of their databases
- Résumés, addresses, account numbers and health details
- Screenshots that show any of these

The same goes for descriptions and comments. Use invented names and amounts.

### When something goes wrong

- **You merged something bad.** Open that pull request and click **Revert**. GitHub prepares a new pull request that undoes it. Merge that one. This brings back code, not data.
- **A password or token got into GitHub.** Change or cancel it first, straight away. Then ask an assistant to clean up.
- **GitHub reports a conflict.** Two changes touched the same lines. Ask an assistant to resolve it on the branch.
- **Something looks wrong in Atlas.** Press **Stop all work**. It stops new work. Note the time and what you saw.
- **An assistant claims something you doubt.** Ask, "Show me the evidence, and say whether it was sample data or real."
- **A step at home fails.** Use the "Stop if" and "Go back" lines for that step in [HOME.md](../HOME.md).

If you are lost, do nothing new. Paste the message you see into a chat, without private details, and ask what it means.

---

## 8. Glossary

*Last edited 31 December 2026.*

This page explains the words you will meet in Atlas, in alphabetical order. Look a word up here instead of guessing. On github.com, press Ctrl and F to search the page.

### A

**Acceptance check.** One specific test that says whether a feature does what was agreed. It has an example, an expected answer and a way to verify it.

**Accepted.** You have looked at a finished change and said yes. It does not mean the change was merged or is running at home.

**Advisor.** An AI that answers a hard question a few times a week. Its answer is advice, and nothing acts on it. Both of Atlas's advisors are off.

**Allowance.** How much an AI plan lets you use before it makes you wait. Claude and ChatGPT count it by the week and by five hours.

**API.** The set of requests a program answers, so that other programs can use it. Atlas's own page gets everything it shows through Atlas's API.

**Assistant.** Claude or ChatGPT, helping you write, review or explain. An **agent** is something else: a helper inside Atlas with one job, listed on the Agents page. Some older documents mix the two.

**Atlas.** The whole project, its GitHub repository and the private web page that shows apps, work and home status in one place.

**Attempt.** One try at a task in Atlas. Failed tries are kept in the history.

**Audit.** A careful check of finished work against what was agreed. In Atlas, the audit history is the list of what was done and by whom.

### B

**Backup.** A second copy of data, kept somewhere else. It only counts once you have restored it successfully.

**Baseline.** The version of the project that a change is compared with, usually the one holding the agreed spec.

**Branch.** A separate line of work in the project. Changes on a branch do not affect `main` until they are merged.

**Bridge.** The Atlas part that carries finished shifts from GigCheck to Finance without counting any twice.

**Brief.** The Atlas Project Brief, a GitHub Markdown file with the project's reviewed decisions. Only one chosen writer updates it.

**Browser check.** An automatic test that opens Atlas in a real web browser and clicks through it.

### C

**CI.** Short for continuous integration: tests that GitHub runs by itself on each change. It runs for Atlas since 28 December 2026, and since 29 December it also runs the tests that open a web browser.

**Clone.** To download a repository with its whole history, using Git. A ZIP download has the files without the history.

**Commit.** One saved step in the project's history, with a short note about what changed. Each has its own long ID made of letters and numbers.

**Compose.** A part of Docker that starts one or more containers from a settings file, so nobody has to remember the details.

**Conflict.** Two changes touched the same lines, so someone must choose which to keep.

**Container.** A sealed box in which a program runs with everything it needs, apart from the rest of the computer.

**Credential.** Anything that proves who you are to a computer, such as a password, token or key. Never put one in GitHub.

**CSV.** A simple file for tables, with commas between the columns. Excel can open it.

### D

**Database.** An organized file where a program keeps its records. Atlas has one, called atlas.db.

**Deploy.** To put a version of software where people really use it. Atlas is on your desktop, but it does not replace any older app yet.

**Desktop.** In this project, your main Windows computer, not the background of its screen.

**Deviation.** A difference between what was agreed and what was built. It must be written down, and you decide whether to accept it.

**DHCP.** The way a router hands out addresses to devices. A DHCP reservation gives one device the same address every time.

**Disk encryption.** Scrambling a disk so it cannot be read without a password. It also stops a computer from restarting by itself, so it is a choice.

**DNS.** The internet's address book. It turns a name such as example.com into the number that computers use.

**Docker.** The free program that builds and runs containers. The version for Windows is called Docker Desktop.

### E

**Endpoint.** One address inside an API that answers one kind of request.

**Exit code.** A number a command leaves behind when it finishes. Zero usually means it worked.

### F

**Funnel.** A Tailscale feature that opens a page to the whole internet. Atlas must never use it.

### G

**Gate.** A check that must pass before you go on. The `verify.py` test groups are gates too. A hard gate in [HOME.md](../HOME.md) must never be skipped.

**Git.** The program that keeps the history of a project's files.

**GitHub.** The website that stores the Atlas repository and shows its pull requests.

### H

**Handoff.** A short dated note that lets the next assistant or session carry on. It gives the evidence, the limits and one next step.

**Hash or checksum.** A short fingerprint worked out from a file. If two copies have the same fingerprint, they are the same.

**Home Assistant.** A free program for controlling lights and other home devices. Atlas has practice scenes for it, but it has never been started here.

**HTTPS.** The protected way to load a web page, shown by a padlock or a similar sign in the browser.

### I

**Identity.** A named sign-in for one person, device or program in Atlas. Each has its own token and can be cancelled alone.

**Image.** In Docker, the ready-made package a container starts from.

**Independent review.** A check of the work by someone other than the one who made it.

**Issue.** A page on GitHub that describes a wanted change or a problem. It holds a discussion, not code.

### J

**Jellyfin.** A free program that plays your own films on a TV. It would run on the desktop and has never been started here.

### L

**Lease.** A worker's time-limited right to do one task. If the worker stops responding, the lease runs out and the task can be tried again.

**Ledger.** A running list of money movements. Atlas also uses the word for its list of tasks and attempts.

**Linux.** A free operating system, the job Windows does on your desktop. Atlas can run on it too, which keeps a move possible.

**Live.** Running for real, with real devices or data. Atlas runs on your desktop and can keep your own records there, but it controls no real device and replaces no app yet. Compare "simulated".

**Loopback.** An address, 127.0.0.1, that a computer uses to talk to itself. Other devices cannot reach a page that is only on loopback.

### M

**main.** The official version of the project on GitHub. Changes reach it when you merge a pull request.

**Merge.** To add the changes from a branch to `main`. In Atlas, always choose "Create a merge commit".

**Migration.** Moving an app and its data from one computer to another, then proving that nothing was lost.

**Monorepo.** One repository that holds several related programs. Atlas is one.

### N

**NextDNS.** An outside service that blocks known advert addresses, chosen instead of a Pi-hole for now. It sees which names your devices look up. Atlas can show its counts, once that is set up.

### O

**Owner.** You. In Atlas, the owner's sign-in can approve, accept and stop work.

### P

**Package.** In Atlas, a folder that holds one app or tool, such as `jobs`. In Python, a ready-made piece of code by someone else.

**Passkey.** A way to sign in with Face ID or Windows Hello instead of a password. The secret stays on your devices.

**Pi-hole.** A free program that blocks known advert addresses for every device in the house. It has not been installed, because it needs a computer that is always on.

**Pinned version.** An exact version number written down on purpose, so that a rebuild gives the same result. Atlas pins its packages.

**Port.** A numbered door into a computer. Atlas uses port 8876. Two programs cannot use the same one.

**Portable.** Able to move to another computer. Atlas keeps its history in one file and its addresses in settings, so a backup can bring it back elsewhere.

**Portal.** The web page where you see everything in one place. Here, that is Atlas.

**PowerShell.** The Windows program where you type or paste commands.

**Prompt.** What you write to an assistant.

**Provider.** A company whose AI could do work through Atlas. Claude did one trial job on 30 December 2026, started by hand with your yes. Nothing else has run, and everything is switched off.

**Pull request.** A proposed change on GitHub, waiting for review and your decision. Often shortened to PR.

**Python.** The language most of Atlas is written in, and the free program that runs it.

### Q

**Quarantine.** A separate folder where a new file waits until it has been checked.

### R

**README.** The first page to read in a folder.

**Register.** The [list](../process/REQUIREMENTS.md) that shows, for every requirement, what exists and what is still unproven.

**Relay.** What the Atlas web page was called until 30 December 2026. Older notes still use it.

**Release.** A version that was chosen and marked as ready to use.

**Repository.** The project's folder on GitHub, with all its files and their history. Often shortened to repo.

**restic.** The free program that encrypts the backups that go to Google Drive, once that is set up. They cannot be opened without the password. A second free program, rclone, carries them there.

**Restore.** To get data back from a backup. A restore test does this in a separate place, to prove it works.

**Revert.** To make a new change that undoes an earlier one. The history keeps both.

**Review.** See "Independent review".

**Rollback.** Going back to the earlier version after a problem. Code and data have to be taken back separately.

**Router.** The box that connects your home to the internet.

**Runway.** How long your cash lasts with the bills and income you know about.

### S

**Sample or synthetic data.** Made-up information used for testing. Pages that use it say so.

**Scope.** What something covers. For a feature, what is included. For a sign-in, what it is allowed to do, such as read only.

**SDR.** Short for software-defined radio, a small receiver controlled by a computer. The plan is to receive only, never to send.

**Serve.** The Tailscale feature that shows a page to your own devices only. Its opposite is Funnel.

**Server.** A computer or program that stays on and answers requests from others.

**Simulated.** Tried in software on made-up data. A simulated pass does not prove that it works on your devices.

**Skipped.** A test that did not run. It proves nothing, and it is not a pass.

**SMART.** A health report that most disks keep about themselves.

**Smart plug.** A wall plug that can be switched from a distance. None has been bought.

**Snapshot.** A picture of data at one moment, used to compare before and after.

**Spec.** Short for specification. The written agreement about what to build, what to leave out and how to check it.

**SQLite.** A small, free database that keeps everything in one file. Atlas uses it.

**SSH.** A protected way to type commands on another computer.

**Stale.** Too old to trust. Atlas marks old readings instead of showing them as current.

### T

**Tailscale.** A service that joins your own devices in a private network, wherever they are.

**Task.** One piece of work tracked in Atlas.

**Terminal.** A window where you type commands. PowerShell is one.

**Token.** A long secret code that works like a password for a program or a device. Never share one or put it in GitHub.

### U

**Ubuntu Server.** A version of Linux without a desktop picture or icons, only commands. The guide for a Linux computer uses it.

**Unverified.** Nobody has checked it yet. It may work or it may not.

**Updater.** A small program that installs a newer Atlas at the press of a button, or by itself. It keeps the version before, in case the new one does not work.

### V

**verify.py.** The script that runs all the automatic tests on a computer.

**Volume.** A storage place that keeps a container's data when the container is replaced. Removing a volume deletes that data.

### W

**Worker.** A program that takes a task from Atlas, does it and reports the result. For now they run a pretend AI.

**Worktree.** A second working folder for the same repository, so that a worker's changes stay apart from yours.
