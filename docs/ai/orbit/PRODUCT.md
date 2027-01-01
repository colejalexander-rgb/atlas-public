# Orbit · Product specification and acceptance

*Last edited 31 December 2026.*

## Decisions to preserve

The owner picked Orbit's dark identity, Vector's analysis and Daybreak's editorial precision. The owner wants an agent for each major topic including Finance, Cooking / Recipes and Job Search, plus connected agents for development. The immediate pain is losing track of what agents are doing and how far development has progressed. All apps stay inside Atlas. Opening an app minimizes Atlas navigation and gives the app the remaining screen.

The following IDs are proposed local acceptance cases. Reconcile them with the live register before adopting IDs in Git.

## O1 · Today answers the important questions

Within one phone screen at 390 × 844, show the leading decision, active work, blocked development and the age of that information. On desktop show the leading feature and current agent work together. Make active work inspectable in one selection. Never require visits to Work, Features, Agents and Usage to reconstruct one task.

Keep Orbit's animated artwork. Compress the greeting into a short briefing when work needs attention. Replace the generic three-item sentence with actionable copy. Example using fixtures only — “2 agents working · 1 feature blocked · 1 decision for you.” Make each count open its filtered list. Deduplicate by stable entity ID. Distinguish jobs, agents and features. Rank owner decisions and failures ahead of routine progress. When quiet, show the last verified outcome and its time. Unknown stays unknown.

Suggested desktop order — slim navigation | compact briefing with priority action | development progress beside active agents | personal follow-ups beside finance | recent outcomes. On mobile use a single column with the leading exception and active summary before charts. Keep the persistent compact status entry accessible in full apps without stealing the screen. A status entry opens details in place and returns to the same app.

## O2 · Topic agents have a home

Every major app has an associated agent entry and a contextual inspector. The global Agents view groups by topic and includes development roles. Support multiple agents per topic. Prefer explicit associations by stable IDs. Never match by display name alone. Show Unassigned or Not configured when no agent exists. Do not automatically provision or enable a worker.

| Topic | Example responsibility | Evidence shown on selection |
| --- | --- | --- |
| Finance | Reconcile a missing payment | Source date, unmatched amount, last check and unresolved reason |
| Cooking / Recipes | Prepare a meal shortlist | Available recipe sources, constraints, missing inputs and draft |
| Job Search | Identify the next follow-up | Listing, application stage, eligibility gap and due date |
| Development | Plan, implement, test and review a feature | Current owner, dependencies, pinned inputs, tests and review |
| Other registered apps | Show configured roles | Last job, permission or availability gap, next known action |

Recipes is a requested domain. Verify availability before wiring it. Provide its in-shell topic view and an explicit unconfigured state if there is no service. Show an isolated sample scenario for design validation. A full recipe database, shopping, payments and new live AI integrations are separate scope.

For each agent show role, current concrete action, related app or feature, last event and time, next expected step, blocker and who can resolve it. Expand for run history, inputs, output, authorized messages, assigned provider, actual attempt provider/model, usage, limits and retry status when known. Allow filtering by activity, blocked, waiting on me, topic and recent outcome. Search by agent, feature, task and app. Link both ways between agent and work. Expose existing permitted controls with clear effects. Never fabricate controls or imply a read-only user can intervene.

## O3 · Development is traceable

Keep the existing Development entry and PR list. Add an overview by project and feature. Preserve the existing Projects review queue as a distinct function. Each feature shows requested outcome, current stage, verified criteria out of applicable criteria, last meaningful change, active agent, blocking reason, next actor and next action. Show branch, PR, current commit, independent review, release gates and deployment separately. A merged change does not prove deployment. If totals are unknown, show the stage without a percentage.

Selecting a feature opens a dependency view. Suggested role sequence — planning → implementation → tests → independent review → owner decision → release. Derive the actual graph from recorded dependencies. Support parallel work, joins, skipped or absent roles and correction loops. Desktop shows connected stages plus an inspector. Phone shows an ordered expandable list with dependency links. Both offer a chronological event history and a keyboard-readable alternative to graphics.

Selecting a stage shows actor, responsibility, start/last update, attempt number and limit, outcome, linked evidence and next handoff. Selecting an edge shows the exact accepted input, attempt/revision and downstream consumer when recorded. Keep communication and dependency edges distinct. Show what changed after retry, keep failed evidence and mark downstream results outdated when an input changes. Never infer that a conversation proves work started. Preserve independent review and existing retry or approval gates.

**Required walkthrough** — Use a fictional feature “Add recipe filters”. Planning is complete. Builder produces revision A. Two checks pass and one fails. Review waits. Show the failed criterion, evidence, correction owner and how to open the job. Revision B fixes it. A's passes cannot be counted for B without valid evidence. Once all current checks pass, show reviewer waiting, then owner decision if required. After acceptance show deployment unknown until independently verified. Reopen an upstream input and confirm dependent approvals no longer appear current. Include a separate branch of work still running. This is an illustrative fixture, not repository history.

## O4 · Trustworthy activity

Keep availability, execution and freshness separate. Enabled, schedulable, queued, running, paused, blocked, awaiting review, failed, completed, stale and unknown are different facts. A valid running record or lease is required to call work active. Label the recorded source and observation time. An expired lease or failed refresh must never yield a reassuring animated “running” indication. Show the last safe snapshot with its timestamp where authorized. On revocation or sign-out clear protected data immediately, including hidden panes and cached search results.

Use real recorded events and concise output summaries. Never expose hidden reasoning, credentials, raw private prompts or unfiltered logs. Show unavailable costs as unknown. Separate estimates, observed usage and simulations. Keep each persistent agent provider-neutral. Its identity, goals, history, inputs, outputs and state survive provider changes inside Atlas. A provider switch must not rewrite history.

## O5 · Integrated apps

Every existing destination remains reachable. No second window, external app launch or nested dashboard around a full app. The desktop sidebar collapses to roughly 68px, mobile to a 56px top bar. Include Today, app switcher, recent apps, search and a compact activity entry. Preserve each app's scroll, selection, date range and unsaved inputs on switch. Keep drafts scoped to the authorized session. Support Back, Escape, keyboard navigation, touch and Ctrl/Cmd+K. Escape closes the topmost layer first.

Reproduce Finance with selectable 7/30/90-day history, opening/low/high, date and source gaps, and chart inspection by pointer, touch and keyboard when supported by data. Show no invented interpolation as fact. In the reference only, GigCheck can dock beside Finance at 1150px and wider. Both stay usable. Narrow screens use a sheet. Expanding GigCheck carries the same inputs and results. Keep GigCheck parked under the current brief. Apply these interaction checks to the Finance agent panel in the portal. Preserve all Job Search, agent, system and other existing app workflows. Extend the inspector pattern to agent detail. Universal arbitrary split-screen is an optional later idea.

## O6 · Visual and motion standard

Use the HTML and images as the visual target. Charcoal #0b0d14, elevated #121620, border #242a39, lavender #b8b3ff, supporting text #a6aec2, mint #80e1c4 and amber #ffbe96. Segoe UI or equivalent, tabular figures, small mono labels and a selective italic serif accent. Keep hierarchy through spacing and weight. Preserve light and system themes, contrast, focus and 44px touch targets. Avoid repetitive oversized cards, gratuitous badges and decorative metrics.

Use 150–200ms hover feedback, approximately 280ms panels and 320ms shell transitions. The orbital mesh is ambient. Agent movement must correspond to recorded state. The prototype waveforms are decorative samples and must be replaced with meaningful timelines or omitted. Pause animation offscreen, when hidden or on request. Respect reduced motion including later setting changes. Provide static equivalents. Retain focus and prevent layout jumps. Follow DESIGN.md and explain any intentional departures such as the illustrative hero and serif treatment.
