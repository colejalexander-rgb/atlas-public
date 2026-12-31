# Glossary

*Last edited 31 December 2026.*

> **History.** Replaced on 31 December 2026 by the [five current pages](../../../Human%20Read-Me/README.md).

This page explains the words you will meet in Atlas, in alphabetical order. Look a word up here instead of guessing. On github.com, press Ctrl and F to search the page.

## A

**Acceptance check.** One specific test that says whether a feature does what was agreed. It has an example, an expected answer and a way to verify it.

**Accepted.** You have looked at a finished change and said yes. It does not mean the change was merged or is running at home.

**Advisor.** An AI that answers a hard question a few times a week. Its answer is advice, and nothing acts on it. Both of Atlas's advisors are off.

**Allowance.** How much an AI plan lets you use before it makes you wait. Claude and ChatGPT count it by the week and by five hours.

**API.** The set of requests a program answers, so that other programs can use it. Atlas's own page gets everything it shows through Atlas's API.

**Assistant.** Claude or ChatGPT, helping you write, review or explain. An **agent** is something else: a helper inside Atlas with one job, listed on the Agents page. Some older documents mix the two.

**Atlas.** The whole project, its GitHub repository and the private web page that shows apps, work and home status in one place.

**Attempt.** One try at a task in Atlas. Failed tries are kept in the history.

**Audit.** A careful check of finished work against what was agreed. In Atlas, the audit history is the list of what was done and by whom.

## B

**Backup.** A second copy of data, kept somewhere else. It only counts once you have restored it successfully.

**Baseline.** The version of the project that a change is compared with, usually the one holding the agreed spec.

**Branch.** A separate line of work in the project. Changes on a branch do not affect `main` until they are merged.

**Bridge.** The Atlas part that carries finished shifts from GigCheck to Finance without counting any twice.

**Brief.** The Atlas Project Brief, a GitHub Markdown file with the project's reviewed decisions. Only one chosen writer updates it.

**Browser check.** An automatic test that opens Atlas in a real web browser and clicks through it.

## C

**CI.** Short for continuous integration: tests that GitHub runs by itself on each change. It runs for Atlas since 28 December 2026, and since 29 December it also runs the tests that open a web browser.

**Clone.** To download a repository with its whole history, using Git. A ZIP download has the files without the history.

**Commit.** One saved step in the project's history, with a short note about what changed. Each has its own long ID made of letters and numbers.

**Compose.** A part of Docker that starts one or more containers from a settings file, so nobody has to remember the details.

**Conflict.** Two changes touched the same lines, so someone must choose which to keep.

**Container.** A sealed box in which a program runs with everything it needs, apart from the rest of the computer.

**Credential.** Anything that proves who you are to a computer, such as a password, token or key. Never put one in GitHub.

**CSV.** A simple file for tables, with commas between the columns. Excel can open it.

## D

**Database.** An organized file where a program keeps its records. Atlas has one, called atlas.db.

**Deploy.** To put a version of software where people really use it. Atlas is on your desktop, but it does not replace any older app yet.

**Desktop.** In this project, your main Windows computer, not the background of its screen.

**Deviation.** A difference between what was agreed and what was built. It must be written down, and you decide whether to accept it.

**DHCP.** The way a router hands out addresses to devices. A DHCP reservation gives one device the same address every time.

**Disk encryption.** Scrambling a disk so it cannot be read without a password. It also stops a computer from restarting by itself, so it is a choice.

**DNS.** The internet's address book. It turns a name such as example.com into the number that computers use.

**Docker.** The free program that builds and runs containers. The version for Windows is called Docker Desktop.

## E

**Endpoint.** One address inside an API that answers one kind of request.

**Exit code.** A number a command leaves behind when it finishes. Zero usually means it worked.

## F

**Funnel.** A Tailscale feature that opens a page to the whole internet. Atlas must never use it.

## G

**Gate.** A check that must pass before you go on. The `verify.py` test groups are gates too. A hard gate in [HOME.md](../../../HOME.md) must never be skipped.

**Git.** The program that keeps the history of a project's files.

**GitHub.** The website that stores the Atlas repository and shows its pull requests.

## H

**Handoff.** A short dated note that lets the next assistant or session carry on. It gives the evidence, the limits and one next step.

**Hash or checksum.** A short fingerprint worked out from a file. If two copies have the same fingerprint, they are the same.

**Home Assistant.** A free program for controlling lights and other home devices. Atlas has practice scenes for it, but it has never been started here.

**HTTPS.** The protected way to load a web page, shown by a padlock or a similar sign in the browser.

## I

**Identity.** A named sign-in for one person, device or program in Atlas. Each has its own token and can be cancelled alone.

**Image.** In Docker, the ready-made package a container starts from.

**Independent review.** A check of the work by someone other than the one who made it.

**Issue.** A page on GitHub that describes a wanted change or a problem. It holds a discussion, not code.

## J

**Jellyfin.** A free program that plays your own films on a TV. It would run on the desktop and has never been started here.

## L

**Lease.** A worker's time-limited right to do one task. If the worker stops responding, the lease runs out and the task can be tried again.

**Ledger.** A running list of money movements. Atlas also uses the word for its list of tasks and attempts.

**Linux.** A free operating system, the job Windows does on your desktop. Atlas can run on it too, which keeps a move possible.

**Live.** Running for real, with real devices or data. Atlas runs on your desktop and can keep your own records there, but it controls no real device and replaces no app yet. Compare "simulated".

**Loopback.** An address, 127.0.0.1, that a computer uses to talk to itself. Other devices cannot reach a page that is only on loopback.

## M

**main.** The official version of the project on GitHub. Changes reach it when you merge a pull request.

**Merge.** To add the changes from a branch to `main`. In Atlas, always choose "Create a merge commit".

**Migration.** Moving an app and its data from one computer to another, then proving that nothing was lost.

**Monorepo.** One repository that holds several related programs. Atlas is one.

## N

**NextDNS.** An outside service that blocks known advert addresses, chosen instead of a Pi-hole for now. It sees which names your devices look up. Atlas can show its counts, once that is set up.

## O

**Owner.** You. In Atlas, the owner's sign-in can approve, accept and stop work.

## P

**Package.** In Atlas, a folder that holds one app or tool, such as `jobs`. In Python, a ready-made piece of code by someone else.

**Passkey.** A way to sign in with Face ID or Windows Hello instead of a password. The secret stays on your devices.

**Pi-hole.** A free program that blocks known advert addresses for every device in the house. It has not been installed, because it needs a computer that is always on.

**Pinned version.** An exact version number written down on purpose, so that a rebuild gives the same result. Atlas pins its packages.

**Port.** A numbered door into a computer. Atlas uses port 8876. Two programs cannot use the same one.

**Portable.** Able to move to another computer. Atlas keeps its history in one file and its addresses in settings, so a backup can bring it back elsewhere.

**Portal.** The web page where you see everything in one place. Here, that is Atlas.

**PowerShell.** The Windows program where you type or paste commands.

**Prompt.** What you write to an assistant.

**Provider.** A company whose AI could do work through Atlas. Claude did one trial job on 30 December 2026, started by hand with your yes. Nothing else has run, and everything is switched off.

**Pull request.** A proposed change on GitHub, waiting for review and your decision. Often shortened to PR.

**Python.** The language most of Atlas is written in, and the free program that runs it.

## Q

**Quarantine.** A separate folder where a new file waits until it has been checked.

## R

**README.** The first page to read in a folder.

**List of states.** The [page](../../../process/STATUS.md) that shows, for every feature, whether it is installed, switched off or for practice, and what it waits for. Built by a program.

**Relay.** What the Atlas web page was called until 30 December 2026. Older notes still use it.

**Release.** A version that was chosen and marked as ready to use.

**Repository.** The project's folder on GitHub, with all its files and their history. Often shortened to repo.

**restic.** The free program that encrypts the backups that go to Google Drive, once that is set up. They cannot be opened without the password. A second free program, rclone, carries them there.

**Restore.** To get data back from a backup. A restore test does this in a separate place, to prove it works.

**Revert.** To make a new change that undoes an earlier one. The history keeps both.

**Review.** See "Independent review".

**Rollback.** Going back to the earlier version after a problem. Code and data have to be taken back separately.

**Router.** The box that connects your home to the internet.

**Runway.** How long your cash lasts with the bills and income you know about.

## S

**Sample or synthetic data.** Made-up information used for testing. Pages that use it say so.

**Scope.** What something covers. For a feature, what is included. For a sign-in, what it is allowed to do, such as read only.

**SDR.** Short for software-defined radio, a small receiver controlled by a computer. The plan is to receive only, never to send.

**Serve.** The Tailscale feature that shows a page to your own devices only. Its opposite is Funnel.

**Server.** A computer or program that stays on and answers requests from others.

**Simulated.** Tried in software on made-up data. A simulated pass does not prove that it works on your devices.

**Skipped.** A test that did not run. It proves nothing, and it is not a pass.

**SMART.** A health report that most disks keep about themselves.

**Smart plug.** A wall plug that can be switched from a distance. None has been bought.

**Snapshot.** A picture of data at one moment, used to compare before and after.

**Spec.** Short for specification. The written agreement about what to build, what to leave out and how to check it.

**SQLite.** A small, free database that keeps everything in one file. Atlas uses it.

**SSH.** A protected way to type commands on another computer.

**Stale.** Too old to trust. Atlas marks old readings instead of showing them as current.

## T

**Tailscale.** A service that joins your own devices in a private network, wherever they are.

**Task.** One piece of work tracked in Atlas.

**Terminal.** A window where you type commands. PowerShell is one.

**Token.** A long secret code that works like a password for a program or a device. Never share one or put it in GitHub.

## U

**Ubuntu Server.** A version of Linux without a desktop picture or icons, only commands. The guide for a Linux computer uses it.

**Unverified.** Nobody has checked it yet. It may work or it may not.

**Updater.** A small program that installs a newer Atlas at the press of a button, or by itself. It keeps the version before, in case the new one does not work.

## V

**verify.py.** The script that runs all the automatic tests on a computer.

**Volume.** A storage place that keeps a container's data when the container is replaced. Removing a volume deletes that data.

## W

**Worker.** A program that takes a task from Atlas, does it and reports the result. For now they run a pretend AI.

**Worktree.** A second working folder for the same repository, so that a worker's changes stay apart from yours.
