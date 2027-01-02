# Lines of code over time

*Last edited 2 January 2027.*

The rules of the graph on Development (LOC-01, built). It shows how big Atlas is, what it is made of, who wrote it and when it moved. It ranks nobody's productivity.

## What is counted

- Physical lines of Python, JavaScript, HTML, CSS, shell and PowerShell, tests included. The total is code only. Documentation, the lines of Markdown, is a hidden part of its own. Settings, data and the owner's records are not counted.
- [tools/loc.py](../../../tools/loc.py) places a file in an area by its path alone. A test is Tests whatever it tests. An unplaced file shows as Not sorted yet, and tools/test_loc.py fails while one exists.
- Credit is an estimate by model, else provider, else Unknown, apart from tokens and cost. A merge to main counts with the credit of its branch tip. Pull requests 1 and 2 are imports. Rewrites and renames count as new work.
- History before the public copy is numbers kept in tools/loc-seed.json, joined at the import commit.

## Where the numbers come from

- **The image build** counts its checkout. Its first stage, thrown away afterwards, installs Git from Debian's package mirror into the pinned Python image. The build is handed only what .dockerignore names. It never stops for this: without Git or the full history it keeps the recorded figures and the page says so. A dead mirror holds it four minutes at most. The first download is about 35 MB and 120 MB of build cache. Running `docker builder prune` to free it is the owner's step.
- **The pull request reader** fetches main of colejalexander-rgb/atlas-public every ten minutes, over https without a key, into a bare copy, and counts it with the installed tools/loc.py. Only Git reads what it fetches: nothing is run or checked out. It does this only while that project is on the owner's list.
- It sends numbers, dates, model names and merge titles to `POST /v1/usage/code` with a sign-in that can only report. Atlas refuses them unless live readings are on, checks shape and size, and keeps the last count in memory only. The newer of it and the built count shows. A failure keeps the last count and its time, and after an hour the page says since when GitHub was not checked.

## The graph

One chart with views, ranges, zoom and a split by area or model. The legend is the filter. A count without areas or models still draws.

Checks: tools/test_loc.py, linux/test_changes_reader.py, atlas/test_usage.py, atlas/test_ui.cjs, atlas/smoke_fuel.py and the image job at GitHub.
