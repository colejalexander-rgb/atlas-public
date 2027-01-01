# Waiting for SimpleFIN when it is not ready

*Last edited 31 December 2026.*

*State: installed.*

## FIN-15 v1

31 December 2026. Requested by the owner on 31 December 2026. Refines BANK-3 and BANK-6 of [FIN-06](FIN-06.md). Owner acceptance is pending.

**Outcome.** The bank sync works again. SimpleFIN Bridge now holds a request for a minute or more and, if the data is not ready by then, answers 307 with its own accounts address. The app is expected to ask there again. Atlas followed no redirect at all, so every such sync failed. SimpleFIN's page for developers says to follow redirects. Its protocol does not describe this one yet: [bridge-issues 39](https://github.com/simplefin/bridge-issues/issues/39).

**Affected files.** atlas/bank.py, atlas/test_bank.py, the user guide.

**Exclusions.** No redirect is followed while a setup token is exchanged. No change to how the answer is merged, to what is stored, or to how often a sync starts by itself.

1. ONWARD-1. Atlas asks again only where the bank sign-in may go: https, one of the two fixed hosts, the usual port, and the path of its own accounts address or one below it. It sends the sign-in it holds, never one from the redirect. Everything else is refused before anything is sent.
2. ONWARD-2. It asks for the same thing. The first day, the version and the pending rows are always its own, also when the redirect leaves them out or names others. A last day, a single account or balances alone, which would shorten the answer, are dropped from the redirect.
3. ONWARD-3. At most 4 more questions for each one, with a pause of 5, 10, 20 and 30 seconds before them, and at most 8 minutes in all. It does not begin one that would have less than 90 seconds left. Each counts toward the 20 of a day, and none is asked beyond them. After a disconnect none is asked.
4. ONWARD-4. If it is still not ready, the sync fails with words that say so, and no record changes. An answer that says "not ready" is not taken for one, also when it holds accounts.
5. ONWARD-5. A redirect that is refused is named for the owner by its host and path. Of a host that is not SimpleFIN's only the last two parts are shown. No query, sign-in, or part of a path that could be a secret is shown, stored or logged.

**Rollback target.** Revert the implementation commit.
