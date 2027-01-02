# Burble's load boards

*Last edited 1 January 2027.*

*State: installed. Waits for a real board opened by the owner.*

Since 1 January 2027 the provider's owner has given permission, and [BURBLE-06](BURBLE-06.md) can show boards inside Atlas. Links stay as described here while its switch is off.

## BURBLE-04 v1

30 December 2026. Follows [BURBLE-03](BURBLE-03.md). Part of CONTINUITY-01, for roadmap G7. Requested by the owner on 30 December 2026. Owner acceptance is pending.

**Outcome.** The owner reaches the live load board of each kept drop zone from Atlas in one press. It opens as the provider's own page in a tab of its own. Atlas fetches, copies and shows nothing of it.

**Starting point.** Code: b03e249. Atlas keeps the boards in the owner's order, as `boards` in the Burble settings, and uses them only to list a drop zone however far it is. The older app shows the boards side by side through a proxy on its own server, and asks each board for its next load. Its source says why: a board needs a session cookie, and browsers do not send that cookie inside a frame on another site.

**Affected files.** The Burble part of the page, atlas/smoke_burble.py, burble/README.md, Human Read-Me/3-Your-Apps.md and the Complete-Guide copies, ROADMAP-STATUS.md.

**Exclusions.** No frame, no proxy, no request from Atlas to the provider, no reading of loads or names, so no next load beside a drop zone as in the older app, no several boards in one window. No new route, table, setting or permission. The security headers stay exactly as they are. The older app is not stopped or changed.

1. BOARD-1. Under Apps, Burble, Load boards stand the drop zones marked Always list it, in the saved order, each with one link. Example: two boards give two links, and a hidden drop zone that is a board is still there.
2. BOARD-2. A link is `https://dzm.burblesoft.com/jmp?dz_id=` and the drop zone's whole number, nothing else. The older app's display options had no effect by its own notes, so they are left out. No name, setting or text from the list can become part of an address.
3. BOARD-3. A link opens in a new tab that cannot reach Atlas's page and is not told where it was opened from. Atlas sends the provider nothing by itself: no request leaves until the owner presses.
4. BOARD-4. The tab says that the board is the provider's own page, opened outside Atlas, and that Atlas does not check it. It says that some drop zones have no public board, because Atlas cannot know which. Without boards it says how to add one. It works while weather fetching is off and without a home position.
5. BOARD-5. Each drop zone in the list also has the link when its row is opened, board or not.
6. BOARD-6. Only the owner's sign-in has it. At 320, 390, 768 and 1440 pixels in both themes nothing scrolls sideways, and every link has a name that says which drop zone it opens and is at least 44 pixels high.

**Rollback target.** Revert the implementation commit. Nothing is stored.

## Security look

| Way | What it means | Verdict |
|---|---|---|
| Proxy, as in the older app | Outside code would be handed out by Atlas's own computer. Under Atlas's address it could act as the owner, so it would need an address of its own. Atlas would copy the pages by machine and show them again | Not built |
| Frame inside Atlas | The provider's page would run beside Atlas's in a closed box, and Atlas's rule against frames would be opened for one address. By the older app's notes the board then gets no session and does not load, so the opening would buy nothing. Not tried again here | Not built |
| Link to the provider's page | A normal visit by the owner's own browser. No header changes | Built here |

The provider's [terms](https://www.burblesoftware.com/terms-of-use/), read on 30 December 2026, bar systematic or automated data collection and republishing without written consent. They let a person view pages, and say nothing about links or frames. The proxy, and asking each board for its next load, do what they bar. This is a reading by Claude and not legal advice.

The provider sees the owner's internet address and which board was opened, as with any visit. It is not told that Atlas was used.

## Decision for the owner

- **Ask the provider for written consent?** Boards side by side inside Atlas, and the next load beside each drop zone, need it. With a yes, they still need a spec of their own and an address apart from Atlas's. Until then boards open in tabs.
