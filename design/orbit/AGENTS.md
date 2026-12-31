# Atlas Orbit · Start here

*Last edited 31 December 2026.*

The owner chose Orbit and liked Orbit 2. Take the design through implementation and verification in Atlas. The remaining product gap is **seeing what AI agents are doing and exactly where development stands**. Keep the supplied prototype as the visual baseline. Do not restart the concept competition or stop at another mockup.

1. Open [Orbit-2.html](Orbit-2.html) locally in a browser. Try Finance → GigCheck side panel → full calculator → return to Finance. Inspect the five reference screenshots at desktop and phone sizes. Read [PRODUCT.md](PRODUCT.md) and [DELIVERY.md](DELIVERY.md). Use only the sample data in this reference.
2. Work in this repository (atlas-public). Read the current [root AGENTS.md](../../AGENTS.md) and [MEMORY.md](../../process/MEMORY.md), fetch main, check open PRs, run the session reader and use a fresh isolated branch from origin/main. Do not assume a deployed version. The snapshot reviewed was 33fd832769bd3546fb1f1176cb23fbdc4acc54fb, brief revision 10, accepted handoff guides-truth-20261230. Reconcile changes before editing.
3. Extend the existing Development view (DEV-02). First trace one development feature to its tasks, agent assignments, attempts, review, unmet criteria and next actor. Write down missing joins. Implement that end-to-end view in the new Orbit shell on phone and desktop, using safe fixtures and the existing authenticated reads. Continue through all delivery slices. Preserve the existing working app until parity is demonstrated.
4. Keep moving autonomously on reversible local work. Follow the repository's testing, review and delivery rules, including current authorization boundaries. Do not infer permission to deploy, spend, enable providers, change permissions, send messages, publish private material or alter live records. See the proposed [handoff](../../docs/history/handoffs/orbit-agents-20261230.md). Check the current base before writing a new note. No reviewed brief, product acceptance or live release changed in this handoff.

**Current priorities** — Follow [GOALS.md](../../GOALS.md) and [the roadmap](../../ROADMAP-STATUS.md). GigCheck is parked. It demonstrates app switching in the reference only. Use an agent inspector beside Finance for the first integrated panel. Preserve the existing Development change list and live data boundaries.

**What exists** — Orbit-2.html is the complete single-file, offline, interactive reference. It uses synthetic values, session-only state, drawn charts and simulated agents. The real portal has a separate implementation. This package does not replace the portal. These specs extend beyond the reference, especially for agents, workflows and Recipes. Treat suggested defaults as design judgments, not owner-approved runtime changes.

**Completion** — Deliver the working Atlas experience with evidence for every criterion in PRODUCT.md, remaining gaps, a tested way back and the exact revision to review. Continue until the authorized implementation is complete. If interrupted, leave the current SHA, first failing or unverified check and next concrete action. Explain outcomes in plain language.
