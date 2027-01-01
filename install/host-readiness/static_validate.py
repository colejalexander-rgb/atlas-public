"""Static policy checks only; does not parse or execute PowerShell."""
import re
from pathlib import Path

root = Path(__file__).resolve().parent
source = (root / 'Collect-AtlasHostReadiness.ps1').read_text(encoding='utf-8-sig')
readme = (root.parent.parent / 'docs/ai/setup/host-readiness.md').read_text(encoding='utf-8')
# Strip full-line comments (preserve inline code).
code = '\n'.join(line for line in source.splitlines() if not line.lstrip().startswith('#'))
checks = {
    'no obvious write / destructive PowerShell verbs':
      not re.search(r'\b(?:Set-(?:Item|Content|Location|Service|Disk|Partition|Volume|ExecutionPolicy)|New-Item|Remove-Item|Add-Content|Copy-Item|Move-Item|Out-File|Start-Service|Stop-Service|Restart-Service|Restart-Computer|Stop-Computer|Format-Volume|Initialize-Disk|Clear-Disk|Repair-Volume)\b', code, re.I),
    'no remote PowerShell / arbitrary command execution':
      not re.search(r'\b(?:Invoke-Command|Invoke-Expression|Enter-PSSession|New-PSSession|Invoke-WebRequest|Invoke-RestMethod|Start-Process|ssh\.exe|schtasks\.exe|robocopy\.exe)\b', code, re.I),
    'only permitted Docker CLI verbs':
      set(re.findall(r'& docker\.exe\s+(\w+)', code)) == {'context','ps','inspect'}
      and '& docker.exe context show' in code and '& docker.exe context inspect' in code
      and 'blocked_nonlocal_or_unknown_endpoint' in code and 'blocked_context_override' in code,
    'read-only Git invocations':
      len(re.findall(r'& git\.exe', code)) == 3
      and ' rev-parse --verify HEAD' in code and ' branch --show-current' in code
      and ' status --porcelain=v1' in code
      and code.count('--no-optional-locks') == 3 and 'core.fsmonitor=false' in code,
    'no broad Docker inspect or secret emit':
      'docker.exe inspect --type container --format $fmt' in code
      and not re.search(r'\.Config\.Env|\.Config\.Cmd|\.Config\.Entrypoint|\.Args|json\s+\.Mounts|\.State\.Health\.Log|Get-Content|Get-ChildItem\s+Env:', code),
    'no recursive directory enumeration and no device writes':
      '-Recurse' not in code and 'Get-PhysicalDisk' in code and 'Get-Volume' in code and 'Get-Disk' in code,
    'CLI opt-in and drive safety controls present':
      '[switch]$IncludeCli' in code and 'if ($IncludeCli -and' in code
      and 'ReparsePoint' in code and 'DriveType -notin @(2,3)' in code,
    'explicit unverified state':
      'restore_verified=$false' in code and 'smart=\'not_proven_by_volume_health\'' in code
      and 'not_verified=@(' in code,
    'runbook has phased acceptance and rollback':
      all(term in readme for term in ['C1/C2', 'C3', 'C4', 'C5', 'D1', 'D2/D3', 'D4', 'D5', 'B1/B2', 'B3/B4', 'B5', '48-hour', 'rollback']),
}
for name, result in checks.items():
    print(('PASS' if result else 'FAIL'), name)
if not all(checks.values()):
    raise SystemExit(1)
print(f'{sum(checks.values())}/{len(checks)} static checks passed; PowerShell runtime NOT verified.')
