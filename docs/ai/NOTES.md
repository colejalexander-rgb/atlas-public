# Traps found while building

*Last edited 2 January 2027.*

What earlier sessions learned and the code does not say by itself. These are notes, so check one before relying on it. Correct or delete a line that no longer holds.

## A check that fails only sometimes

- Slow the suspected step on purpose until it fails with GitHub's own message, fix it, and show it passes with the same delay. If every pull request fails at once, look at the clock first.
- Use `comes` and `caught` from [browser_case.py](../../atlas/browser_case.py), never a fixed wait. A check of a redrawn page waits for the redraw.
- A `loadX()` that can run twice needs a counter that drops the older answer. A form redraws its fields only for a newer revision, or it replaces what is being typed.
- GitHub's computers can stand still for seconds, and their font is wider. To see a layout failure, run the browser check with a `FONTCONFIG_FILE` that lists only DejaVu fonts.
- Seen and not explained: `smoke_search` "agents could not be loaded", `smoke_chain` "Route is already handled", focus on a phone in `smoke_jobset`, `test_isolated` with filler, `smoke_finance` FIN-04.

## The page

- The page's scripts become one file, so a top-level name used twice breaks it. A name such as `one=` or `on=` also trips the check for inline handlers.
- Open an app and sign out in browser checks with `open_app` and `sign_out`. A check that stands in whole answers also blocks `/v1/live`.
- What redraws by itself keeps focus, folds and scroll.
- Sticky parts use `top:var(--bar,0px)`.

## The code

- A new table belongs in `APPS` in `recovery.py` or `NO_APP` in `test_recovery_tables.py`. A new background job belongs in `working()` in `follow.py`, or an update can cut it off.
- A new field in `push.FIELDS` needs a default where phones are loaded. A new switch in compose.yaml also goes into compose.rebuild.yaml.
- A test that searches stored history uses `lasting()` from `api_case.py`, or random IDs fail it by chance.
- A program that loops every second must not build objects such as URL openers on each turn. Newer Python frees them late, and one such loop leaked.
- A source that refuses Atlas with a bot check is not got round by changing its name, connection or cookies.

## Working beside other sessions

- Merges go one at a time. The next piece may start from the final green commit of the one before it.
- A pull request with no checks at all has a conflict with main. A newer push cancels the older run.
- A cloud clone is shallow: `git fetch --unshallow` before `tools/loc.py`. Docker starts there with `dockerd`. Deleting a branch from there is refused.
- `test_offsite_backup` fails in a cloud session with restic 0.16.4, on main too.
- A Claude session that comments `@dependabot rebase` on GitHub is not obeyed. Make the version change on a branch.
- A sign-in code is typed by the owner into the program that asks, never into a chat.
