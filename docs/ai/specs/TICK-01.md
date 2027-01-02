# Tickets on the Development page

*Last edited 2 January 2027.*

*State: planned. Waits for a look on the server. The to-do list waits for the owner's yes to a key.*

## TICK-01 v1

1 January 2027. The owner approved batch D3 of issue 216, from issue 208: a read-only Tickets page in Atlas. Writing tickets and running Product Owners are left out.

**Outcome.** Development shows the open issues of Atlas's public project, grouped by area, each with a link to GitHub. It says when they were read, and says unknown when that reading is old or the last try failed.

**Starting point.** Code: main at 7448545.

**Rules**

- Atlas asks `api.github.com` for the open issues of `colejalexander-rgb/atlas-public` only, with no key, sign-in or cookie, and follows no redirect. It asks only while the owner's page asks for the tickets, only with `ATLAS_LIVE_STATUS=on` and without `ATLAS_TICKETS=off`, which the browser checks set so they never ask GitHub, and at most once in 10 minutes. When GitHub was not reached it waits 2 minutes, and after an answer that gave no list 10, as other Atlas programs share GitHub's hourly limit.
- Only an issue opened by the account in the project's name is a ticket. Pull requests are not. Of other accounts' issues only the number of them is shown.
- A title is shown as plain text after Atlas's usual cleaning. No body, comment or name reaches the page. The link is built from the project and the number.
- The area comes from the first line under "Area and files" of the ticket form, otherwise from the title. An issue that names none, or several, stands under "No area named".
- The owner's sign-in alone gets the list. Nothing is written to the database.

**Affected files.** New atlas/repo_tickets.py, atlas/page/script/141-tickets.js and their tests. Changed: atlas/app.py, the page scripts that show Development, tools/status.py, tools/check.py, docs/ai/ARCHITECTURE.md and a note in atlas/whats-new.

**Dependencies.** None added. The image already holds httpx.

**Way back.** Revert the merge commit. Nothing is stored.

1. TICK-1. The owner's open issues are listed by area with number, title and link. Pull requests and other accounts' issues are not listed, and the latter are counted. Test: atlas/test_repo_tickets.py.
2. TICK-2. A failed, refused, broken, oversized or redirected answer, and a reading older than 10 minutes that could not be renewed, read as unknown, never as current and never as no tickets. The last list stays, marked with its time. Test: atlas/test_repo_tickets.py and atlas/smoke_tickets.py.
3. TICK-3. Without live readings switched on, no request is sent. Repeated page requests within the limits send none. Another sign-in gets nothing and sends none. Test: atlas/test_repo_tickets.py.
4. TICK-4. Hostile titles show only as text, and the list fits from 320 to 1440 px in both themes. After disconnect nothing of it is left. Test: atlas/smoke_tickets.py.

## TICK-01 v2

2 January 2027. Batch P3 of issue 242, which the owner queued. v1 stands, except as said here.

**Rules**

- Each ticket has one state from records: asked, planned (an open issue titled "Plan:" with an "Order" part names it), building (an open draft names it), in review, merged, installed, live (closed as done in the last 14 days, and every change of it runs here). A change names a ticket in its title, its "User outcome and scope" part, or after "Closes". Installed comes from the updater's commit. The rest is unknown, unread closed tickets too.
- Also asked, without a key: the newest 100 closed issues, and 100 closed pull requests for merge commits.
- Waiting on the owner: approvals, proposals, tasks and features only the owner can move, an update needing a yes, and the owner's open pull requests titled "Waits for the owner".
- The to-do list needs a key the owner has not given, so it reads as unknown with that reason.
- The phone notice is off until the owner turns it on. It says the kind, never a title. Turning it on tells nothing that already waits. Only then Atlas asks GitHub without an open page, at most every 30 minutes. The switch is kept beside the phones, in no backup and no table.

**Way back.** Revert the merge. No stored data changes shape.

1. TICK-5. Made-up issues and changes give each of the seven states, and unknown where a record is missing. Test: atlas/test_repo_tickets.py.
2. TICK-6. Each kind of waiting thing is listed, and the to-do list is unknown. Test: atlas/test_needs_me.py and atlas/smoke_tickets.py.
3. TICK-7. Off, nothing is told. On, each new thing is told once and the backlog never. An unread source neither forgets nor repeats. Test: atlas/test_needs_me.py.

## TICK-01 v3

2 January 2027. v2 stands, but the closed lists are read in pages of 25, back to the oldest ticket shown and at most 8 pages at first, and kept between reads and restarts in a file beside the database, in no backup. One that fails or is slow leaves the open tickets shown, with a line on what is missing. By GitHub's count of what is left this hour, a long read stops at 30 and a look for what is new at 10.
