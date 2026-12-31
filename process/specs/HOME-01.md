# One home checklist

*Last edited 31 December 2026.*

*State: installed. Waits for steps 6, 7 and 9 of HOME.md.*

## HOME-01 v1

28 December 2026. Issue #20, roadmap P2 and HOME. Proposed scope. Owner acceptance is pending.

**Outcome.** There is one page that says what to do first, what to see, when to stop and how to go back. No other page gives a different order.

**Starting point.** Code: the head of the UI-01 branch, 722245106bb7. HOST.md, laptop/HOME-DAY.md, laptop/SETUP.md, install/README.md and process/MEMORY.md each give their own order. HOST.md section 5 asks for a hosted CI pass that Cole has switched off.

**Affected files.** HOME.md is new. README.md, HOST.md, laptop/HOME-DAY.md, atlas/README.md and ROADMAP-STATUS.md point to it. A private Doc holds the evidence.

**Exclusions.** No action on a device, no purchase, no deployment, no merge. The detailed steps stay where they are.

1. HOME-1. HOME.md opens with a short list to get ready and the exact first command, which only reads. Each step says who does it, whether it is optional, and has: before, do, see, record, stop if, go back, and resume.
2. HOME-2. The order is: reviewed checkout and inventory, saved and restored data, isolated Docker rehearsal, private access and recovery, laptop choice and setup, the three backup checks before any real data, one app at a time, then observation and physical checks. It marks what can be done in parallel and what is a hard gate. Nothing is erased or migrated by default.
3. HOME-3. The four-client memory trial, the Job Search demo, and provider activation with its stop are included. Windows, Tailscale, DNS, phone, power, scanner and media checks are tracked one by one, and missing equipment holds up only its own line.
4. HOME-4. Open decisions are in one table with a default, what follows from it and when it is needed. Costs and hosted CI stay off. The steps that can run without a device are tried from a fresh copy, with a prerequisite missing, then fixed, then started again. A test keeps every step complete and every link valid.
5. HOME-5. It ends with a short handoff: tested commit, finished remote work, what needs a device, and the first action at home.

**Rollback target.** Revert this branch.
