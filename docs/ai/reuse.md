# Existing tools for Atlas

*Last edited 2 January 2027.*

## Inspect local usage

With an existing [ccusage](https://ccusage.com/guide/json-output) installation, run `ccusage session --offline --json` and redirect the output to a private UTF-8 file named usage.json outside Git. The unified session format identifies the source per session. Focused daily exports have different fields. Keep reports private because they may include project paths.

Sign in as owner and open Usage → Compare local CLI usage. Select that file or the old Harness ledger.jsonl. Check the whole-file totals against one source at a time. A session and the old ledger can cover the same work. Clear the preview when finished. No web or mobile subscription activity can be inferred from absent CLI rows.

One preview replaces the last and is never uploaded. Categories show by assistant, unknowns stay unknown, legacy Codex cached input counts once and an invalid report is refused. Session names, paths, prompts and cost estimates are not shown. Nothing is written to the ledger or credited to a task, and no file changes a provider's limit or causes a switch. Check with atlas/test_ui.cjs and atlas/smoke_fuel.py.

## What stays in place

Keep crew.py and loop.py, with no second queue. Uptime Kuma and scc are optional extras, not installed.
