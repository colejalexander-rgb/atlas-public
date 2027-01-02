# The browser keeps the page

*Last edited 2 January 2027.*

*State: planned. Waits for its merge.*

## SPEED-05 v1

Issue 236, batch M3 of issue 242, queued by the owner. Large by the rule: what the browser keeps, and how money figures are worked out.

**Outcome.** A page that has not changed is not downloaded again, and Finance opens sooner. **Starting point:** 7d7ee2cc.

**Rules.** Only the page itself is kept, and the browser asks about it at each load. Back never shows a kept page without asking. Leaving signs out a page that the browser keeps whole. Answers with records are never kept. Figures read as before.

**Reuse:** the browser's own ETag. **Left out:** a service worker, the server's posting list. **Affected:** atlas/app.py, page scripts, apps/finance/figures.js. **Way back:** revert.

1. SPEED-5. Reload, Back and an update: the newest page shows, signed out, with no record in it. Tests: atlas/test_hardening.py, atlas/smoke_speed.py.
2. SPEED-6. Made-up records give the same figures as the starting code. Test: existing figure tests and a recorded comparison.
3. SPEED-7. On the phone profile Finance's top cards take less time than at the starting point. Measured, in the pull request.
