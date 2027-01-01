# Tighter limits after the move to the server

*Last edited 1 January 2027.*

*State: development. Waits for the install on the server.*

## SAFE-06 v1

1 January 2027. Requested by the owner: a security review of Atlas on its server, and fixes for what it finds. Owner acceptance is pending.

**Outcome.** What arrives from outside, from an agent or from another account on the server can do less. The owner sees no change in daily use.

**Starting point.** Code: 5d0a843.

**Exclusions.** No new feature, table or dependency. Sign-in stays by passkey. The Drive copy stays as it is. Rows already stored are not changed.

**Affected areas.** The updater and the server guides, the agent jobs and sender, the page and its headers, the job and bank readers.

1. HARD-1. An update that brings in settings from outside the checkout, or changes how Atlas's image or GitHub's checks are made, waits for the owner.
2. HARD-2. Python packages of the images are installed only when their content matches the recorded hashes.
3. HARD-3. A copy of the database with triggers or views is not restored.
4. HARD-4. The server's timers are not set up while the settings file with the owner key is open to other accounts.
5. HARD-5. An agent's change that adds instructions or start-up settings for an assistant is neither accepted nor sent.
6. HARD-6. The words given to an agent are not visible in the server's list of running programs.
7. HARD-7. A very long line in a change takes no noticeable time to check.
8. HARD-8. No draft is made while the owner's name is not filled in.
9. HARD-9. A page that opened Atlas holds no handle on it, and a link to evidence shows its host.
10. HARD-10. Text from job sites loses invisible and direction-changing characters, and an answer built to fill memory is refused.
11. HARD-11. An address of an employer's site that stands for a private one is refused, and the connection goes to the address that was checked.
12. HARD-12. An answer from the bank or Apple cannot unpack to more than its limit.
13. HARD-13. Only a signed-in request counts as an open page, and refused requests without a sign-in cannot grow the record without end.

**Rollback target.** Revert the merge. No data is migrated.
