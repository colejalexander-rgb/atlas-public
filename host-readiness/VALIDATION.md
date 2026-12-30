> **Historical snapshot from 27 December 2026.** Its last paragraph was added on 28 December. For the current state see [ROADMAP-STATUS.md](../ROADMAP-STATUS.md).

# Validation evidence (offline)

*Last edited 29 December 2026.*

- Cloud host: Linux. No `pwsh` or Windows PowerShell executable discovered. No Windows machine, Docker Desktop daemon, real filesystem/drive, BIOS, or home devices available to this task. Therefore **no live pass is claimed**; no PowerShell parser/runtime pass is claimed either.
- `python static_validate.py` checked nine source-level properties: no obvious write/destructive verbs, no remote PowerShell/network command or arbitrary execution, bounded Docker/Git command surface, no broad Docker inspect or source-content read, no recursion/device writes, CLI opt-in and path safeguards, explicit unverified state, and acceptance/rollback documentation. All nine passed. These are conservative textual checks, not a proof against all possible runtime behavior or a substitute for manual review.
- Source contains ASCII only, so script encoding is safe for Windows PowerShell 5.1. README is UTF-8.

## First runtime test on Windows

Open Windows PowerShell and conduct a syntax-only parse before executing. This does not run the script:
```powershell
$tok = $null; $err = $null
[System.Management.Automation.Language.Parser]::ParseFile(
    (Resolve-Path -LiteralPath '.\Collect-AtlasHostReadiness.ps1').Path,
    [ref]$tok, [ref]$err) | Out-Null
$err
if ($err.Count -gt 0) { throw 'Resolve PowerShell parser errors before running.' }
```

Then use a disposable local test directory as the project root, no CLI switch, and pipe to `ConvertFrom-Json`. Verify unchanged input files and reasonable status/unknown fields, then repeat with a real root only after reviewing the script. If Git and Docker are available, repeat with `-IncludeCli` and inspect output before sharing. Test read-only behavior first and never treat absence of warnings as passing the live acceptance matrix. If an endpoint is refused, inspect context safely and don't override the guard.

Suggested test cases: no E: drive; unavailable Storage permissions; empty/missing backup path; ordinary E: read-only flag if already present (do not deliberately change it); no Docker; live local Docker containers, stopped containers and health not configured; non-local context refusal; dirty Git test repo; junction/UNC root refusal. No destructive or hardware failure tests are required to validate this collector.

Update, 28 December 2026: both scripts were parsed and run with PowerShell 7.4.6 on Linux against a pretend desktop (install/test_powershell.py). Native tools no longer stop a reading by writing to stderr under Windows PowerShell 5.1. That version and a real Windows computer are still untested.
