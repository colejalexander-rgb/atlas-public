# Compatible with Windows PowerShell 5.1. Reads this computer and prints a plan. Changes nothing.
# The plan is safe to share. -PrivateReport also saves the details, to a new file outside any Git checkout.
[CmdletBinding()]
param(
    [ValidateSet('Desktop','Other','Unknown')][string]$Role = 'Desktop',
    [string[]]$ProjectRoot = @(),
    [string]$BackupFolder = '',
    [string]$ShareName = 'AtlasBackup',
    # Your own statements. This script cannot check them.
    [switch]$BackupPasswordSaved,
    [ValidateSet('Undecided','NotUsed','Checked')][string]$EDrive = 'Undecided',
    [string]$PrivateReport = ''
)
$ErrorActionPreference = 'Stop'
$failed = New-Object System.Collections.ArrayList
function Try-Read([string]$Label, [scriptblock]$Action) {
    # Only the kind of error is kept. A message can hold names or secrets.
    try { & $Action } catch { [void]$failed.Add([ordered]@{check=$Label; error_type=$_.Exception.GetType().Name}); $null }
}
function Run-Tool([string]$Name, [string[]]$Arguments) {
    # Windows PowerShell turns any stderr line into a stop when errors stop the script, so they do not here.
    $ErrorActionPreference = 'Continue'
    $global:LASTEXITCODE = 0
    $out = @(& $Name @Arguments 2>$null)
    if ($global:LASTEXITCODE -ne 0) { return $null }
    return ,$out
}
function Find-Tool([string[]]$Names) {
    foreach ($n in $Names) { if (Get-Command $n -CommandType Application -ErrorAction SilentlyContinue) { return $n } }
    return $null
}
function Read-Version([string[]]$Names, [string[]]$Arguments) {
    # The Windows Store places a python.exe that is not Python, so a tool counts only if it answers.
    foreach ($n in $Names) {
        if (-not (Get-Command $n -CommandType Application -ErrorAction SilentlyContinue)) { continue }
        $out = Run-Tool $n $Arguments
        if ($out -and (($out -join ' ') -match '(\d+)\.(\d+)(\.\d+)?')) { return [ordered]@{present=$true;version=$Matches[0];command=$n} }
    }
    return [ordered]@{present=$false;version=$null;command=$null}
}
function Read-Drive([string]$Path) {
    # The drive a folder is really on. A relative path belongs to the current folder's drive, whatever its first letter.
    # Null when that cannot be told: a network path, or a junction or link that can lead to another drive.
    $provider = $null; $drive = $null
    $full = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Path,[ref]$provider,[ref]$drive)
    $item = Get-Item -LiteralPath $full -Force
    while ($item) {
        if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { return $null }
        $item = $item.Parent
    }
    if ($full -match '^([A-Za-z]):[\\/]') { return $Matches[1].ToUpper() }
    if ($drive -and $drive.Name -match '^[A-Za-z]$') { return $drive.Name.ToUpper() }
    return $null
}
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$checkoutRoot = Split-Path -Parent $here
$collector = Join-Path (Join-Path $checkoutRoot 'host-readiness') 'Collect-AtlasHostReadiness.ps1'

if ($PrivateReport) {
    if (Test-Path -LiteralPath $PrivateReport) { Write-Error 'The report file already exists. Choose a new name.' -ErrorAction Continue; exit 1 }
    $folder = Split-Path -Parent $PrivateReport
    if (-not $folder -or -not (Test-Path -LiteralPath $folder -PathType Container)) { Write-Error 'Give the report a full path in a folder that exists.' -ErrorAction Continue; exit 1 }
    $up = Get-Item -LiteralPath $folder -Force
    while ($up) {
        if (Test-Path -LiteralPath (Join-Path $up.FullName '.git')) { Write-Error 'The report holds private details. Save it outside any Git checkout.' -ErrorAction Continue; exit 1 }
        $up = $up.Parent
    }
}

$options = @{Role=$Role; IncludeCli=$true}
if ($ProjectRoot.Count) { $options.ProjectRoot = $ProjectRoot }
if ($BackupFolder) { $options.BackupRoot = @($BackupFolder) }
$collected = Try-Read 'collector' { (& $collector @options) -join "`n" | ConvertFrom-Json }

# Python's install manager would otherwise download Python when asked for its version. For this run only.
$env:PYTHON_MANAGER_AUTOMATIC_INSTALL = 'false'
$tools = [ordered]@{
    git = Try-Read 'git' { Read-Version @('git.exe','git') @('--version') }
    python = Try-Read 'python' { Read-Version @('py.exe','python.exe','python3') @('--version') }
    node = Try-Read 'node' { Read-Version @('node.exe','node') @('--version') }
    docker = Try-Read 'docker' { Read-Version @('docker.exe','docker') @('--version') }
    compose = Try-Read 'compose' { Read-Version @('docker.exe','docker') @('compose','version','--short') }
    restic = Try-Read 'restic' { Read-Version @('restic.exe','restic') @('version') }
}
$checkout = Try-Read 'checkout' {
    $git = Find-Tool @('git.exe','git')
    if (-not $git) { return [ordered]@{status='no_git'} }
    $safe = @('--no-optional-locks','-C',$checkoutRoot,'-c','core.fsmonitor=false','-c','core.untrackedCache=false')
    $head = Run-Tool $git ($safe + @('rev-parse','--verify','HEAD'))
    $branch = Run-Tool $git ($safe + @('branch','--show-current'))
    $dirty = Run-Tool $git ($safe + @('status','--porcelain=v1','--untracked-files=normal'))
    if ($null -eq $head -or $null -eq $dirty) { return [ordered]@{status='not_a_checkout'} }
    [ordered]@{status='observed';head=($head -join '');branch=($branch -join '');dirty_entries=@($dirty | Where-Object { $_ }).Count}
}
$listening = Try-Read 'ports' {
    [ordered]@{status='observed';ports=@(Get-NetTCPConnection -State Listen -ErrorAction Stop | ForEach-Object { [int]$_.LocalPort } | Sort-Object -Unique)}
}
$volumes = Try-Read 'storage' {
    @(Get-Volume | Where-Object { $_.DriveLetter -and "$($_.DriveType)" -eq 'Fixed' } | ForEach-Object {
        [ordered]@{letter="$($_.DriveLetter)";free_bytes=[long]$_.SizeRemaining;size_bytes=[long]$_.Size;health="$($_.HealthStatus)"} })
}
$dockerVolumes = Try-Read 'docker_volumes' {
    # Only after the collector has confirmed that the Docker engine is this computer's own.
    if (-not $collected -or $collected.docker.status -ne 'observed') { return [ordered]@{status='not_run'} }
    $names = Run-Tool $tools.docker.command @('volume','ls','--format','{{.Name}}')
    if ($null -eq $names) { return [ordered]@{status='unknown'} }
    [ordered]@{status='observed';names=@($names | Where-Object { $_ })}
}
$databases = @()
foreach ($p in @($collected.projects | Where-Object { $_.status -eq 'observed' })) {
    $databases += Try-Read 'databases' {
        $found = 0; $busy = 0
        foreach ($d in @($p.root,(Join-Path $p.root 'data'))) {
            if (-not (Test-Path -LiteralPath $d -PathType Container)) { continue }
            if (((Get-Item -LiteralPath $d -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { continue }
            foreach ($f in @(Get-ChildItem -LiteralPath $d -File -ErrorAction Stop)) {
                if ($f.Extension -in @('.db','.sqlite','.sqlite3')) { $found++ }
                if ($f.Name -match '-wal$' -and $f.Length -gt 0) { $busy++ }
            }
        }
        [ordered]@{root=$p.root;databases=$found;with_unmerged_writes=$busy}
    }
}
$backup = Try-Read 'backup_folder' {
    if (-not $BackupFolder) { return [ordered]@{status='not_given'} }
    if (-not (Test-Path -LiteralPath $BackupFolder -PathType Container)) { return [ordered]@{status='missing'} }
    $newest = $null
    foreach ($d in @($BackupFolder,(Join-Path $BackupFolder 'atlas'))) {
        $s = Join-Path $d 'snapshots'
        if ((Test-Path -LiteralPath $s -PathType Container) -and (Test-Path -LiteralPath (Join-Path $d 'config') -PathType Leaf)) {
            $last = @(Get-ChildItem -LiteralPath $s -File -ErrorAction Stop | Sort-Object LastWriteTimeUtc -Descending)
            if ($last.Count) { $newest = [math]::Round(([DateTime]::UtcNow - $last[0].LastWriteTimeUtc).TotalHours,1) }
        }
    }
    [ordered]@{status='present';newest_copy_hours=$newest;drive=(Try-Read 'backup_drive' { Read-Drive $BackupFolder })}
}
$share = Try-Read 'backup_share' {
    $all = @(Get-SmbShare -ErrorAction Stop)
    if (-not @($all | Where-Object { $_.Name -eq $ShareName }).Count) { return [ordered]@{status='missing'} }
    $who = @(Get-SmbShareAccess -Name $ShareName -ErrorAction Stop | Where-Object { "$($_.AccessControlType)" -eq 'Allow' } | ForEach-Object { "$($_.AccountName)" })
    # Shares ending in $ are Windows' own administrative ones.
    $open = 0
    foreach ($s in @($all | Where-Object { $_.Name -ne $ShareName -and $_.Name -notmatch '\$$' })) {
        if (@(Get-SmbShareAccess -Name $s.Name -ErrorAction Stop | Where-Object { "$($_.AccessControlType)" -eq 'Allow' -and "$($_.AccountName)" -match '(?i)everyone|authenticated users|\\users$' }).Count) { $open++ }
    }
    [ordered]@{status='observed';accounts=$who;only_backup_account=($who.Count -eq 1 -and $who[0] -match '(?i)(^|\\)atlas-backup$');other_open_shares=$open}
}
$facts = [ordered]@{
    schema=1;role=$Role;checkout_drive="$checkoutRoot".Substring(0,1).ToUpper()
    collected=$collected;tools=$tools;checkout=$checkout;listening=$listening;storage=$volumes
    docker_volumes=$dockerVolumes;databases=@($databases | Where-Object { $_ });backup=$backup;share=$share
    owner=[ordered]@{backup_password_saved=[bool]$BackupPasswordSaved;e_drive=$EDrive}
    errors=@($failed)
}
$json = $facts | ConvertTo-Json -Depth 14
if ($PrivateReport) {
    # CreateNew fails rather than replace a file that appeared in the meantime.
    $stream = New-Object IO.FileStream($PrivateReport,[IO.FileMode]::CreateNew)
    try { $bytes = [Text.Encoding]::UTF8.GetBytes($json); $stream.Write($bytes,0,$bytes.Length) } finally { $stream.Dispose() }
}
if (-not $tools.python -or -not $tools.python.present) {
    [ordered]@{schema=1;ready=$false;checks=@([ordered]@{id='python';state='blocked';reason='Python did not answer, so nothing else was judged.';next='Install Python 3.12 from python.org, open a new window and run this again.'})} | ConvertTo-Json -Depth 5
    exit 10
}
$ErrorActionPreference = 'Continue'
$json | & $tools.python.command -I -B (Join-Path $here 'plan.py') -
exit $LASTEXITCODE
