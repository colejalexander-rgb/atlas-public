# The chat's page

*Last edited 31 December 2026.*

*State: off. Waits for the owner's own sign-in and one made-up message.*

## CHAT-02 v1

30 December 2026. The page for CHAT-01, which holds the rules. The owner asked for one conversation on the desktop and the phone, and approved building it.

**Outcome.** A section called Chat where the owner signs in with ChatGPT, picks a model, writes and reads. It works with one hand on the phone and with the keyboard on the desktop.

**Starting point.** The page after CHAT-01 is merged. Nothing on it shows a chat yet.

**Rules**

- The section exists only for the owner and only while the chat is switched on. Then it takes the place of Home in the phone's bottom bar, and Home moves behind More.
- The page says that ChatGPT's plan pays, that what is left is unknown, and links to ChatGPT's own usage page. It says before the first message that the whole conversation goes to the AI that is picked.
- Signing in opens OpenAI's page. The page says that this works on the computer that runs Atlas, and notices by itself when it is done.
- Each answer names its AI and model. One that was stopped, cut off or failed says so in words beside its text, with Try again.
- An answer grows while it is written, with Stop in reach. Closing the page or locking the phone does not end it.
- What was typed is not lost by a refresh, a refused message or a look at another section. Atlas keeps no draft.
- A paused ChatGPT says why, with Resume. Claude is shown as off, with the reason.
- Text from an AI is shown as text. It is never run or turned into a link, picture or page.
- Deleting a chat asks once more first, and says that older backups keep it.
- Signing out of Atlas removes every conversation from the page.

**Affected files.** atlas/index.html, a new atlas/smoke_chat.py, verify.py, HOST.md, SPEC.md and the Human Read-Me.

**Exclusions.** Search in chats, renaming, pictures, files, voice, formatted text beyond blocks of code.

1. CHAT-8. Switched off, or for a limited sign-in, no Chat section exists. Test: atlas/smoke_chat.py.
2. CHAT-9. Sign in, send, watch the answer grow, stop, try again, go on, delete and sign out, on a desktop and a phone width against a pretend OpenAI. Test: atlas/smoke_chat.py.
3. CHAT-10. A pause, a failed answer, an unfinished answer, a signed-out account and hostile text each show what the rules say. Test: atlas/smoke_chat.py.
4. CHAT-11. The page fits without sideways scrolling at 360, 390, 768 and 1440 in both themes, the composer stays in reach, and typed text survives a refresh. Test: atlas/smoke_chat.py.

**Rollback target.** Leave the setting empty, and the section is gone.
