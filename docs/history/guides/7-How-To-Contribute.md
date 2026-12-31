# How to contribute without coding

*Last edited 31 December 2026.*

> **History.** Replaced on 31 December 2026 by the [five current pages](../../../Human%20Read-Me/README.md).

This page shows how to turn an idea or a problem into a finished change, what your part is, and how to stay safe on GitHub.

Your most useful contributions are clear descriptions, honest reactions to demonstrations, and decisions. Assistants such as Claude and ChatGPT write the code.

## Describe an idea or a bug

Copy this into a chat with an assistant and fill it in. Short answers are fine. "I don't know" is a useful answer too.

    What I want or what went wrong:
    Why it matters to me:
    Where I see it (app and page):
    What happens today:
    What should happen instead:
    One example with made-up details, and the exact answer I expect:
    What this should NOT do or change:
    How I will know it is done:

For a bug, add what you clicked, the date and time, and a screenshot without private details.

The example with an exact answer matters most. It leaves no room for guessing.

### A worked example

This is how the Job Search follow-up feature could have been asked for:

> **What I want:** See which follow-ups are late and which are due today.
> **Why it matters:** One combined list makes me open every job to check.
> **Where I see it:** Atlas, Apps, Job Search.
> **What happens today:** Everything due is in one list.
> **What should happen instead:** Two groups, Overdue and Due today.
> **One example:** Today is 28 December. Three jobs have follow-ups on the 27th, 28th and 29th. I expect one overdue, one due today, and the third in neither group.
> **What this should not do:** Send messages, set reminders or use real applications.
> **How I will know it is done:** The page shows those two groups, and no job is in both.

An assistant turned the agreed idea into a [spec](../../../process/specs/JOB-02.md), a written agreement about what will be built. Read its "Outcome" and "Exclusions" parts to see how close they are to plain words.

## What happens to your idea

A small fix is lighter: the assistant makes it, tests it and describes it in a few lines. A large or risky change takes all of these steps. [The rule](../../../DEVELOPMENT.md#small-changes-and-large-ones) says which is which.

1. **Agree.** The assistant writes the spec with numbered checks, before any code. You read the outcome and say yes, no or change this.
2. **Build.** The assistant works on a [branch](8-Glossary.md), a separate copy of the project, so the main version is untouched. Then it runs the automatic tests.
3. **Review.** A different assistant compares the result with the spec. The one that built it should not be its only judge.
4. **Accept.** You look at the demonstration and decide.
5. **Merge.** The change joins the main version on GitHub. You can do it, and you let Claude do it once every check passes. Large or risky changes also need a second review first.
6. **Hand off.** The assistant writes down what was done, what is unproven and what comes next.

The full rules are in [DEVELOPMENT.md](../../../DEVELOPMENT.md) and [AGENTS.md](../../../AGENTS.md). Most are habits that people must keep. GitHub does not enforce them, so it will let you merge something nobody reviewed.

| You decide | Assistants do |
|---|---|
| What is worth building, and what is not | Ask questions and write the spec |
| Whether a demonstration is accepted | Build, test and fix |
| Any merge you want to keep for yourself | Review each other's work. Claude also merges once every check passes |
| Anything on a real device or account | Explain steps and read results you paste |
| Any spending, and any use of real data | Report what is unproven |

## Read a pull request

A pull request is a proposed change waiting for your yes. On GitHub, open the **Pull requests** tab and choose one.

- **Conversation** has the summary and comments. Start here.
- **Commits** lists the saved steps.
- **Files changed** shows the edits. Green lines were added and red lines were removed.

Before merging, check:

- [ ] I understand the outcome in one sentence. If not, ask for a plainer summary.
- [ ] The change does what I asked, and lists what it left out.
- [ ] The tests are reported as passing on the newest commit, and skipped tests are explained. GitHub runs them itself, including the ones that open Atlas in a web browser.
- [ ] Someone other than the builder reviewed it, or it says plainly that nobody has.
- [ ] I have seen the demonstration, if there is something to see.
- [ ] "Files changed" has no passwords or personal details, and no files that seem unrelated.
- [ ] GitHub reports no conflicts, and older pull requests it depends on are merged first.

Not sure? Leave it open. Waiting does no harm.

**To merge,** click the small arrow beside the green button and choose **Create a merge commit**. Then click the button and confirm. Never choose squash or rebase. They rewrite the saved steps, and Atlas looks up each agreed spec by its original step.

Merging changes the code on GitHub, and it can reach the Atlas on your desktop within minutes. While automatic updates are on, your desktop installs it by itself when nobody uses Atlas, after a backup. Otherwise it waits for you to press **Pull from main**. A version that changes your data, Atlas's settings or a program on the computer always waits for that press.

## Edit one of these documents yourself

You can fix words in the `Human Read-Me` folder directly:

1. Open the file on github.com and click the **pencil** at the top right of the text.
2. Make your edit. Use **Preview** to see the result.
3. Click **Commit changes** and write a few words about what you changed.
4. Choose **Create a new branch** and start a pull request. Do not commit directly to `main`.
5. Click **Propose changes**, then **Create pull request**. Read it once more, and merge it as above.

Edit the numbered pages, not the two `Complete-Guide` files. Those are built from the pages, and GitHub's checks fail until they are built again. Ask an assistant to do that before you merge your edit.

For files outside this folder, ask an assistant. Some are checked word for word, and some have copies that must match.

## Prompts to copy

**Start a session.** The assistant needs access to Atlas on GitHub and, for personal context only, your private memory repository.

> Resume Atlas. In the GitHub repository, read README.md, AGENTS.md, DEVELOPMENT.md and process/MEMORY.md, and follow the start steps in MEMORY.md. If you cannot open something, tell me which one. Do not guess. Before changing anything, tell me in plain words what is finished, what is waiting for me, and the one next step you suggest, with sources and dates. Then wait for my answer.

**Ask for a change.**

> Here is my filled-in idea. Ask me what is unclear. Write a short spec with numbered checks and what is left out, and show me the outcome before you write code. Work on a new branch, use sample data only, run the tests and open a pull request. Do not merge it.

**Ask for a review, in the other assistant.**

> Review this pull request against its spec. You did not write it. Compare the whole change, rerun the key checks, and list problems by check number. Say what you could not check. Do not change or merge anything.

**End a session.**

> We are stopping. Push finished work to its branch and do not merge. Follow the closing steps in process/MEMORY.md and write a new dated handoff with the tested commit, what is proven, what is not, and one next action. Then tell me in five plain sentences what changed and what I need to decide.

## Never put these in GitHub

GitHub keeps every past version. Deleting a file later does not remove it from the history, and private does not mean safe.

- Passwords, access tokens, recovery keys, or any file named `.env`
- Real bank statements, pay details or tax papers
- Exports from your real apps, or copies of their databases
- Résumés, addresses, account numbers and health details
- Screenshots that show any of these

The same goes for descriptions and comments. Use invented names and amounts.

## When something goes wrong

- **You merged something bad.** Open that pull request and click **Revert**. GitHub prepares a new pull request that undoes it. Merge that one. This brings back code, not data.
- **A password or token got into GitHub.** Change or cancel it first, straight away. Then ask an assistant to clean up.
- **GitHub reports a conflict.** Two changes touched the same lines. Ask an assistant to resolve it on the branch.
- **Something looks wrong in Atlas.** Press **Stop all work**. It stops new work. Note the time and what you saw.
- **An assistant claims something you doubt.** Ask, "Show me the evidence, and say whether it was sample data or real."
- **A step at home fails.** Use the "Stop if" and "Go back" lines for that step in [HOME.md](../../../HOME.md).

If you are lost, do nothing new. Paste the message you see into a chat, without private details, and ask what it means.
