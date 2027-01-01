# Start here

*Last edited 31 December 2026.*

**Atlas is one private web page for your apps, your computers and the work your AI assistants do.** It runs on your Windows desktop. Your phone opens it through Tailscale, a private network that only your own devices can join.

These pages are in plain language and describe the Atlas on your desktop.

| I want to... | Read |
|---|---|
| Open Atlas, or know what a page does | [Using Atlas](2-Using-Atlas.md) |
| Know what happens at home: a night off, updates, backups | [At home](3-At-Home.md) |
| Know what waits for me and what comes next | [Status and next](4-Status-And-Next.md) |
| Know what Atlas is for, and when it is finished | [Goals](GOALS.md) |
| Talk about one area, such as Job Search or Finance | [One page for each area](areas/README.md) |
| See the whole road ahead | [Roadmap](ROADMAP-STATUS.md) |
| Set up something at home, in one order | [Home checklist](HOME.md) |
| Fix a problem, ask for a change or look up a word | [Help and words](5-Help-And-Words.md) |

<!-- separate pages only -->
To read everything offline, open [Complete-Guide.html](Complete-Guide.html), press **Download raw file** and open the file in your browser.

<!-- end -->
## What Atlas does, and does not do

- **Your own records** for Finance and Job Search are in it. Finance reads your bank, and Job Search fetches new postings.
- **Your older apps still run.** Atlas replaces none of them until you say so.
- **It sends nothing in your name.** It does not apply for jobs, move money, buy or bid.
- **No AI works in it by itself yet.** Agents run with a pretend AI until you connect Claude yourself at the desktop and say yes.
- **No lamp, plug or TV is connected.** When the desktop is off, Atlas is off, and nothing at home depends on it.

## How the parts connect

Solid lines work today. Dotted lines are planned.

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
    DB -->|"every night"| Copy
```

In words: you open Atlas over the private connection. The assistants propose changes on GitHub, and a version that passed its tests is installed on your desktop. Atlas keeps its history in one file and copies it to a second disk and to Google Drive every night. Your older apps move in one at a time.

## Where things are kept

| What | Where |
|---|---|
| Your records and Atlas's history | One database file on your desktop, with a copy every night |
| The code and these pages | GitHub, where anyone can read them. No personal detail belongs there |
| Notes about you, and what was tried on your own computer | Your private memory repository |

## The rules Atlas keeps

- An old or missing reading shows as **unknown**, never as fine.
- **Stop all work** stops everything at once.
- An approval counts once and for a short time.
- Whoever did the work cannot approve it.
- When an AI allowance runs out, work waits. Nothing is paid extra.
- A backup counts only after a test restore.

For the technical side start at the [main page of the project](../../README.md). [STATUS.md](../ai/STATUS.md) lists every feature and what it waits for.
