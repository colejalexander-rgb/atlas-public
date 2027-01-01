# Help and words

*Last edited 31 December 2026.*

## If something looks wrong

| What you see | What to do |
|---|---|
| The browser cannot open Atlas | Check that Tailscale is on and that the desktop is on and signed in to Windows. Then open Docker Desktop there |
| "Atlas cannot be reached", or a bar saying "this may be old" | Do not trust the figures. Wait a minute, then press **Refresh** on the bar. An update takes about half a minute |
| "Atlas was updated after this page was opened" | Press **Load the new page** |
| "Work has changed since", "Stale" or "Refresh first" | Something changed elsewhere. Refresh, look again, then repeat your action |
| "That went through. Only the page could not be refreshed" | Your action counted. Do not repeat it. Refresh |
| "Atlas did not answer" after you pressed something | Press the same button again without reloading. For most buttons it counts once |
| Status unknown | Something has not reported. The box says what |
| "Work is stopped by the owner" | **Stop all work** is on. Press **Resume work** when you are ready |
| "Database busy" | Wait a few seconds and try again |
| Something behaves strangely | Press **Stop all work**, note the time and tell an assistant |

When you ask for help, send the exact words on the screen or a picture without private details.

## Ask for a change

Tell an assistant, in your own words. These answers help most:

    What I want, or what went wrong:
    Where I see it (app and page):
    One example with made-up details, and the answer I expect:
    What must not change:

For a large change the assistant first writes down what will be built, and a second reader checks the result. Small fixes go faster. [DEVELOPMENT.md](../ai/DEVELOPMENT.md#small-changes-and-large-ones) says which is which.

You decide what is worth building, what counts as done, anything on a real device or account, and all spending. Assistants build, test, review and merge once every check has passed.

To hear from another AI, copy this into it:

> Review the main branch of the GitHub repository colejalexander-rgb/atlas-public. Claude wrote nearly all of it. Start with what could lose or leak data: install/desktop_backup.py, install/offsite_backup.py, install/updater.py and atlas/bank_merge.py. Tell me in plain words what is wrong, if anything, and what you could not test. Do not change or merge anything.

## Merge or undo a change yourself

1. Open the pull request on GitHub and read its first lines. Every check must have passed.
2. Press the small arrow beside the green button and choose **Create a merge commit**. Never squash or rebase, because Atlas looks up each agreement by its original step.
3. It can be on your desktop within minutes. See [Updates](3-At-Home.md#updates).

To undo it, open the same pull request and press **Revert**, then merge the new one. That brings back code, not data.

## Never put on GitHub, or in a chat

Passwords, tokens, keys and .env files. Bank statements, pay and tax papers. Exports of your apps, resumes, addresses, health details, and pictures that show any of these. Anyone can read this repository, and GitHub keeps old versions. If something gets in, change the password first and then ask an assistant to clean up.

## Words

- **Agent.** A helper inside Atlas with one job. An **assistant** is Claude or ChatGPT, helping you directly.
- **Allowance.** How much an AI plan lets you use in a week and in five hours.
- **Backup.** A second copy kept elsewhere. **Restore** means getting data back from it.
- **Branch.** A separate line of work. It changes nothing until it is merged.
- **Check.** An automatic test on GitHub.
- **Commit.** One saved step in the project's history.
- **Container.** A sealed box in which a program runs, apart from the rest of the computer.
- **DNS.** The internet's address book. **NextDNS** and **Pi-hole** block adverts there.
- **Docker.** The free program that runs containers.
- **GitHub.** The website that keeps the code and its history.
- **Handoff.** A short note that lets the next assistant carry on.
- **main.** The official version of the project.
- **Merge.** To make a proposed change part of main.
- **Owner.** You.
- **Passkey.** Signing in with Face ID or Windows Hello instead of a password.
- **Pull request.** A proposed change on GitHub.
- **Runway.** How long your cash lasts.
- **SimpleFIN Bridge.** The service through which Atlas reads your bank. It can only read.
- **Spec.** The written agreement about what to build and how to check it.
- **Tailscale.** The private network that joins your own devices.
- **Token.** A long secret that works like a password.
- **Worker.** A program that takes a job from Atlas and does it.
