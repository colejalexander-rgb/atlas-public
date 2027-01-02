# One memory for ChatGPT and Claude

*Last edited 1 January 2027.*

SYNC-03 v2. The owner tells one assistant something once, and the other uses it in a new conversation. The agreed text, checks M1 to M8 and the results of 30 December 2026 are in [the history](https://github.com/colejalexander-rgb/atlas-public/blob/773ab7da2a91/docs/ai/history/SHARED-MEMORY-2026-12-30.md).

## How it works

The memory is plain files in the owner's private GitHub repository. A chat reads one short page and one file of recent lines, and opens a topic only when that page points to it. A new fact is one dated line. Standing instructions in each app tell it to do so. A coding assistant later moves settled lines into their topic.

`python tools/recent.py` works out which lines are current, in conflict, expired or removed, refuses a changed replay and names lines that a chat dropped. It runs on local files. A guess never replaces what the owner said, a second correction of the same line is reported and does not win, and a removed line stays removed.

| Client | Reads | Saves |
|---|---|---|
| ChatGPT, ordinary chat | Yes, through its GitHub app | Yes, seen on 30 December 2026 |
| Claude, ordinary chat | Yes, through GitHub's own server as a [custom connector](https://claude.com/docs/connectors/custom/add-unlisted) | Yes, seen on 30 December 2026 |
| Codex and Claude Code | Yes, with Git | Yes, with Git |
| iPhone apps | Not tried | Not tried |

## When connecting an app

- Signing in is not enough. Claude's connector has [its own GitHub app](https://github.com/apps/claude-github-mcp-connector), which must be installed. Limit it there to the one repository.
- The memory repository must use GitHub's default SHA-1 format, or the connector lists files and cannot open them. A repository cannot change its format.
- ChatGPT and Codex share one GitHub app, so limiting it to the memory would cut Codex off from the code. Set ChatGPT to ask before every change instead.

## Rules

- Never put the private repository's address or content into public Atlas. Tests use made-up facts.
- What the owner says now beats every note. Report a disagreement and never overwrite newer work.
- Say saved only after the line was seen in the repository. After a lost answer look before trying again. If saving fails, give the owner the line.
- No passwords, keys, tokens or other credentials, raw statements, medical records, bulk chat logs or records about other people. Take only exports the owner allowed, and read them on this computer.
- Sharing something new and writing personal data to an outside service each need the owner's yes. Nothing is published unattended.
- Deleting from Git's history needs the owner's separate yes.

## Not shown yet

- A fact that starts in Claude, and whether a chat looks without being told to.
- The phone apps, a restart, and use with the computer off.
- A lost answer or lost connection while an app saves, and a restore made in an app.
- A sign-in that was cancelled, and a second person.

Ways that were looked at and not taken: a memory server of our own or an open one, because it would have to be hosted and ChatGPT's plans limit custom servers, each provider's own memory, because it is not shared, and Google Drive, which the owner retired on 29 December 2026.
