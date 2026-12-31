# {{atlas:name}}

*Last edited 30 December 2026.*

{{atlas:outcome}}

This is a start from the Atlas template. It has one page and no data yet.

## Use it

Python 3.12 or newer is all it needs.

1. Run `python app.py`.
2. Open http://127.0.0.1:8000 on the same computer.
3. Stop it with Ctrl+C.

## Check it

`python verify.py` runs every check: the tests, private text, blanks that were not filled in and the date in each document.

## What is where

| File | What it holds |
| --- | --- |
| [SPEC.md](SPEC.md) | What the project should do, and how we know that it does |
| [AGENTS.md](AGENTS.md) | The rules for every AI assistant that works here |
| [DESIGN.md](DESIGN.md) | How it should look and behave |
| app.py, index.html | The program and its page |
| test_app.py | The tests |
| tools | The check for private text, taken from Atlas |
