# Automatic readings of the weekly allowance

*Last edited 31 December 2026.*

*State: off. Waits for one reading of each account compared with its usage page.*

## FUEL-03 v1

30 December 2026. From Cole's yes that evening to building automatic readings of the Claude and Codex allowance. FUEL-01 and FUEL-02 left them out. The way each one is read and the numbers below are Claude's proposals. Cole approved the merge that evening. The question was put because a limited sign-in gets something new it can be allowed to do. Owner acceptance is pending.

**Outcome.** The fuel gauge gets a fresh reading of each allowance without anyone typing it in, so that it can be trusted while nobody is looking.

**Starting point.** Code: defeff22920c. The gauge believes a reading for one hour. Readings are typed in, by the owner alone.

**How each allowance is read.** By asking the provider's own program, which the owner has signed in, for the figures it shows its user. Read on 30 December 2026:

| Provider | The question | Where it is documented |
| --- | --- | --- |
| Claude | `claude -p "/usage" --output-format stream-json`, and the `usage_report` in the answer | [SDK reference, SDKUsageReport](https://code.claude.com/docs/en/agent-sdk/typescript.md). Anthropic calls the shape experimental |
| Codex | `account/rateLimits/read`, asked of `codex app-server` | [App server](https://learn.chatgpt.com/docs/app-server.md). The fields come from the schema that Codex 0.180.0 writes out itself |

Neither asks a model for anything, so a reading uses none of the allowance.

**Ways not taken**

- Reading the programs' saved sign-ins and asking the providers' web addresses directly, as several public tools do. Anthropic's [rules](https://code.claude.com/docs/en/legal-and-compliance.md) do not let others collect or pass on those sign-ins, and the address is not documented.
- Claude Code's status line. It is documented too, but has figures only while somebody works in a terminal, and repeats old ones while nobody does.
- Reading the account's web page.

**Rules**

- Off until the owner names, for each provider, one limited sign-in that may send its readings. It must be a sign-in that can only send readings. Without that, no sign-in gains anything by this change.
- That sign-in can send readings of that one provider's allowance. It cannot read them back, change the gauge or its settings, enter a cost or switch anything.
- The gauge still only holds work back. A reading starts nothing.
- What cannot be read is not sent. Nothing is guessed, and a missing figure is never zero or full. After an hour the gauge says that its reading is old.
- The reader never opens a sign-in file and sends no account name, plan or text. It hands the programs no paid key that is set on the computer.
- A reading is dated before the question is asked, never after.

**Affected files.** New atlas/allowance.py, atlas/test_allowance.py, install/allowance_reader.py and install/test_allowance_reader.py. Small changes to atlas/app.py, recovery.py, costs.py (its description), test_hostile.py, test_recovery_tables.py, HOST.md, install/README.md and the lists of specs. No change to the page.

**Exclusions.** No run against a real account, nothing installed or scheduled on a computer, no switch or text on the page, no limit that counts for one model only, no Linux schedule. Codex still does no work for Atlas.

1. FUEL-20. Only the owner names a reader, with the current revision, and only a sign-in whose single permission is to send readings. A sign-in that is not named, is named for the other provider or was revoked is refused. A named one can do nothing else with the allowance. Test: atlas/test_allowance.py.
2. FUEL-21. A reading from the named sign-in reaches the gauge as a typed one does, and a typed one still counts. A repeated request is stored once. One that is out of order, less than a minute after the last, over an hour old, from the future, or with a reset that the limit cannot have is refused and changes nothing. Test: atlas/test_allowance.py.
3. FUEL-22. The reader finds the week and the five hours in each program's documented answer, by kind for Claude and by length for Codex, wherever they stand. An answer with neither, an older program, a failed or last-known answer, one that used a model, a used five-hour limit without a reset, a Codex that says it may not be used for a reason its limits do not show, and one that never comes give no reading and a plain reason. Test: install/test_allowance_reader.py.
4. FUEL-23. The reader starts the programs in an empty folder without paid keys, with a time limit, and leaves none running (on Windows, see below). One provider that fails does not stop the other. With `--print` nothing is sent. Test: install/test_allowance_reader.py.
5. FUEL-24. A restored copy names no reader. Test: atlas/test_recovery_tables.py.

**Not shown by any test.** That a signed-in Claude Code or Codex answers in this shape, on Windows, and that its figures match the account's page. Without an account, Claude Code 2.1.358 answered `/usage` with no model asked and no figures, and Codex 0.180.0 answered that it needs a sign-in. Claude Code can keep figures for up to an hour when Anthropic does not answer. The reader refuses them where the answer says so, and it is not known whether it always does. On Windows a program that outlives the one that started it could be left running.

**Rollback target.** Revert the implementation commits. The new table stays unused. On a computer that was set up, remove the scheduled task and revoke the reader's sign-in.
