# Blocked counts from NextDNS

*Last edited 31 December 2026.*

*State: off. Waits for the owner's yes, a key and one task.*

## NET-02 v1

30 December 2026. The owner chose NextDNS for ad blocking, because it does not need a computer that is always on, and agreed the same evening that Atlas shows its counts. Extends NET-01, whose Pi-hole part waits. Owner acceptance is pending.

**Outcome.** The Network page shows the owner how many names were looked up and blocked by NextDNS, now, by day and this month, so that they can see whether blocking works and whether the free plan is enough.

**Starting point.** Code: b03e2491. The page and the report route know Pi-hole only: a reading is old after five minutes, a silence is a problem that rings the phone, and the words say Pi-hole.

**Affected files.** New: install/nextdns_reporter.py and its test. Changed: atlas/resolver.py, atlas/index.html, their tests, HOST.md and the guides.

**Exclusions.** No change to NextDNS's settings and no list of names or devices. No blocking controls, no router, no lamp, no new dependency, no new scope. Nothing is installed or switched on by this change: the key, the sign-in and the task wait for the owner's yes.

1. NEXT-1. Reading. The reader asks NextDNS for the number of lookups by outcome in the last 24 hours and since the first of the month (UTC), and for the list of profiles when none is named. It makes no other request and only ever reads. With one profile it uses that one. With several it stops and asks for a name. A count that is missing or malformed is sent as missing, never as zero.
2. NEXT-2. The key. It stays in one file on the computer. A file that other people on the computer can read is refused. The key goes to NextDNS's own https address only, with no proxy and no redirect, and appears in no message, log line, reading or command line. The profile's ID is not sent to Atlas.
3. NEXT-3. No alarm. A NextDNS reading is current for three hours. When it is old, or NextDNS did not answer, its figures are unknown and nothing rings, because lookups at home do not depend on the reader. Pi-hole's alarms stay as they were. A name cannot change from one kind to the other.
4. NEXT-4. History. The days are kept as in NET-3, with the counts of the 24 hours before each day's last reading. The month's total is kept for the latest reading only.
5. NEXT-5. Owner only. Every figure, the month's total included, goes to the owner only, as in NET-5.
6. NEXT-6. The page. A NextDNS entry shows whether its counts are current, lookups, blocked and share for the last 24 hours, this month's lookups beside the free 300,000, and the days. It says nothing about blocklists, devices or whether DNS answers, which this reader does not know. It does not call NextDNS a Pi-hole.
7. NEXT-7. Guide. HOST.md has the exact lines for the key, the sign-in, a first look, the task and how to undo each. It says that the key can change the NextDNS account.

**Rollback target.** Remove the task and the key file, revoke the sign-in, delete the key at NextDNS, then revert the implementation commit. Two added columns stay unused.

## NET-02 v2

30 December 2026. Three corrections after the independent review of version 1: a day keeps its last known counts (NEXT-4), the allowance is compared with one profile (NEXT-6), and the way back is spelled out, because an older Atlas cannot write to the wider table. The owner chose NextDNS for ad blocking, because it does not need a computer that is always on, and agreed the same evening that Atlas shows its counts. Extends NET-01, whose Pi-hole part waits. Owner acceptance is pending.

**Outcome.** The Network page shows the owner how many names were looked up and blocked by NextDNS, now, by day and this month, so that they can see whether blocking works and whether the free plan is enough.

**Starting point.** Code: b03e2491. The page and the report route know Pi-hole only: a reading is old after five minutes, a silence is a problem that rings the phone, and the words say Pi-hole.

**Affected files.** New: install/nextdns_reporter.py and its test. Changed: atlas/resolver.py, atlas/index.html, their tests, HOST.md and the guides.

**Exclusions.** No change to NextDNS's settings and no list of names or devices. No blocking controls, no router, no lamp, no new dependency, no new scope. Nothing is installed or switched on by this change: the key, the sign-in and the task wait for the owner's yes.

1. NEXT-1. Reading. The reader asks NextDNS for the number of lookups by outcome in the last 24 hours and since the first of the month (UTC), and for the list of profiles when none is named. It makes no other request and only ever reads. With one profile it uses that one. With several it stops and asks for a name. A count that is missing or malformed is sent as missing, never as zero.
2. NEXT-2. The key. It stays in one file on the computer. A file that other people on the computer can read is refused. The key goes to NextDNS's own https address only, with no proxy and no redirect, and appears in no message, log line, reading or command line. The profile's ID is not sent to Atlas.
3. NEXT-3. No alarm. A NextDNS reading is current for three hours. When it is old, or NextDNS did not answer, its figures are unknown and nothing rings, because lookups at home do not depend on the reader. Pi-hole's alarms stay as they were. A name cannot change from one kind to the other.
4. NEXT-4. History. The days are kept as in NET-3, with the counts of the 24 hours before each day's last reading that had any. A reading without counts never erases them. The month's total is kept for the latest reading only.
5. NEXT-5. Owner only. Every figure, the month's total included, goes to the owner only, as in NET-5.
6. NEXT-6. The page. A NextDNS entry shows whether its counts are current, lookups, blocked and share for the last 24 hours, this profile's lookups this month beside the free 300,000, and the days. It says nothing about blocklists, devices or whether DNS answers, which this reader does not know. It does not call NextDNS a Pi-hole.
7. NEXT-7. Guide. HOST.md has the exact lines for the key, the sign-in, a first look, the task and how to undo each. It says that the key can change the NextDNS account.

**Rollback target.** Remove the task and the key file, revoke the sign-in, delete the key at NextDNS, and forget nextdns on the Network page. To go back to an older Atlas, restore the backup made before the update together with that version, as HOST.md section 5 says: older code cannot write Pi-hole readings into a table with the two added columns.
