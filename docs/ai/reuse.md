# Existing tools for Atlas

*Last edited 2 January 2027.*

## Inspect local usage

With an existing [ccusage](https://ccusage.com/guide/json-output) installation, run `ccusage session --offline --json` and redirect the output to a private UTF-8 file named usage.json outside Git. The unified session format identifies the source per session. Focused daily exports have different fields. Keep reports private because they may include project paths.

Sign in as owner and open Usage → Compare local CLI usage. Select that file or the old Harness ledger.jsonl. Check the whole-file totals against one source at a time. A session and the old ledger can cover the same work. Clear the preview when finished. No web or mobile subscription activity can be inferred from absent CLI rows.

One preview replaces the last and is never uploaded. Categories show by assistant, unknowns stay unknown, legacy Codex cached input counts once and an invalid report is refused. Session names, paths, prompts and cost estimates are not shown. Nothing is written to the ledger or credited to a task, and no file changes a provider's limit or causes a switch. Check with atlas/test_ui.cjs and atlas/smoke_fuel.py.

Only the report format is used. No ccusage software is bundled. The MIT project supplies session accounting. Atlas handles display and keeps manual task readings separate.

## What stays in place

- Keep crew.py and loop.py. They already choose eligible providers and wait for the active lease. test_worker.py checks concurrent claims. Avoid a second queue or lock registry.
- Keep evidence and one next step in the five-field handoff. Harness transcript copying would expose private text. Keep the existing Work surface for owner decisions.
- Keep home/monitoring/watch.py for a single second-host check. For multiple services, an existing [Uptime Kuma](https://github.com/louislam/uptime-kuma) instance can monitor the private HTTPS /v1/health endpoint from another host. Use HTTP JSON Query, query `mode`, expected `simulation` for the sandbox, require HTTP 200 and disable redirects. Test both a healthy response and a missing endpoint. No Docker socket, token or public exposure is needed.
- Keep tools/loc.py for attribution. [scc](https://github.com/boyter/scc) can independently check physical lines by language with `scc --format json` on a clean tree. Match file extensions, exclude docs/human and compare Lines, including blanks and comments. Investigate file lists before comparing totals. A snapshot cannot attribute edits to model trailers.

Neither optional tool is installed by Atlas. Revisit if service count, deployment or attribution needs change.
