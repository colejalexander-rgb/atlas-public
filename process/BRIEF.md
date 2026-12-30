# Atlas project brief
Revision 10
Date 2026-12-30
Checkpoint 71539da905beae241e95ec06d637b3a60b765c1a
Handoff guides-truth-20261230

## Outcome

One private, phone-friendly place for apps, home services and development. Atlas succeeds the owner's older programs and is where new work and experiments start. It is hosted on the owner's Windows desktop. No separate server is planned. Keep it portable: a restore must bring it back on another Windows or Linux computer. Preserve existing apps and data until each replacement is proven. Essential routines depend on neither AI nor Atlas, because the desktop is sometimes off. Prefer Docker Compose services, SQLite, private HTTPS and an auditable controller with revocation. Support desktop and phone first, standalone voice later. Every agent can move to another AI provider. Keep spending and live providers off without approval.

## Reviewed baseline

Main at the checkpoint above. Portable evidence uses made-up data. A copy runs on the desktop. Its results, and which records it holds, are kept in the private memory repository. That is not acceptance of any feature, and no older app is replaced. Atlas can take over a copy of the older Finance, Job Search and GigCheck records, for the owner's sign-in only. Finance updating itself from the bank through SimpleFIN Bridge and Atlas's own job fetching are each off until the owner switches them on. A newer job copy can be brought over every day. The owner can change finance records and job decisions in Atlas. GigCheck is set aside. Agents run in a sandbox, and only a pretend AI runs. Revision 10 adds live Finance, job fetching and editing, and points to the goals and milestones. The storage protocol of revision 8 stays. Notes written against earlier revisions describe their own time. Check open pull requests before resuming.

## Next

The goals are in [GOALS](../GOALS.md). The next step is in [the roadmap](../ROADMAP-STATUS.md#what-is-next). For approved outcomes see [SPEC](../SPEC.md), for open evidence see [requirements](REQUIREMENTS.md). Verify client recovery separately. Keep growth reporting deferred.
