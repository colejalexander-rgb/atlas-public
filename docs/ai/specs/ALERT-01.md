# A message on the phone when something breaks

*Last edited 31 December 2026.*

*State: off. Waits for the owner turning alerts on, then a message on the real phone. If Apple refuses the contact address in atlas/push.py, choose another neutral one.*

## ALERT-01 v1

30 December 2026. From the plan to finish Atlas, which the owner approved on 30 December 2026: the phone tells when something breaks. Refines SERV-02. Owner acceptance is pending.

**Outcome.** The owner presses one button on an iPhone. From then on a problem that Atlas notices arrives there as a message, and so does its end.

**Starting point.** Code: 71539da905be. Atlas decides what is worth telling and writes it down as a notice. Nobody is told unless the page is open.

**Affected files.** atlas/push.py, atlas/alerts.py, atlas/app.py, atlas/index.html, verify.py, atlas/test_push.py, atlas/smoke_push.py, HOST.md.

**Exclusions.** No change to when something is told. No email, no text message, no other company's app or account, no message to a computer, no quiet hours, no answer from the message, no new dependency. Nothing about money, postings or places is ever sent.

1. PUSH-1. Readable by the phone alone. The words are encrypted for that phone by RFC 8291, checked with the example in that document, and signed by RFC 8292. The contact in the signature names neither the owner nor the private address.
2. PUSH-2. One place only. Messages go to Apple's push service over https and nowhere else, without following a redirect. Another address is refused when a device is added and again when sending.
3. PUSH-3. The right notices. A new notice is sent once to each device within a minute. Several at once are one message. One older than six hours is not sent, and turning alerts on sends none from before. A problem rings, and its end arrives silently.
4. PUSH-4. When sending fails. It is tried again after 1, 5 and 15 minutes and then each hour, for six hours. A phone that Apple no longer knows is taken off, and the page says so. A failure never holds up a check, a page or another device.
5. PUSH-5. Only the installed Atlas. Keys and devices are kept beside the database, in no backup, log or answer. A restored copy or a second Atlas sends nothing.
6. PUSH-6. Only the owner adds, removes or tests a device, five at most. Another sign-in gets 403.
7. PUSH-7. On the page. The card tells apart: not on the Home Screen yet, off, refused in the phone's settings, on, and stopped working, each with the next step. The notices say whether they were sent or are shown on the page only.
8. PUSH-8. Sizes. At 320, 390, 768 and 1440 pixels in both themes nothing scrolls sideways, and every control has a label and is at least 44 pixels high.

**Rollback target.** Turn alerts off on the card, which deletes the device, or revert the implementation commit. No record changes.
