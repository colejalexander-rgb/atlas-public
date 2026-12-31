# Only real things on the page

*Last edited 31 December 2026.*

*State: installed. Waits for a look at the rest of the page on the owner's copy.*

## PAGE-01 v1

30 December 2026. Requested by the owner on 30 December 2026: everything on the page is real, or it is hidden. Refines CONTINUITY-01 and DASH-01. Owner acceptance is pending.

**Outcome.** On an installed Atlas the owner sees only what is real, and reaches the apps with one tap on a phone.

**Starting point.** Code: 31764ae1dfef. Practice screens and buttons stand beside the owner's records, the header says sample data, a pretend desktop makes Status read unknown, and on a phone the apps are behind More.

**Affected files.** atlas/sections.py, atlas/core.py, atlas/app.py, atlas/index.html, atlas/compose.yaml, atlas/compose.installed.yaml, atlas/test_sections.py, atlas/smoke_real.py, atlas/browser_case.py, verify.py.

**Exclusions.** Nothing is deleted: no route, table, record or practice part. No redesign and no new screen. No change to who may do what.

1. REAL-1. One switch. With `ATLAS_PRACTICE=off` the overview says `practice` false. Unset, everything is as before, and every earlier browser check passes unchanged. The installed Compose file sets it to off.
2. REAL-2. Sections. With practice off the owner is shown Status, Apps, Development and Records. Services appears once a service is listed, Network once a real resolver has reported, and Home once a real receiver has. Work, Agents and Usage are not shown. Another sign-in is not shown Apps, because it would see samples only. The menu and the search offer the same sections.
3. REAL-3. No practice parts. With practice off no section offers a button that makes a sample task, reading, attempt or workflow, or shows the pretend desktop, home, providers or worker. The old demo is not shown before sign-in, and its two addresses answer 404.
4. REAL-4. Status. With practice off the headline depends on real hosts, services and resolvers alone. With no host yet it says that none has reported, and not that a pretend desktop is unknown.
5. REAL-5. Header. With practice off it reads Live data, and says so when something on the page is still marked as sample data. It never calls the owner's records sample data.
6. REAL-6. Phone. The bottom bar holds Status, Apps, Development and, when it is shown, Services. The rest is behind More. At 320, 390, 768 and 1440 pixels in both themes nothing scrolls sideways and every control is at least 44 pixels high.
7. REAL-7. Set aside. With practice off GigCheck is not offered in Apps or the search while it holds no shift. Its code, routes and settings stay, and it appears again once it holds one.
8. REAL-8. Controls. Stop all work, the sign-ins, the devices and signing out stay reachable in every state, by keyboard too. Signing out leaves nothing of the owner's on the page.

**Rollback target.** Set `ATLAS_PRACTICE=on`, or revert the implementation commit. No data changes.
