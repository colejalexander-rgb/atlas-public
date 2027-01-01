# Signing in with a passkey

*Last edited 31 December 2026.*

*State: installed.*

## SIGN-01 v1

29 December 2026. The owner asked for a sign-in to scan, or for the private network to be enough. After reading the trade-offs the owner chose a passkey: Face ID on the phone and Windows Hello on the desktop.

**Outcome.** The owner opens Atlas on the phone or the desktop and confirms with a face, finger or PIN. Nothing is typed or moved between devices, apart from a short code once per device.

**Why not the private network alone.** Tailscale can say which [user](https://tailscale.com/docs/features/tailscale-serve) or device is calling, not which program. Any program on the desktop, an agent included, would count as the owner. A program can also call the loopback port without Tailscale and write any header it likes.

**Starting point.** Code: main at f2e0928. Every request carries a key. The owner key can do everything. Other keys have scopes and can be revoked. The page keeps the key in memory only.

**Rules**

- Off until the owner sets `ATLAS_PASSKEYS=on` beside `ATLAS_TS_HOST`. Off, Atlas behaves as before.
- A passkey works for the private address only, over HTTPS. The address comes from the setting, never from a request.
- Adding a device needs a code made by the owner. It works once, for ten minutes, and dies after five wrong tries. A new code replaces the last one, and removing any device ends it.
- The device must verify the person each time. A challenge works once, for five minutes.
- Signing in gives the page a key of its own with the owner's rights. It ends after 12 hours, at Disconnect, when its device is removed or when the switch is turned off. It is not kept in the browser.
- Atlas stores public keys and hashes. No secret goes in the audit log or the request record.
- Agents and scripts keep their own scoped keys. The owner key stays, as the way back in when a device is lost.
- A restored copy knows no device, code or signed-in page.

**Limits.** A program that already runs as the owner on the desktop can read the page or control Docker. A passkey does not protect against that. Apple may copy a passkey to the owner's other Apple devices.

- Another device on the private network can fill up the waiting challenges or use up a code's tries. That blocks a sign-in for a while and lets nobody in. The owner key still works.
- Any program on the desktop can make Windows Hello ask. The owner approves only what the owner just started.
- Whoever holds an open code can add a device, so a code is treated like a key.
- Changing the owner key leaves added devices in place. They are removed on their own.

**Affected files.** A new atlas/passkeys.py with atlas/test_passkeys.py and atlas/smoke_passkeys.py, atlas/core.py, atlas/app.py, atlas/recovery.py, atlas/index.html, atlas/compose.yaml, atlas/requirements.txt, verify.py, HOST.md and the Human Read-Me.

**Exclusions.** Passkeys with fewer rights, sign-in for other people, public access.

1. SIGN-1. A device is added with a code and then signs in, with the person verified both times. Test: atlas/smoke_passkeys.py with a simulated device.
2. SIGN-2. A used, old, unknown or foreign challenge, another site, an unverified person, an unknown or removed device and a changed signature are each refused. Test: atlas/test_passkeys.py.
3. SIGN-3. A used, old, replaced or wrong code adds nothing, and five wrong tries end it. Test: atlas/test_passkeys.py.
4. SIGN-4. An ended, old or removed sign-in is locked out at the next request, also in a restored copy. Removing a device ends an open code. Disconnect ends the sign-in at Atlas, not only in the page. Test: atlas/test_passkeys.py and atlas/smoke_passkeys.py.
5. SIGN-5. Switched off, or without a private address, every passkey request is refused and the page offers nothing. Switched on again, earlier sign-ins and codes stay ended. Existing keys work the same either way. Test: atlas/test_passkeys.py and atlas/smoke_passkeys.py.
6. SIGN-6. Codes, keys and challenges are absent from the audit log and the request record. Test: atlas/test_passkeys.py.

**Before use.** An independent second review, a rehearsal with sample data on the real phone and desktop, and the owner's yes to switch it on.

**Rollback target.** Leave the setting empty and sign in with a key. New tables are only added, so the older version still opens the database.
