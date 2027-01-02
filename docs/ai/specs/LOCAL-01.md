# A model on the desktop

*Last edited 1 January 2027.*

*State: off. Waits for the setup on the desktop and a trial on made-up records.*

## LOCAL-01 v1

1 January 2027. The owner asked for the server to use the desktop's graphics card for a local model when the owner wants it, and left the design to Claude ([issue 226](https://github.com/colejalexander-rgb/atlas-public/issues/226)). Owner acceptance is pending.

**Outcome.** While a switch in Atlas is on and the desktop is awake, the chat offers "My PC". Text written there goes to the desktop and to no other AI.

**Starting point.** Code: c9b8349. The chat ([CHAT-01](CHAT-01.md)) knows one AI that answers, ChatGPT. Nothing of Atlas runs a model.

**Reuse.** llama.cpp's server (MIT) runs the model, takes a key, speaks the common chat interface and frees the card when idle. The model is Qwen4-35B-A3B (Apache 2.0), compressed to fit the card. Ollama was considered: its server asks for no key. Atlas adds only the part that starts and stops the server and the chat's third way.

**Rules**

1. LOCAL-1. Off at first, and off again in a restored copy. Off, no model server runs and nothing is sent to the desktop. Stop all work also stops it. Test: atlas/test_local_model.py.
2. LOCAL-2. The address and key are settings of the installed copy. Atlas takes only a Tailscale address with a port, and a key of at least 32 characters. No page or report gives either. Test: atlas/test_local_model.py.
3. LOCAL-3. Only the owner switches and chats. The desktop's sign-in has the `report` scope and can only say how the model is and hear whether it is wanted. A report counts for a minute. Test: atlas/test_local_model.py.
4. LOCAL-4. A chat that holds a message for My PC stays there: Atlas refuses to send it to another AI. A chat that started elsewhere may move to My PC. The model has no tools and starts no work. Test: atlas/test_local_model.py, atlas/smoke_local.py.
5. LOCAL-5. The helper starts the server only on the desktop's Tailscale address and with a key. It stops it when a game runs, when it cannot tell, when Atlas does not want it and when Atlas has been silent for five minutes. After a game it waits five quiet minutes. Test: install/test_model_host.py.
6. LOCAL-6. A game is any one of: Steam names a running game, a program holds the whole screen, or other programs use half of the graphics card's 3D engine on two looks. Only the state reaches Atlas, never a program's name. Test: install/test_model_host.py.
7. LOCAL-7. ChatGPT still needs `ATLAS_CHAT=on`. Setting up the desktop's model does not switch it on. Test: atlas/test_local_model.py.

**Affected files.** atlas/local_model.py, atlas/chat.py, atlas/app.py, atlas/core.py, atlas/recovery.py, the chat and Settings page parts, atlas/compose.yaml, atlas/compose.rebuild.yaml, install/model_host.py, install/model_trial.py, their tests and the guides.

**Exclusions.** No agent uses the model. Atlas wakes no computer and changes no power setting. No pictures, files or web search. No download of anything but the model and its server.

**Rollback target.** Switch off, then revert. The new table stays unused. HOST.md section 17 removes the desktop's part.

**Limits.** Anyone who can sign in to the desktop as the owner can read the key and the text the model is given. A game that shows none of the three signs is not seen. The text is kept in Atlas's database and its backups like other chats.

**What is not proven.** The helper has not run on Windows, no model has run on the desktop, and the server has not reached the desktop.
