# Atlas project brief
Revision 9
Date 2026-12-30
Checkpoint 9fc85a46e0b67f194f05d20d93f8d477db03c169f6a4451688555faaabb576f2
Handoff docs-desktop-20261230

## Outcome

One private, phone-friendly place for apps, home services and development. Atlas succeeds the owner's older programs and is where new work and experiments start. It is hosted on the owner's Windows desktop. No separate server is planned. Keep it portable: a restore must bring it back on another Windows or Linux computer. Preserve existing apps and data until each replacement is proven. Essential routines depend on neither AI nor Atlas, because the desktop is sometimes off. Prefer Docker Compose services, SQLite, private HTTPS and an auditable controller with revocation. Support desktop and phone first, standalone voice later. Every agent can move to another AI provider. Keep spending and live providers off without approval.

## Reviewed baseline

Main at the checkpoint above. Portable evidence uses made-up data. A copy runs on the desktop. Its results, and which records it holds, are kept in the private memory repository. That is not acceptance of any feature, and no older app is replaced. Atlas can take over a copy of the older Finance, Job Search and GigCheck records, for the owner's sign-in only. Agents run in a sandbox, and only a pretend AI runs. Revision 9 changes the host and the direction. The storage protocol of revision 8 stays. Notes written against revision 8 describe their own time. Check open pull requests before resuming.

## Next

Follow [HOME](../HOME.md): finish its open checks, with step 7 before any older app is replaced. Then finish the older apps' features in Atlas one at a time. Verify client recovery separately. Keep growth reporting deferred. For approved outcomes see [SPEC](../SPEC.md), for open evidence see [requirements](REQUIREMENTS.md).
