# Advisors that are asked rarely

*Last edited 31 December 2026.*

*State: off. Waits for a private word list on the installed copy and the owner's agreement.*

## ADVISE-01 v1

30 December 2026. The owner asked for expert advisors that are used sparingly, and for the ChatGPT one to work automatically. Refines CHAT-01, CREW-01 and TEAM-01. Changes one exclusion of CHAT-01: an advisor may use its sign-in. Owner acceptance is pending.

**Outcome.** The owner or an agent asks one hard question. Fable or Astra answers it in a few sentences, without anyone copying text, and never more often than the owner allows.

**Starting point.** Code: b03e249c240c. The chat can use the owner's ChatGPT plan and is off. No agent can ask another one.

**Rules**

- The owner switches each advisor on separately. The switch for ChatGPT says in plain words that Atlas will then ask by itself, and stores when that was agreed to.
- An advisor has no tools and changes nothing. Its answer is advice to whoever asked, and is never carried out as an instruction.
- Only the question and named files of a public project are sent. No note, record or memory.
- Only the plan the owner already has. Used up means wait.

**Affected files.** New: atlas/advisors.py, test_advisors.py, smoke_advisors.py. Changed: atlas/loop.py, chat.py, recovery.py, app.py, index.html, HOST.md, process/specs/CHAT-01.md.

**Exclusions.** No conversation, no follow-up question by itself, no web search, no private project, no Codex, no GitHub job. No real provider until the owner's own yes.

1. ADV-1. Limit. Each advisor answers at most the owner's number of questions a week, two for Fable and one for Astra at first. The count is taken before sending and holds after a restart, a restore and two requests at once. Test: atlas/test_advisors.py.
2. ADV-2. Asked by itself. A question arises only from the owner, a third failure in a row, a finished large design, or a marked line in a result. The same cause asks once. Test: atlas/test_advisors.py.
3. ADV-3. What is sent. Question and files are stored and shown exactly as sent, at most 60,000 characters. A file outside the public project, a secret or a private word stops the question before anything is sent. Test: atlas/test_advisors.py.
4. ADV-4. Agreement. Without the owner's stored agreement, or signed out, nothing is sent to ChatGPT. Signing out or switching off ends it. A restored copy has neither. Test: atlas/test_advisors.py and test_recovery_tables.py.
5. ADV-5. Allowance. A used-up plan, a refused account or a payment answer stops the advisor and is shown. Nothing is repeated by itself after an unclear end. Test: atlas/test_advisors.py.
6. ADV-6. Fable's stand-in. When Fable's limit or the reserve is reached, the question waits or goes to Opus as the owner chose. The answer names the model that gave it. Test: atlas/test_advisors.py.
7. ADV-7. Use of the answer. The asker gets the answer as a file marked as advice. An answer that contains orders starts no job, approves nothing and changes no setting. Test: atlas/test_advisors.py.
8. ADV-8. On the page. Asking, questions left, waiting, failed and answered are clear at 320, 390, 768 and 1440 pixels in both themes. Test: atlas/smoke_advisors.py.

**Rollback target.** Switch both off, sign out of ChatGPT, then revert the implementation commits. Questions stay stored.
