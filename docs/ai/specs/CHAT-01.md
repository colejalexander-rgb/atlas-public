# One chat for more than one AI

*Last edited 31 December 2026.*

*State: off. Waits for the owner's own sign-in and one made-up message. Claude waits for Anthropic.*

## CHAT-01 v1

30 December 2026. The owner asked for one private conversation in Atlas that can move between ChatGPT and Claude (issue 120). A feasibility check found an official route for ChatGPT and an open question for Claude. The owner then approved building the real thing, without a demonstration on a pretend AI first.

**Outcome.** The owner signs in with ChatGPT once, writes in Atlas and gets answers that the ChatGPT plan covers. The conversation is kept in Atlas. This is the part behind the page. The page is CHAT-02.

**Starting point.** Code: main at f867887. No part of Atlas calls an AI service. The two providers for agents run a pretend program only, and that stays so.

**How ChatGPT is reached.** By [Sign in with ChatGPT for open source and local apps](https://developers.openai.com/siwc/token-sharing-open-source), as read on 30 December 2026. The browser goes to OpenAI and comes back to Atlas at 127.0.0.1, so signing in happens on the computer that runs Atlas. After that the phone can use the chat too.

**Rules**

- Off until the owner sets `ATLAS_CHAT=on`. Off, every chat request is refused and nothing leaves Atlas.
- Only the owner reads, writes or signs in. Agents and limited sign-ins get nothing from a chat.
- A chat has no tools. It cannot run a program, open a file, start a job or give an agent work.
- The owner chooses the AI and the model for each message. Atlas never changes to another AI, model or way of paying by itself.
- A message sends the whole conversation to the chosen AI, including what another AI answered. An answer that was tried again counts once, in its newest form with text. What does not fit is refused, never cut off silently.
- One answer is written at a time. The same request sent twice makes one turn. Atlas never repeats a turn by itself. The owner presses Try again.
- Stop ends an answer at once and keeps what was written. The stop for everything also ends it and holds back new messages.
- Only OpenAI's own sign that the answer is complete counts as done. An answer cut off by an error or a restart is marked so and keeps its text.
- A used-up allowance, a refused account or anything about payment pauses ChatGPT, for the chat and for agents alike. Only the owner resumes. Only the pause is shared: the switch beside it is for agents. No reset time is guessed, and what is left of the allowance is shown as unknown.
- A message from the owner that looks like it holds a password or key is refused before it is stored. Answers are not checked for that.
- A slow or silent OpenAI holds up the chat only, never the rest of Atlas.
- Whether a message may go is checked again right before it leaves.
- The sign-in is kept in a file of its own beside the database, readable by Atlas only. It is not in the database, the backups, the audit log, the request record, an answer from Atlas or the server's log. A restored copy has to sign in again.
- Signing out ends the sign-in here and then at OpenAI. If OpenAI could not confirm it, Atlas says so, also when asked again.

**Claude.** Listed as off, with the reason. It is not built until Anthropic confirms that a private app for one person may use the Claude plan this way. The conversation is kept in a form that does not depend on the AI, so it can be added without changing what is stored.

**Limits.** Whoever can read Atlas's storage on the desktop can read the sign-in and the conversations. Backups hold the conversations. A deleted chat stays in older backups. Signing in again without signing out first may leave the earlier sign-in valid at OpenAI until it runs out. ChatGPT's settings can end it. Atlas cannot see whether OpenAI counted a message against the plan or against credits. Credits are off for apps unless the owner turns them on at OpenAI.

**Affected files.** New atlas/chat.py and atlas/chatgpt.py with atlas/test_chat.py and atlas/test_chatgpt.py, atlas/app.py, atlas/core.py, atlas/recovery.py, atlas/requirements.txt, atlas/compose.yaml, atlas/ACTIVATION.md, SPEC.md and the Human Read-Me.

**Exclusions.** The page, Claude, pictures and files, web search, automatic choice of AI, import of older chats, agents that use this sign-in.

1. CHAT-1. Off, or asked by anyone but the owner, every chat request is refused and nothing is sent. Test: atlas/test_chat.py.
2. CHAT-2. A message and its answer are stored, a second message sends the whole conversation, and a turn repeated by the same request happens once. Test: atlas/test_chat.py.
3. CHAT-3. Stop, the stop for everything, a restart, an error and an unfinished answer each leave the text and say what happened. None is shown as done or repeated by Atlas. Test: atlas/test_chat.py.
4. CHAT-4. A used-up allowance, a refused account and a payment answer pause ChatGPT for chat and agents, nothing more is sent, and only the owner resumes. Test: atlas/test_chat.py.
5. CHAT-5. A sign-in with a wrong, old or used state, another account, a missing permission, or an identity that is unsigned, foreign, old or for someone else is refused. Test: atlas/test_chatgpt.py.
6. CHAT-6. The sign-in is renewed once however many ask, survives a restart, and ends at sign-out. Test: atlas/test_chatgpt.py.
7. CHAT-7. No key, code or message text is in the audit log, the request record or the server's log, and no key or code is in the database. Test: atlas/test_chatgpt.py and atlas/test_chat.py.

**Before use.** An independent second review. Then the owner switches it on, signs in and sends one made-up message while watching ChatGPT's own usage page. No private text before that.

**Rollback target.** Leave the setting empty. New tables are only added, so the older version still opens the database. Access can also be ended in ChatGPT's settings.

## Changed since by ADVISE-01

One exclusion above no longer holds: an advisor may use this sign-in, behind its own switch and the owner's stored agreement. Signing out ends that agreement too. See [ADVISE-01](ADVISE-01.md). The chat itself is unchanged.
