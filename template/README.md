# Start a new project

*Last edited 31 December 2026.*

One command makes a small project that already runs and passes its own checks ([DEV-03](../process/specs/DEV-03.md)). It needs Python 3.12 and Git, and sends nothing anywhere.

    python template/new.py ../trip-log --name "Trip log" --outcome "See what each trip cost" --private

Run it in the Atlas folder. For a public project first set `ATLAS_PRIVATE_WORDS` to your private word list, so that no listed word gets into the first version. The new folder must lie outside Atlas. Choose `--public` when anyone may read the project, or `--private`.

| | Public | Private |
| --- | --- | --- |
| Who can read it | Anyone, also every old version | Only you |
| Checks | GitHub runs them for free on each pull request | You or your assistant run `python verify.py`. Atlas does not check private projects yet |
| GitHub refuses a merge with failed checks | Yes, after step 4 below | Only on a paid plan |

**What is in it.** A page that says whether its program runs, its tests, the agreed outcome (SPEC.md), the rules for assistants (AGENTS.md), your design directive (DESIGN.md) and the check for private text. Delete the page when the project is something else. Keep verify.py: GitHub and later Atlas run that one command.

## Public project

The project is only on the computer until step 2. Steps 1, 4 and 5 are the owner's.

1. At [github.com/new](https://github.com/new) make an empty repository. Choose Public. Add no README, .gitignore or license, because the project has its own files.
2. In the project folder run `python tools/private.py` with the private word list set. If it finds something, do not correct it, because the old version would be sent too. Delete the folder and make the project again. Otherwise connect and send it. Everyone can read it from now on:

        git remote add origin https://github.com/ACCOUNT/PROJECT.git
        git push -u origin main

3. Open Actions at GitHub. The run named Checks must be green.
4. Under Settings, Rules, Rulesets make a branch rule for the default branch and set it to Active. Restrict deletions, block force pushes, require a pull request with 0 approvals, and require the status check named `verify`.
5. In the settings allow pull requests from collaborators only, and see that secret scanning and push protection are on.
6. To see its pull requests in Atlas, add the project as in [HOST.md section 8](../HOST.md#8-show-your-real-pull-requests), last line of step 2.

## Private project

1. At [github.com/new](https://github.com/new) make an empty repository. Choose Private and add no files. This is the owner's step.
2. Send the project with the two lines above.
3. Atlas cannot show or check private projects yet. That is phase P3 of [DEV-01](../process/specs/DEV-01.md).

**From private to public.** Old versions become readable too. Make a fresh project with `--public`, copy the files over that should be seen, and run its check. Leave the old repository private.

## Change the template

The files are in template/files. A few have another name there, and new.py lists where each goes. The check for private text, the design directive and the versions of GitHub's actions are taken from Atlas when a project is made. Run `python -m unittest` in this folder after a change. Projects made earlier do not change.
