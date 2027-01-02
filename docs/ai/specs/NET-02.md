# Blocked counts from NextDNS

*Last edited 2 January 2027.*

*State: off. Waits for the owner's NextDNS key on the server.*

## NET-02 v3

2 January 2027. Version 2 (30 December 2026) in fewer words, plus the tab before any data and the server's timer (issue 220 stage 1). Owner acceptance is pending.

**Outcome.** The owner has a Network page that shows how many names NextDNS looked up and blocked, now, by day and this month, and says what is missing while it has nothing to show.

**Exclusions.** No change to NextDNS or the network, no list of names or devices, no blocking controls, no new dependency or scope. Nothing is switched on by this change: the key, the sign-in and the timer wait for the owner.

1. NEXT-1. Reading. The reader asks only for lookups by outcome in the last 24 hours and since the first of the month (UTC), and for the list of profiles when none is named. With several profiles it stops until one is named, by option or in a file beside the key. A missing or malformed count is sent as missing, never as zero.
2. NEXT-2. The key stays in one file on the computer, refused when others can read it. It goes to NextDNS's own https address only, with no proxy or redirect, and appears in no message, log, reading or command line. Atlas gets neither it nor the profile's ID.
3. NEXT-3. No alarm for a lookup failure at home. A reading is current for three hours. Old or unanswered figures are unknown. Pi-hole's alarms stay, and a name cannot change kind.
4. NEXT-4. History. A day keeps the counts of the 24 hours before its last reading that had any. The month's total is kept for the latest reading only.
5. NEXT-5. Every figure goes to the owner only.
6. NEXT-6. The page shows whether the counts are current and why not, lookups, blocked and share for the last 24 hours, this profile's lookups this month beside the free 300,000, a graph by day and the days. A day without counts shows as a gap, not as zero. It says that only devices using NextDNS are counted and that this is not traffic. It does not call NextDNS a Pi-hole or say anything about blocklists, devices or whether DNS answers.
7. NEXT-7. With the practice parts off, the owner has Network before any reading. It says "unknown" and what switches it on. Another sign-in gets it only once a real resolver has reported.
8. NEXT-8. On the server atlas-server-nextdns.timer runs the reader each hour, as the owner's user without Docker. The files are written only when asked and nothing enables them. HOST.md has the lines for the key, sign-in, timer and undoing each, and says that the key can change the NextDNS account.

**Rollback target.** Switch the timer off, remove the key folder, revoke the sign-in, delete the key at NextDNS and forget nextdns on the page. An older Atlas needs the backup made before NET-02 (HOST.md section 5).
