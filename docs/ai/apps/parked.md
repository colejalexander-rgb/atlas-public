# Parked projects

*Last edited 31 December 2026.*

Older ideas on hold: Pilot Dashboard, Verbal Dashboard and a GPS device. Their source has not been seen here, so nothing about them is confirmed. What is known is written down in the owner's private notes. Burble has moved to [its own folder](burble.md).

Do not reactivate one, buy hardware or guess at its purpose without the owner's decision.

## The one working piece

`archive_fixture.py` checks three made-up rows against the first draft of the GPS file format. It counts rows, invalid rows and missing fields, and refuses files that do not match. It uses no real logs, people, devices or network. In apps/parked:

    python -m unittest -v
    python archive_fixture.py

The example output is synthetic_summary.json. This tests a file format only. No GPS feature has been validated.

**When to reopen a project.** Name a recurring problem, the smallest useful result and the existing data that must survive. Check whether Atlas already covers the need. Keep the project parked if its purpose is still uncertain. A name in this list does not authorize a rebuild or removal.
