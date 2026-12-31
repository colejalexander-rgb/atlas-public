# Using Atlas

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

## Open Atlas

Atlas is not on the internet. If it is already installed on your desktop, open its private address on the phone or the desktop, with Tailscale on, and press **Sign in with Face ID or Windows Hello**. The desktop has to be on and signed in to Windows. You can then skip to [the next part](#words-you-will-see-everywhere).

The steps below start a separate practice copy, which you open in a browser **on that same computer**. Do not start one while the installed Atlas runs, because both use the same address.

If your real apps run on the same computer, finish steps 1 and 2 of [HOME.md](../HOME.md) first. Step 2 makes a backup of them.

### 1. Get ready

You need:

- A copy of the Atlas project folder on the computer.
- **Docker Desktop**, a free-to-download program that runs other programs in a sealed box. If you do not want Docker, use the [other way](#without-docker) below.
- A long random password, called the **owner token**. Ask your password manager for 40 or more letters and digits, without symbols. Atlas ignores an owner token shorter than 32 characters. Never put it in a file in the Atlas folder or in a chat.

### 2. Start it

Open PowerShell, the Windows window for typed commands. Go to the Atlas folder with `cd` and its location, for example `cd C:\Atlas-check`. Then run these lines one at a time:

    $env:ATLAS_OWNER_TOKEN = Read-Host "Paste the owner token"
    docker compose up --build -d
    docker compose ps

The first line asks for your token and remembers it only in this window. The second builds and starts Atlas, which can take a few minutes the first time. The third should list `atlas` as running and, after about half a minute, `healthy`.

If you start Atlas later from a new window, run the first line again. Otherwise Atlas starts without an owner and your token is refused.

### 3. Sign in

1. Open <http://127.0.0.1:8876>. That address always means "this computer".
2. Under **Sign in**, paste the token into **Sandbox credential**.
3. Press **Connect / refresh**. You should see "Signed in to Atlas".

<img src="images/atlas-sign-in.png" width="320" alt="The Atlas page before signing in. It has a tag saying Sandbox, Sample data, a Sandbox credential box, and the buttons Connect / refresh and Disconnect.">

The page forgets the token when you reload or close it, so you sign in again each time. With Face ID or Windows Hello that is one press. Atlas starts in dark or light to match your device. The button at the top right switches, and this browser remembers your choice. These pictures use dark.

Before you sign in there is also a small practice demo with **Overview**, **Task**, **Usage** and **Home** along the top. It needs no password and walks through one scripted task. **Reset demo** starts it over. It disappears once you sign in.

### 4. Stop it

Press **Disconnect** in the page. Then, in PowerShell, run:

    docker compose down

Your sample history is kept for next time. Do not add `-v` to that command, because `-v` deletes the history.

### Without Docker

You need Python 3.12, the language Atlas is written in. In PowerShell, starting in the Atlas project folder, which has another folder called `atlas` inside it:

    cd atlas
    py -3.12 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    $env:ATLAS_OWNER_TOKEN = Read-Host "Paste the owner token"
    .\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8876

The second and third lines are needed only once. Leave the window open while you use Atlas, and press Ctrl+C in it to stop. This way keeps its own separate history.

## Words you will see everywhere

| Word | What it means |
|---|---|
| **sample data** or **simulated** | Made up. Nothing real happened |
| **unknown** | Atlas has no reading it can trust. It is not zero, and it is not "fine" |
| **stale** or **last reading too old** | A reading did arrive, but too long ago to rely on. The limit is 2 minutes for the desktop and plug, and 5 minutes for the sample computer, scanner and home DNS |
| **Atlas cannot be reached** | The page lost contact with Atlas. This is what being offline looks like |
| **paused** | Held on purpose until the owner resumes it |
| **planned** | A shutdown announced in advance, so silence is not reported as a problem |
| **revision** | A counter that goes up with every change. It stops an old page from overwriting newer work |

## The parts that are always on screen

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

## The sections

This part describes a practice copy, which has all twelve.

**An installed Atlas shows only real things.** Practice screens and buttons are switched off there. **Today**, **Apps**, **Development**, **Agents**, **Status**, **Records** and **Settings** are always listed. **Services** appears once a service is listed, **Network** once a resolver has reported, **Home** once a radio receiver has, and **Usage** once a real AI has done a job. **GigCheck** appears in Apps once a shift is stored. A limited sign-in does not see Apps, Agents or Settings. To bring the practice parts back, set `ATLAS_PRACTICE` to `on`.

### Today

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

### Status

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

### Services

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

### Work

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

### Agents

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

### Development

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

### Usage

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

### Apps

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

[Your Apps](3-Your-Apps.md) explains each one.

### Home

This is a practice version of controlling a light and the desktop's power. Every button is simulated.

<img src="images/atlas-home.png" width="320" alt="The Home section on a phone. The pretend desktop is running. A list shows Restart, Shut down and Sleep as allowed, each with its button, and Start as blocked because the desktop already answers.">

**Desktop power** lists each action as **allowed** or **blocked**. An allowed one has its button. A blocked one says why. To try them, open **Practice: pretend to be the sensors** and press **Windows is running** ("the desktop is on"). Readings expire after two minutes, and then the actions are blocked again.

- **Off, wait, on** is a careful power cycle after a confirmed shutdown.
- **Stop waiting** appears while an action runs, and gives up on one that never confirmed.
- **Emergency: frozen desktop** holds the forced power cut. It needs a confirmed freeze and a plug that reads as on.

The one real item is **Open Chrome Remote Desktop**, an ordinary link to Google's website. **Radio scanner** is empty, because no receiver is connected.

### Network

This is meant to show home DNS, the service that turns website names into addresses, and the adverts blocked by Pi-hole. It says "No resolver has reported", because nothing is connected yet.

**NextDNS**, the outside service chosen instead of a Pi-hole for now, can show its counts here too: lookups and blocked names in the last 24 hours, this month's lookups beside the free 300,000, and one line a day. It waits for your yes.

Once a Pi-hole is connected, each day gets a line: how often home DNS answered, how many names were looked up and how many were blocked. Five weeks are kept. Each line covers the 24 hours before that day's last reading, so do not add the days up. Only you see these figures, when you connect with the owner token. Anyone else you give access to Atlas sees whether home DNS answers, whether blocking is on, when it last reported, and the practice pause and lists, but none of these figures.

You can practise **Pause blocking for 5 minutes**, **Turn blocking back on**, and adding a website to the allow or block list. Atlas writes down what you asked and sends it nowhere.

### Records

This is the paper trail.

- **View recent events (owner)** lists the latest actions.
- **View denied requests (owner)** lists what was refused.
- **Project index** and **Shared notes** hold short notes. The index appears only once it has an entry.

### Settings

Atlas's own settings. You see this section only with your own sign-in.

- **Each app** opens the settings of that app. There, **Atlas settings** brings you back here.
- **Look** has the colors, and a box to switch the single keys off.
- **Alerts on this phone** is where you turn alerts on, on the iPhone.
- **List identities** shows every limited sign-in. **Revoke** followed by a name cancels one at once. You will see none until one is made.
- **Add a limited sign-in** makes one. Give it a name, tick only what it needs and press **Create sign-in**. Its token is shown once, so copy it into your password manager, then press **Hide it**.
- **Devices that can sign in** appears only when passkeys are switched on. It lists each phone or computer that signs in with Face ID or Windows Hello. **Make a code for another device** gives a short code that works once, for ten minutes. **Remove** locks a lost device out at once. [HOST.md](../HOST.md) says how to switch this on.
- **Set beside what it changes** leads to the few things you set elsewhere, such as automatic updates under **Development**.

An app keeps its own settings under its last tab, **Settings**. For Finance that is the bank connection, and what your limits, commitments, income and travel are now, with **Change** beside each. For Income experiments it is your usual costs and what auctions to look for.

### Chat

This section appears only for you, and only once the chat is switched on. [HOST.md](../HOST.md) says how. On a phone it is behind **More**.

- **Continue with ChatGPT** signs in with your own plan. Do it on the computer that runs Atlas.
- Pick a model, write, and press **Send**. With a keyboard, Enter sends and Shift with Enter starts a new line.
- The whole conversation goes to the AI you pick. The chat has no tools, so it cannot open files or start work.
- **Stop** ends an answer and keeps what was written. You may close the page meanwhile: Atlas goes on writing.
- An answer that was not finished says why. **Try again** asks once more. Atlas never does that by itself.
- When ChatGPT says that the allowance is used up, Atlas pauses it, for your agents too. Press **Resume ChatGPT** when it is back. Atlas cannot see how much is left.
- Claude is shown as off. It waits for Anthropic to confirm that a private app may use the plan.

## What only you can do

These need the owner token:

- Stop and resume all work.
- Approve or deny a request.
- Accept a finished task or feature.
- Switch an AI provider or an advisor on, or resume one that was paused.
- Ask for a newer version of Atlas, once that is set up.
- Create or cancel a limited sign-in, under **Settings**.
- Shut down the desktop, put it to sleep or use the emergency power cut. Today these are pretend.

## If something looks wrong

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

If you are stuck, take a screenshot without the token in it and show it to an assistant. [How To Contribute](7-How-To-Contribute.md) explains how to report a problem.
