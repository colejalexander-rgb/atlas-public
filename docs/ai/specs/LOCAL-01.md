# A model on the desktop

*Last edited 2 January 2027.*

*State: off. Waits for the owner's yes to the setup on the desktop, then the trial.*

## LOCAL-01 v1

2 January 2027. [Issue 226](https://github.com/colejalexander-rgb/atlas-public/issues/226), batch L2 of issue 242, the sprint the owner queued. Large: a program that listens on the desktop, and private text. Starts at 0506c823.

**Outcome.** While a switch in Atlas is on and the desktop is awake, the chat offers "My PC". Text written there goes to the desktop and to no other AI.

**Reuse.** llama.cpp's server (MIT) runs Qwen4-35B-A3B (Apache 2.0), compressed to fit the card. It takes a key and frees the card when idle. Ollama's server asks for no key.

1. LOCAL-1. Off at first and in a restored copy. Off, no model server runs and nothing is sent. Stop all work also stops it.
2. LOCAL-2. The address and key are settings of the installed copy: only a Tailscale address with a port, and a key of at least 32 characters. No page or report gives either.
3. LOCAL-3. Only the owner switches and chats. The desktop's sign-in has `report` alone. A report counts for a minute.
4. LOCAL-4. A chat holding a message for My PC is never sent to another AI. The model has no tools and starts no work.
5. LOCAL-5. The helper starts the server only on a Tailscale address with a key. It stops it for a game, when it cannot tell, when not wanted and after five minutes without Atlas. It waits five quiet minutes after a game.
6. LOCAL-6. A game is: Steam names one, a program holds the whole screen, or others use half the card's 3D engine on two looks. No program's name leaves.
7. LOCAL-7. ChatGPT still needs `ATLAS_CHAT=on`.
8. LOCAL-8. The setup takes only files with the expected checksum and plain addresses, keeps key and sign-in private, lets only the server through the firewall and has a way back.

**Exclusions.** No agent uses the model. Atlas wakes no computer and changes no power setting. No pictures, files or web search. No stored record is sent to the model by Atlas.

**Rollback target.** Switch off, then revert. The new table stays unused. `Setup-Model.ps1 -Remove` takes the desktop's part away.

**Limits.** Whoever signs in to the desktop as the owner can read the key and the text. A game showing none of the three signs is not seen. Chats are in Atlas's backups. The second file, Q8_0, has no published benchmark.

## The trial

Made-up records only, with no game running. `install/model_trial.py` prints each figure.

| Measured | Passes at |
| --- | --- |
| First answer, loading included | 2 minutes or less |
| Speed | 20 tokens a second or more |
| A made-up private note summed up: 6 facts | all 6 |
| 12 made-up bank lines sorted | 11 or more |
| The model already in Ollama, same two tasks | noted beside it |
| A game started: state reads waiting, card memory free (Task Manager) | within a minute |
| Desktop asleep: the chat says why, the rest of Atlas works | yes |

If quality fails, run the setup once with `-Build IQ3_XXS` (2 GB more) and the trial again.

**Not proven.** The setup and helper have not run on Windows, no model has run on the desktop, and the server has not reached it.
