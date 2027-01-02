# Finance works its records out once

*Last edited 2 January 2027.*

*State: planned. Waits for its merge.*

## SPEED-04 v1

Issue 236, fix 1 and the speed check, queued by the owner as batch M2 of issue 242. Large by the rule, because it touches how money figures are worked out.

**Outcome.** Opening Finance prepares the records once and shows the top cards before the rest. Every figure reads as before.

**Starting point.** Code: 4e26f32e. With made-up records on a slowed processor, opening Finance prepared the records six times and drew nothing until every card was worked out. The server's part was small.

**Rules**

- One preparation, and one plan made from it, serve every card and Today while the records, the settings and the day are the same, for at most ten minutes. A change, another day or a sign-out drops them.
- How any figure is worked out is unchanged, and so are the words and the order of the cards.
- The top cards are Daily review, How long the cash lasts, Bills due, Budget, Left per day, Run rate and Daily spending. The others follow in a later step. A press that leads to one of them finishes them first.
- A redraw of a page that already shows the cards draws them all at once, so that the place, the focus and what was typed stay.

**Reuse.** The held preparation that apps/finance/pace.js already had moves into apps/finance/figures.js. No new package.

**Left out.** Keeping the page in the browser and choosing the app (fixes 3 to 6 of the issue), the server's processor limit, and working figures out on the server.

**Affected files.** apps/finance/figures.js, plan.js and pace.js, atlas/page/script/210, 215 and 250, their tests and a new atlas/smoke_speed.py.

**Dependencies.** None added.

**Way back.** Revert the merge commit. No stored data changes.

1. SPEED-1. Made-up records and settings give the same results from figures, plan, pace, record, loans, subscriptions and endDay as the code at the starting point. Test: the existing figure tests, and a comparison recorded in the pull request.
2. SPEED-2. Opening Finance, with Today read first, prepares the records once. A changed record prepares them again. Test: atlas/smoke_speed.py.
3. SPEED-3. The top cards are on screen before the others, and then all are. Test: atlas/smoke_speed.py.
4. SPEED-4. On a phone profile with a large made-up set, each app is useful within the limit that the check names, tried twice before it fails, and no answer is over its size limit. Opening Job Search asks for no hidden list. Test: atlas/smoke_speed.py.
