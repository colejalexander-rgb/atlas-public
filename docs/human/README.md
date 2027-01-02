# Start here

*Last edited 2 January 2027.*

**Atlas is one private web page for your apps, your computers and the work your AI assistants do.** It runs on your Linux server at home. Your phone and desktop open it through Tailscale, a private network that only your own devices can join.

| I want to... | Read |
|---|---|
| Open Atlas, or know what a page does | [Using Atlas](2-Using-Atlas.md) |
| Know what happens at home: updates, backups, an outage | [At home](3-At-Home.md) |
| Know what Atlas is for | [Goals](GOALS.md) |
| Talk about one area, such as Job Search or Finance | [One page for each area](areas/README.md) |
| Know what comes next and what waits for you | [Roadmap](ROADMAP-STATUS.md) |
| Set up something at home | [Home checklist](HOME.md) |
| Fix a problem, ask for a change or look up a word | [Help and words](5-Help-And-Words.md) |

## What Atlas does, and does not do

- **Your own records** for Finance and Job Search are in it. Finance reads your bank, and Job Search fetches new postings.
- **Your older apps are switched off.** Atlas is what you use. The Atlas on your Windows desktop is off too, and kept only as the way back. Never run both.
- **It sends nothing in your name.** It does not apply for jobs, move money, buy or bid.
- **Real AI works in it only where you set it up.** Without that, agents run a pretend AI. There is no tried way yet to set it up on the server.
- **No lamp, plug or TV is connected.** Nothing at home depends on Atlas.

## How the parts connect

```mermaid
flowchart TD
    You["You"] -->|"private connection"| Atlas["Atlas, on your server"]
    You -->|"decide and approve"| GitHub["GitHub: code and plans"]
    AI["Claude and ChatGPT"] -->|"propose changes"| GitHub
    GitHub -->|"tested version installs"| Atlas
    Atlas -->|"a copy every hour"| Copy["Google Drive"]
```

## Where things are kept

| What | Where |
|---|---|
| Your records and Atlas's history | One database file on the server, with copies in Google Drive |
| The code and these pages | GitHub, where anyone can read them. No personal detail belongs there |
| Notes about you and your computers | Your private memory repository |

## The rules Atlas keeps

- An old or missing reading shows as **unknown**, never as fine.
- An approval counts once, and whoever did the work cannot give it.
- When an AI allowance runs out, work waits. Nothing is paid extra.
- A backup counts only after a test restore.

For the technical side start at the [main page of the project](../../README.md).
