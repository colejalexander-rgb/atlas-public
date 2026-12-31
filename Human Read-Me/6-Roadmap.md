# Roadmap

*Last edited 31 December 2026.*

This page shows where Atlas is going, in what order, and what is waiting for you.

## Where it is heading

One private page that you open on your phone or computer, which takes over from your older apps one at a time. The five goals, and what "finished" means, are in [GOALS.md](../GOALS.md).

The limits you set stay in place: no extra spending without your yes, existing apps and data stay safe, and essential home controls do not depend on AI.

## What is waiting for you

None of these is urgent.

| What | Why it matters | Time |
|---|---|---|
| Say yes or no to the next update of your desktop. You get one list of its steps in the project chat | [Everything built in the night to 31 December](5-Progress-So-Far.md#built-in-the-night-to-31-december-2026) is on GitHub only until then | About 5 minutes to read |
| Turn on alerts on your iPhone, if you have not yet: [HOST.md section 10](../HOST.md#10-alerts-on-your-iphone) | Atlas can then tell you when a backup, the bank or the job search stops | 5 minutes |
| Shut the desktop down for one night, when it suits you | It shows that everything missed catches up by itself | None of yours |
| Finish what is still open in steps 6, 7 and 9 of [HOME.md](../HOME.md). An assistant can guide you | No older app is replaced before step 7 has passed | About two hours, in parts |
| Answer the open rule questions, under [Waiting on a decision](../ROADMAP-STATUS.md#waiting-on-a-decision) | Each keeps its current behaviour until you say | A few minutes |

## Ready, and off until you say yes

Each of these is built and does nothing yet. You can take them one at a time, or leave them. They come after the next update, because the desktop does not have them before it.

| What | What it gives you | What it needs from you |
|---|---|---|
| [An email when the desktop is off](../HOST.md#11-an-email-when-this-computer-is-off) | You hear of it by day after about 20 minutes. A night off stays quiet | A free account at Healthchecks.io |
| [An encrypted copy in Google Drive](../HOST.md#an-encrypted-copy-in-google-drive) | A copy that nobody can read who gets into your Google account. The one there now is not encrypted and stays until you say otherwise | A new password that only you keep, and a Google connection of your own |
| [AI allowance read by itself](../HOST.md#14-read-the-ai-allowance-by-itself) | The fuel gauge knows how much of your week is left, without typing | Your yes. It reads four figures and no sign-in file |
| [NextDNS counts](../HOST.md#12-show-what-nextdns-blocked) | Lookups and blocked names on the Network page | Your yes and a key |
| [LinkedIn and Indeed](../HOST.md#new-job-postings) | The two sites that only your older Job Search app reads today | To switch it on as a trial, a step of its own after an update that contains it |
| [Atlas updating itself](../HOST.md#13-stay-on-the-newest-main) | A newer version at the press of a button, or by itself | Your yes to install it, and another to let it run by itself. It comes with the update after the next one, and its first use on Windows is a trial |
| [Surplus auctions](2-Using-Atlas.md#apps) | A second income experiment to look at | A free key, typed into its page |

The chat with ChatGPT, the two advisors and real AI agents are off too. Each needs a sign-in and your own written yes.

## Optional, whenever you like

- See the first Job Search demonstration and say yes or no: [HOME.md, line B](../HOME.md#b-see-the-job-search-demo).
- Test whether each assistant can pick up the work: [HOME.md, line A](../HOME.md#a-can-each-assistant-pick-up-the-thread).
- Have the browser checks run on your computer. They pass on Linux but have never run on Windows.
- Ask ChatGPT for a second opinion. The assistant that wrote a fix should not be the only one to check it. A request to copy:

> Review the main branch of the GitHub repository colejalexander-rgb/atlas-public. Claude wrote nearly all of it, and so far only Claude has checked the newest parts. Start with what could lose or leak data: install/desktop_backup.py, install/offsite_backup.py, install/updater.py and atlas/bank_merge.py. Also confirm that the three problems you found earlier stay fixed: the backup drive check, private Google links, and an old approval coming back. Tell me in plain words what is wrong, if anything, and what you could not test. Do not change or merge anything.

## The order

There are seven milestones. Each is done only when you can see the result yourself. No dates are promised.

| Milestone | On 31 December 2026 |
|---|---|
| 1. **Safe to rely on.** You can get everything back, even without this computer | Built and on your desktop. A night off, sleep and wake are still to be tried |
| 2. **Useful every day.** You use Job Search and Finance in Atlas instead of the older apps | Built. The newest pages come with the next update. Then one normal week decides |
| 3. **Tells you when something breaks**, on your phone | Alerts are on your desktop, and you turn them on from the iPhone. The email for a desktop that is off is ready and not set up |
| 4. **Older apps retired**, one at a time, Job Search first | Not started. It follows milestone 2 |
| 5. **Agents do real work**, inside limits you set | One trial job ran, started by hand. The first two agents are built and work with the pretend AI only |
| 6. **Home and network.** One lamp, and ad blocking | Nothing is connected. NextDNS is chosen for ad blocking |
| 7. **An income experiment** with a clear answer, on paper first | The page is built. No real item has been looked up |

[The roadmap](../ROADMAP-STATUS.md#what-is-next) has the current work, and [its milestone table](../ROADMAP-STATUS.md#milestones) says when each is done. What has been proved on your own desktop is in your private notes.

## Decisions that can wait

Each has a safe default, so doing nothing is fine. The full table is in [HOME.md](../HOME.md#decisions).

| Decision | If you do nothing |
|---|---|
| Which app moves first. The plan says Job Search | None moves |
| How GigCheck and Finance should set money aside for tax. They differ today | Both stay as they are, on sample data only |
| Whether to buy anything, such as a plug or a lamp | Nothing is bought |
| Whether to let a real AI service work through Atlas | It stays off |

## Where this comes from

The technical status is in [ROADMAP-STATUS.md](../ROADMAP-STATUS.md). Use the GitHub project brief for current decisions. Older wording is kept in [docs/history](../docs/history/ROADMAP-2026-12-28.md).
