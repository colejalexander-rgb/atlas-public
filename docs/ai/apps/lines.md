# Lines of code over time

*Last edited 2 January 2027.*

The rules of the graph on Development (LOC-01, built). It ranks nobody's productivity.

## What is counted

- Physical lines of Python, JavaScript, HTML, CSS, shell and PowerShell, tests included. Documentation, the lines of Markdown, is a hidden part of its own. Settings, data and records are not counted.
- [tools/loc.py](../../../tools/loc.py) places a file in an area by its path. One it cannot place fails tools/test_loc.py.
- Credit is an estimate by model, else provider, else Unknown. A line counts for the commit that wrote it, a removal for its merge's branch tip. Pull requests 1 and 2 are imports.
- History before the public copy is numbers in tools/loc-seed.json.

## Where the numbers come from

- The image build counts its checkout, with Git installed in a stage that is thrown away. It never stops for this: a failed count keeps the recorded figures and the page says so. A dead mirror holds it four minutes at most. Only the owner prunes the build cache.
- [The reader](../../../linux/changes_reader.py) counts main every ten minutes while atlas-public is listed, and runs nothing it fetched.
- It sends numbers, dates, model names and merge titles. Atlas takes them only from a sign-in that can only report, with live readings on, and keeps the last count in memory.

Work and usage, beside the graph, lists models by name with no ranking, by weeks from Monday (UTC) or months.
