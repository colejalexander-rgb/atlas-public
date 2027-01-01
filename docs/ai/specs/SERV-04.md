# How often each app is used

*Last edited 31 December 2026.*

*State: practice. Waits for one real app that uses it.*

## SERV-04 v1

Replaced by version 2 below before release.

29 December 2026. From Cole's first goal for Atlas, to keep the usage and history of the services Cole has built. Cole asked for development to continue overnight. The coordinating session chose this item while Cole was away, so Cole has not chosen it. Owner acceptance is pending.

**Outcome.** An app that carries a small counter shows in Atlas how often it was opened and how often it failed. An app without it stays unknown, never zero.

**Starting point.** Code: e1ea226. Atlas already keeps running totals of opens and errors for each service. The program from [SERV-03](SERV-03.md) asks each app whether it answers, and leaves both totals out.

**How it works.** The counter sits around a Python web app and counts. When the checking program asks for the app's page, the counter adds two numbers to that answer as headers, Atlas-Opens and Atlas-Errors. An app in another language can send the same two headers itself.

**Affected files.** New laptop/usage.py and laptop/test_usage.py. Changed: laptop/service_reporter.py, its test, laptop/SERVICES.md, verify.py, the guides and status pages. Atlas does not change.

**Exclusions.** Not added to any real app. No names, addresses, pages or times are counted, only two totals. No memory or storage. An app that runs as several processes is not supported, because each would have its own totals.

1. USE-1. One browser page load that works is one open. The parts of a page, background requests, pages loaded ahead, redirects, refusals and the checking program are not opens. A server error is one error, also when the app crashes before it answers, and never two. Test: laptop/test_usage.py.
2. USE-2. The counter changes nothing the app sends to anyone else, and an app's crash still reaches its server. Only the checking program's answer carries the totals. Both kinds of Python web app, ASGI and WSGI, are covered. Many requests at once are all counted. Test: laptop/test_usage.py.
3. USE-3. The checking program passes the totals to Atlas with the same reading. It makes no extra request and reads nothing else from the answer. A missing, broken or oversized number is left out and does not stop the reading. Test: laptop/test_service_reporter.py.

**Rollback target.** Revert the implementation commit. Atlas then shows opens and errors as unknown again and keeps what it counted.

## SERV-04 v2

29 December 2026. Version 1 with two limits added that a review found: a frame inside a page, and an app that restarts between two checks. Nothing was published. From Cole's first goal for Atlas, to keep the usage and history of the services Cole has built. Cole asked for development to continue overnight. The coordinating session chose this item while Cole was away, so Cole has not chosen it. Owner acceptance is pending.

**Outcome.** An app that carries a small counter shows in Atlas how often it was opened and how often it failed. An app without it stays unknown, never zero.

**Starting point.** Code: e1ea226. Atlas already keeps running totals of opens and errors for each service. The program from [SERV-03](SERV-03.md) asks each app whether it answers, and leaves both totals out.

**How it works.** The counter sits around a Python web app and counts. When the checking program asks for the app's page, the counter adds two numbers to that answer as headers, Atlas-Opens and Atlas-Errors. An app in another language can send the same two headers itself.

**Affected files.** New laptop/usage.py and laptop/test_usage.py. Changed: laptop/service_reporter.py, its test, laptop/SERVICES.md, verify.py, the guides and status pages. Atlas does not change.

**Exclusions.** Not added to any real app. No names, addresses, pages or times are counted, only two totals. No memory or storage. An app that runs as several processes is not supported, because each would have its own totals. If an app restarts and is opened as often as before within one check, Atlas cannot tell and adds too little.

1. USE-1. One browser page load that works is one open. The parts of a page, downloads, background requests, pages loaded ahead, redirects, refusals and the checking program are not opens. A frame inside a page is not one either when the browser says that it is a frame, which browsers do only on https and the same machine. A server error is one error, also when the app crashes before it answers, and never two. Test: laptop/test_usage.py.
2. USE-2. The counter changes nothing the app sends to anyone else, and an app's crash still reaches its server. Only the checking program's answer carries the totals. Both kinds of Python web app, ASGI and WSGI, are covered. Many requests at once are all counted. Test: laptop/test_usage.py.
3. USE-3. The checking program passes the totals to Atlas with the same reading. It makes no extra request and reads nothing else from the answer. A missing, broken or oversized number is left out and does not stop the reading. Test: laptop/test_service_reporter.py.

**Rollback target.** Revert the implementation commit. Atlas then shows opens and errors as unknown again and keeps what it counted.
