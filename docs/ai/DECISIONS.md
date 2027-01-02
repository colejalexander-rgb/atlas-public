# What was said yes to, and what was decided

*Last edited 2 January 2027.*

For every assistant, so that Cole is not asked twice. Quotes are Cole's. Dates are the day Cole said it. This page records yeses already given and gives no new right. Only Cole adds one. Decisions about Cole's own life, work, money and devices are in the private memory repository ([how to read it](MEMORY.md#start)).

## What one yes already covers

| Said | Covers | Limit |
|---|---|---|
| 28 December 2026 | Claude and Codex merge their own pull requests once every check has passed on the final commit and it holds the current main. "simple changes don't require independent review, only large features/changes" | A large or risky change needs its second reader first |
| 28 and 29 December 2026 | In the private memory repository Claude, and then ChatGPT, merge verified pull requests. Claude: "you can merge stuff for me in this repo" | Other assistants leave the merge to Cole |
| 30 December 2026 | Assistants start subagents where they help | A subagent gets no extra permission |
| 30 December 2026 | Claude deletes branches of the private memory repository and of the old private `atlas` that are fully in main and unused | Not this repository, branches with commits main lacks, or open pull requests |
| 31 December 2026 | A monthly read of the version proposals | Merging needs Cole's yes, which may name several |
| 1 January 2027 | Installing a merged, checked update without asking, also one with new tables or settings, and also by hand when the updater holds it for Atlas's own background programs. "nah just push the damn updates", and "yes" to the same on the server | Checks passed, a backup first, go back if it breaks. Wider access or permissions, removing stored data, sign-ins, keys and spending are still asked |
| 1 January 2027 | Close an issue once it is built. "can you close out the issues once they are built? i'll build new ones if fixes are needed" | Built means the last piece is merged and installed |

**Never covered by one of these:** security or permission changes, deleting data, keys, sign-ins, spending, sharing something new, sending personal data to an outside service, GitHub settings, switching off or deleting an older app, a new real AI sign-in or switch, and control of a device.

**[Issue 242](https://github.com/colejalexander-rgb/atlas-public/issues/242) is approved to build** (1 January 2027: plan issues 218 to 238 "and then queue it after the current sprint"). Its list "Needed from the owner" is still asked, and so is the yes that issue 243 waits for.

## Decided

- **Writing an issue is not a go to build it.** "i didn't say build it" (1 January 2027).
- **Practice runs only for the backup and restore programs** (1 January 2027). Asked "are the practice runs fully necessary? im okay sacrificing some reliability currently for development speed", then agreed "that works". A checked backup before an install stays.
- **Nothing Claude or Codex cannot read** (1 January 2027). "all github. atlas shouldn't have any data that claude/codex can't access between the public atlas repo or the private memory repo". Read as notes, decisions, plans, roles and area context, not bank records, sign-ins or keys. [Issue 231](https://github.com/colejalexander-rgb/atlas-public/issues/231) builds it.
- **Files and findings go to GitHub, not only into a chat** (1 January 2027).
- **Tickets and Product Owners** are how work is to be run, in Atlas and in coding tools, to keep each area's context short (1 January 2027).
- **Helpers wanted:** documentation, updater and code review, weekly by default and mostly run by hand (1 January 2027). A documentation and a code review read are scheduled in the Claude project. Weekly runs inside Atlas still need a yes ([issue 242](https://github.com/colejalexander-rgb/atlas-public/issues/242)).
- **Do not change the Claude Code setup to save tokens** (1 January 2027). "agree with everything except changing the claude code setup".
- **Usage does not hold development back.** "don't hold development due to usage" (1 January 2027).
- **Three pieces of work at once.** More needs Cole's yes.
- **On hold:** the redesign of the Agents page (31 December 2026, "let's just put this on hold").
- **Not planned:** the media app ([issue 221](https://github.com/colejalexander-rgb/atlas-public/issues/221)). Do not bring it back unless Cole does.
- **Atlas chat with ChatGPT stays off** until Cole says otherwise (30 December 2026).

## What is open

1. The [open issues](https://github.com/colejalexander-rgb/atlas-public/issues) and pull requests. The order is in [issue 242](https://github.com/colejalexander-rgb/atlas-public/issues/242), with its progress list.
2. The [roadmap](../human/ROADMAP-STATUS.md), `python tools/status.py` and the notes in [handoffs](handoffs).
3. What waits on Cole: `todo.md` in the private memory repository.
