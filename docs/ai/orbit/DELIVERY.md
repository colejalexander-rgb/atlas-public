# Engineering plan and verification

*Last edited 1 January 2027.*

## Reuse the existing Atlas implementation

Handoff baseline in atlas-public is 33fd832769bd3546fb1f1176cb23fbdc4acc54fb. Verify contracts against the current head and its tests before coding. These paths identify starting points, not claims about deployment.

| Question | Start here | Important distinction |
| --- | --- | --- |
| Which changes need attention? | DEV-02, atlas/changes.py, GET /v1/changes, atlas/smoke_changes.py | Preserve the existing read-only PR list and age of the report. A task mentioned in a PR is a claim. Verify associations against authorized task records. |
| What has shipped or is blocked? | atlas/features.py show(), GET /v1/features, atlas/feature_steps.py, atlas/index.html featureView and loadFeatures | Stage, criteria.counts, blockers, next, accepted commit, review, owner, deployment, release_blockers and history already exist. Use server judgments. |
| What feeds a task? | atlas/workflow.py details, pinned, behind, still and given, atlas/smoke_workflow.py | A pinned upstream attempt is different from the latest attempt. Avoid requesting raw diffs to render the overview. |
| Which agent can run? | atlas/crew.py show and view, atlas/agents.py next_step, atlas/smoke_tasks.py and smoke_worker.py | Provider eligibility and job counts are not current execution. Inspect the worker and task records. |
| Who communicated? | atlas/crewmap.py, /v1/crew/map and /v1/crew/messages, atlas/smoke_crewmap.py | Counts span a time window. Respect authorization, pagination and redaction. These endpoints describe simulated messages. |
| Which project? | atlas/projects.py, GET /v1/projects | A project index and memory history do not establish a feature relationship. Verify joins. |
| Where to integrate? | atlas/index.html, atlas/render.cjs, atlas/test_ui.cjs, atlas/test_page.py, atlas/smoke_layout.py and smoke_states.py | Preserve existing authentication, search, routing, theme, focus, responsive and failure behavior. |

Read DESIGN.md, ARCHITECTURE.md, ROADMAP-STATUS.md, SPEC.md, the list from tools/status.py, DEVELOPMENT.md and HOME.md where relevant. Trace UI-01, AGENT-01, CREW-01/02, MAP-01/02/03, GIVE-01, CHECK-01, LOOP-01, POOL-01 and FUEL-01 plus newer applicable specs. Update the canonical spec and its state line for changed outcomes. Keep the private brief out of public commits.

## Delivery sequence

1. **Baseline and contract.** Inventory every current route, app, permission, action and test before changing navigation. Capture a sample walkthrough. Record each required field as available, derivable, unsupported or privileged. Confirm which project→feature→task→attempt→agent links exist. Missing joins stay visibly unlinked. Prefer a read-only adapter over duplicate persistent state. Any necessary schema change needs a separate migration, rollback and restore test. Do not add permission scopes as a design shortcut.
2. **Vertical slice.** Implement Orbit navigation, Today, one agent inspector and a development feature with an actual failure and correction from fixtures. Wire authorized reads to the same components. Ensure a person can identify the blocker, evidence and next actor in two selections or fewer. Implement the narrow layout first. Use this slice to validate the data model before broad visual migration.
3. **Development and agents.** Complete the graph/list/history, current versus obsolete evidence, parallel work, handoffs, search, filters, role associations and usage. Keep the existing independent reviewer and owner responsibilities. Separate a waiting agent from an agent waiting on the owner. Surface completed outcomes and handoff failures. Reuse existing scheduling and orchestration. Do not build another scheduler or start real agents to prove a UI.
4. **Integrated applications.** Move every existing destination through the shared shell with preserved state. Implement Finance and its agent inspector side by side, Job Search, Recipes topic and remaining app inspectors. Do not ship simulated data as a fallback for real records. Explicitly mark unsupported capabilities. Verify legacy feature parity before retiring any navigation.
5. **Finish and release evidence.** Polish themes, motion, accessibility, recovery states, performance and keyboard use. Keep changes small and reversible. Record exact checks, skipped gates, material design deviations, screenshots, commit and next action per PR. Obtain independent review against the spec. Follow current repository approval rules and merge strategy. Leave deployment pending explicit approval. Verify built or served assets separately from local source.

## Implementation cautions

Orbit-2.html contains inline styles, JavaScript, hardcoded fixtures, in-memory state, animated canvas and sample calculation assumptions. It is a reference, not a production bundle. Find launch, render, openPanel, quick, graph, ring and streams for interaction examples. Reuse maintained components where appropriate. Do not inject server strings into the prototype's innerHTML templates. Use safe text rendering, existing auth-aware requests and scope checks. Keep external provider calls off. Never put privileged data in URLs, screenshots, public fixtures or client logs.

For refreshes reuse the current update mechanism. Avoid one polling loop per card. Scope records by identity and revision, discard late responses, stop on sign-out and avoid redoing a command after a timeout. Keep unknown or mismatched revisions visible. Do not claim live tracking of external Claude or Codex sessions unless a verified event source exists. Make the coverage boundary visible. A new telemetry integration is separate work.

## Test matrix and exit criteria

- O1/O2. Active, quiet, blocked, paused, unassigned, stale and denied scenarios. Verify counts against distinct records, timestamps, owner actions and filtered destinations. Check a known topic with no configured agent. Verify the same agent is reached via Today, search and its app.
- O3/O4. Run the recipe-filter fixture end to end, including failed retry, obsolete input, independent review, owner decision, missing deployment evidence, partial outage and restart. Check retry bounds and idempotency. Test expired lease, stale provider allowance, revoked identity, redaction, duplicate events, missing actor, unknown cost and cross-account isolation.
- O5/O6. Test 320, 390, 768, 840, 1024, 1150 and 1440px in dark/light, keyboard and reduced motion. Inspect actual rendered pages. Verify chart ranges, focus restoration, draft continuity, deep links, no horizontal overflow, no extra windows, correct close order and sidebar collapse. Check hidden-tab work and slow or failing refresh. Verify on physical devices when available and report emulation separately.
- Use the repository's current Python 3.12 and Node 24 setup. Run targeted tests and the corresponding browser smoke tests with Playwright and CHROMIUM_PATH set to Chromium. Follow AGENTS.md for full verification when hosted checks are unavailable. Run the required PR checks and wait for results. A skipped job is unverified. Follow tools/dates.py --write and docs/ai/MEMORY.md. Provide the owner an exact build, test results, gaps and rollback procedure.

**Existing evidence only** — The standalone Orbit 2 reference was exercised in local Chromium at six widths from 320 through 1440 with all six demo destinations, pause/resume, companion calculations, range and scroll restoration, search and single-window checks. Source inspection covered the paths above. No Orbit integration, live agent execution, actual device test, full repository verification, merge or deployment was performed in this design handoff.
