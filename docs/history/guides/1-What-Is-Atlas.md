# What is Atlas?

*Last edited 31 December 2026.*

> **History.** Replaced on 31 December 2026 by the [five current pages](../../../Human%20Read-Me/README.md).

After reading this page you will know what Atlas is, how the parts fit together, where your information lives, and what the software deliberately will not do.

**The state today:** Atlas runs on your Windows desktop, and you can open it on your phone. It can keep a copy of your Finance, Job Search and GigCheck records, and can fetch new bank and job information once you switch that on. Your older apps still run, and no home device is connected. No AI works by itself in Atlas yet. Claude did one trial job on 30 December 2026, started by hand with your yes.

## The short answer

**Atlas** is one folder of software, stored on GitHub, a website that keeps code and every past version of it.

Its front door is a web page, also called Atlas, that you open on a phone or computer. The page was called Relay until 30 December 2026. It is meant to show whether your home computers are healthy, what work is going on, and what is waiting for your decision.

Atlas exists to solve three everyday problems:

- **Too many separate places.** Several small apps and computers each have their own screen. Atlas is meant to give you one.
- **Lost context.** Different AI assistants, on different devices, need to pick up the same work without you explaining it again.
- **Uncertain answers.** A page that says "all fine" when it does not know is worse than no page. Atlas is built to say "unknown" instead.

## How the parts connect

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

## Where information lives

Each kind of information has one home, so two copies cannot quietly disagree.

| Kind of information | Its home | Example |
|---|---|---|
| Decisions and plans | GitHub | Which app moves first |
| Code and its tests | GitHub | The program that draws the Atlas page |
| History of what happened | Atlas's database, a single file on the desktop | Who tried a task, and whether it passed |

Real bank statements, personal exports and passwords do not belong in GitHub.

## What each folder is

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
| `process` | The working rules, agreed specifications and the list of what is built |
| `burble` | Burble: weather scores for a drop zone. The page in Atlas uses them |
| `experiments` | Ideas for earning money, their limits and the rules for stopping. The Income experiments page uses them |
| `template` | Starts a new software project with its rules and checks in place |
| `parked` | Older projects set aside for later |
| `.github` | Settings GitHub uses when someone proposes a change |

For what each app does, read [Your Apps](3-Your-Apps.md).

## The safety rules, and why they exist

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

## What Atlas does not do

- It does not control a real light, plug, TV or computer. In the Atlas on your desktop, the buttons change your real records there. In a practice copy they only change made-up ones.
- Its agents do not run Claude, ChatGPT or any paid service by themselves. A pretend program stands in for them. Your own chat with ChatGPT, and two advisors you can ask a hard question, are built and off until you switch them on.
- It does not connect to your bank or to job boards until you switch that on. With the bank it only reads, through a service called SimpleFIN Bridge. It never connects to your email and does not apply for jobs.
- It can ring on your iPhone when something breaks, once you turn that on. It sends no email itself. An outside service can send you one when the desktop is off, [once that is set up](4-Home-Setup.md#when-the-desktop-is-off).
- It does not replace your existing Windows apps yet. They are separate and unchanged. A copy of their records can come in. A newer copy has to be brought over again, which for Job Search can be done every day.
- It does not listen to you. The voice feature is tested with typed sentences, and no microphone is connected.
- It is not finished. Most of its tests use made-up data. They are useful evidence, but not the same as real use.

## Where to go next

- To try it, read [Using Atlas](2-Using-Atlas.md).
- To see how it runs at home, read [Home Setup](4-Home-Setup.md).
- To see what is done and what is next, read [Progress So Far](5-Progress-So-Far.md) and [Roadmap](6-Roadmap.md).
- If a word is unfamiliar, look in the [Glossary](8-Glossary.md).
