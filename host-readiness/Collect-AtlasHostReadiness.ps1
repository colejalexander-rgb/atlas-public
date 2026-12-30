# Compatible with Windows PowerShell 5.1. Read-only inventory, JSON to stdout.
[CmdletBinding()]
param(
    [ValidateSet('Desktop','Other','Unknown')][string]$Role = 'Unknown',
    [string[]]$ProjectRoot = @(),
    [string[]]$BackupRoot = @(),
    [switch]$IncludeCli
)
$ErrorActionPreference = 'Stop'
$ErrorLog = New-Object System.Collections.ArrayList
function Collect([string]$Label, [scriptblock]$Action) {
    try { & $Action }
    catch {
        # Never serialize raw exceptions: messages may contain command lines or secrets.
        [void]$ErrorLog.Add([ordered]@{check=$Label; error_type=$_.Exception.GetType().Name})
        $null
    }
}
function CimRows([string]$Class, [string[]]$Fields) {
    Collect $Class { @(Get-CimInstance -ClassName $Class | Select-Object -Property $Fields) }
}
function CanRun([string]$Name) {
    [bool](Get-Command $Name -CommandType Application -ErrorAction SilentlyContinue)
}
function SafePath([string]$Path) {
    # Default checks are restricted to locally mounted drive paths, not a UNC share.
    if ($Path -notmatch '^[A-Za-z]:\\') { return $false }
    $drive = $Path.Substring(0,2)
    $disk = Get-CimInstance -ClassName Win32_LogicalDisk -Filter "DeviceID='$drive'" -ErrorAction Stop
    if ($null -eq $disk -or [int]$disk.DriveType -notin @(2,3)) { return $false }
    # Refuse traversal through junctions or symbolic links, even with local prefixes.
    $item = Get-Item -LiteralPath $Path -Force -ErrorAction SilentlyContinue
    while ($item) {
        if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { return $false }
        $item = $item.Parent
    }
    return $true
}
function GitSummary([string]$Path) {
    if (-not $IncludeCli -or -not (CanRun 'git.exe')) { return [ordered]@{status='not_run'} }
    $gitDir = Join-Path $Path '.git'
    if (-not (Test-Path -LiteralPath $gitDir -PathType Container)) { return [ordered]@{status='no_local_git_directory_or_worktree_marker'} }
    if (-not (Collect 'git_path' { SafePath $gitDir })) { return [ordered]@{status='blocked_git_reparse_or_nonlocal'} }
    if ($env:GIT_DIR -or $env:GIT_WORK_TREE -or $env:GIT_COMMON_DIR -or $env:GIT_CONFIG_COUNT -or $env:GIT_CONFIG_PARAMETERS) { return [ordered]@{status='blocked_git_override'} }
    Collect "git_summary" {
        # Windows PowerShell treats any stderr line as a stop when errors stop the script. Exit codes decide here.
        $ErrorActionPreference = 'Continue'
        # Do not output raw paths, remotes, commit messages, configs, or diffs.
        $head = @(& git.exe --no-optional-locks "--git-dir=$gitDir" "--work-tree=$Path" rev-parse --verify HEAD 2>$null)
        if ($LASTEXITCODE -ne 0 -or $head.Count -ne 1 -or $head[0] -notmatch '^[a-f0-9]{40,64}$') { throw 'No readable HEAD' }
        $branch = @(& git.exe --no-optional-locks "--git-dir=$gitDir" "--work-tree=$Path" branch --show-current 2>$null)
        if ($LASTEXITCODE -ne 0) { throw 'Branch lookup failed' }
        $changes = @(& git.exe --no-optional-locks "--git-dir=$gitDir" "--work-tree=$Path" -c core.fsmonitor=false -c core.untrackedCache=false status --porcelain=v1 --untracked-files=normal --ignore-submodules=all 2>$null)
        if ($LASTEXITCODE -ne 0) { throw 'Status failed' }
        # Names of changed paths are intentionally not emitted.
        [ordered]@{status='observed'; head=$head[0]; branch=($branch -join ''); dirty_entries=$changes.Count; submodule_changes='not_checked'}
    }
}
$known = @('GigOptimizer','GigCheck','GigGateway','Gig-Gateway','Finance','Finance Dashboard','JobSearch','Job Search','job-search','PilotDashboard','pilot-dashboard','Burble','Harness','HostMetrics','Controller')
$composeNames = @('compose.yaml','compose.yml','docker-compose.yml','docker-compose.yaml')
function ProjectEntries([string]$root) {
    if (-not (Collect 'project_path' { SafePath $root })) { return [ordered]@{root=$root; status='missing_or_not_local_or_reparse'} }
    if (-not (Test-Path -LiteralPath $root -PathType Container)) { return [ordered]@{root=$root; status='not_found'} }
    $paths = @($root)
    foreach ($name in $known) {
        $child = Join-Path $root $name
        if ((Test-Path -LiteralPath $child -PathType Container) -and (Collect 'app_path' { SafePath $child })) { $paths += $child }
    }
    foreach ($path in ($paths | Select-Object -Unique)) {
        $compose = @($composeNames | Where-Object { Test-Path -LiteralPath (Join-Path $path $_) -PathType Leaf })
        [ordered]@{root=$path;status='observed';compose_files=$compose;git=(GitSummary $path)}
    }
}
$apps = @()
foreach ($root in $ProjectRoot) {
    # In Windows PowerShell, Test-Path stops the script on a refused folder or a failing drive. One bad root must not hide the rest.
    foreach ($entry in @(Collect 'project_folder' { ProjectEntries $root })) {
        if ($null -eq $entry) { $entry = [ordered]@{root=$root; status='unreadable'} }
        $apps += $entry
    }
}
$services = Collect 'service_presence' {
    @(Get-Service | Where-Object { $_.Name -match '^(Tailscale|chromoting|com\.docker\.service|docker|ssh(d)?)$' } |
        Select-Object Name,Status,StartType)
}
$tasks = Collect 'task_presence' {
    @(Get-ScheduledTask | Where-Object { $_.TaskName -match '(?i)atlas|relay|home.?server|docker|gigcheck|backup|tailscale|plex|host.?metrics' } |
        Select-Object TaskName,State)
}
$diskE = Collect 'E_volume' {
    $v = Get-Volume -DriveLetter E -ErrorAction Stop
    $part = Get-Partition -DriveLetter E -ErrorAction Stop
    $disk = Get-Disk -Number $part.DiskNumber -ErrorAction Stop
    # As text: Windows PowerShell can write these as numbers in JSON.
    [ordered]@{health="$($v.HealthStatus)";operational="$($v.OperationalStatus)";file_system=$v.FileSystem;size_bytes=$v.Size;size_free_bytes=$v.SizeRemaining;disk_health="$($disk.HealthStatus)";disk_operational="$($disk.OperationalStatus)";disk_read_only=$disk.IsReadOnly;disk_offline=$disk.IsOffline;bus_type="$($disk.BusType)";physical_mapping='E partition mapped to disk number'; disk_number=$disk.Number;smart='not_proven_by_volume_health'}
}
$physicalDisks = Collect 'physical_disk_health' {
    @(Get-PhysicalDisk | Select-Object DeviceId,MediaType,BusType,HealthStatus,OperationalStatus,Size)
}
# No SMART self-test, repair, volume lock, repartitioning or write/readback in this script.
$backups = @()
foreach ($path in $BackupRoot) {
    $entry = [ordered]@{root=$path;status='unknown';files=0;newest_utc=$null;restore_verified=$false}
    if (Collect 'backup_path' { SafePath $path }) {
        $there = Collect 'backup_folder' { Test-Path -LiteralPath $path -PathType Container }
        if ($there) {
            $result = Collect 'backup_metadata' {
                # Non-recursive; no content or file names in JSON. A folder age is not backup proof.
                @(Get-ChildItem -LiteralPath $path -File -ErrorAction Stop | Where-Object { ($_.Attributes -band [IO.FileAttributes]::ReparsePoint) -eq 0 } | Sort-Object LastWriteTimeUtc -Descending)
            }
            if ($null -ne $result) { $entry.status='metadata_only'; $entry.files=@($result).Count; if ($entry.files -gt 0) { $entry.newest_utc=@($result)[0].LastWriteTimeUtc.ToString('o') } }
            else { $entry.status='empty_or_unreadable' }
        } elseif ($null -ne $there) { $entry.status='not_found' }
    }
    $backups += $entry
}
$dockerSummary = [ordered]@{status='not_run';containers=@()}
if ($IncludeCli -and (CanRun 'docker.exe')) {
    $dockerSummary = Collect 'docker_local_inventory' {
        $ErrorActionPreference = 'Continue'
        if ($env:DOCKER_HOST -or $env:DOCKER_CONTEXT) { return [ordered]@{status='blocked_context_override';containers=@()} }
        $context = @(& docker.exe context show 2>$null)
        if ($LASTEXITCODE -ne 0 -or $context.Count -ne 1) { throw 'Cannot verify context' }
        $endpoint = @(& docker.exe context inspect $context[0] --format '{{.Endpoints.docker.Host}}' 2>$null)
        if ($LASTEXITCODE -ne 0 -or $endpoint.Count -ne 1 -or $endpoint[0] -notmatch '^npipe:////\./pipe/docker(_desktop_linux|DesktopLinuxEngine|_engine|Engine)?$') {
            return [ordered]@{status='blocked_nonlocal_or_unknown_endpoint';containers=@()}
        }
        $ids = @(& docker.exe ps -a --quiet --no-trunc 2>$null)
        if ($LASTEXITCODE -ne 0) { throw 'Container listing failed' }
        $rows = @()
        foreach ($id in $ids) {
            if ($id -notmatch '^[a-f0-9]{64}$') { continue }
            # Request only selected metadata; never serialize Env, Args, Mount Source or entire labels.
            # A list without any double quote: Windows PowerShell drops those from a program's arguments.
            $fmt = '[{{json .Name}},{{json .Config.Image}},{{json .State.Status}},{{if .State.Health}}{{json .State.Health.Status}}{{else}}null{{end}},{{json (index .Config.Labels `com.docker.compose.project`)}},{{json (index .Config.Labels `com.docker.compose.service`)}},{{json .HostConfig.RestartPolicy.Name}},{{json .NetworkSettings.Ports}},{{len .Mounts}}]'
            $row = Collect 'docker_container' {
                $record = @(& docker.exe inspect --type container --format $fmt $id 2>$null)
                if ($LASTEXITCODE -ne 0 -or $record.Count -ne 1) { throw 'Container could not be read' }
                $v = ConvertFrom-Json -InputObject $record[0]
                $health = if ($v[3]) { $v[3] } else { 'not_configured' }
                [ordered]@{name=$v[0];image=$v[1];state=$v[2];health=$health;project=$v[4];service=$v[5];restart=$v[6];ports=$v[7];mount_count=$v[8]}
            }
            if ($row) { $rows += $row }
        }
        [ordered]@{status='observed'; containers=$rows; compose_dependencies='not_checked'; volumes='count_only'; stopped_and_running_listed=$true}
    }
}
$network = Collect 'adapter_summary' {
    @(Get-NetAdapter -Physical | Select-Object InterfaceDescription,Status,MediaType,LinkSpeed)
}
$buffer = [ordered]@{
    schema_version=1;captured_utc=[DateTime]::UtcNow.ToString('o');role=$Role
    scope='local metadata only; no live control, writes, backups, restores, network probes or credential reads'
    os=(CimRows 'Win32_OperatingSystem' @('Caption','Version','BuildNumber','OSArchitecture','LastBootUpTime','FreePhysicalMemory','TotalVisibleMemorySize'))
    system=(CimRows 'Win32_ComputerSystem' @('Manufacturer','Model','TotalPhysicalMemory'))
    motherboard=(CimRows 'Win32_BaseBoard' @('Manufacturer','Product'))
    firmware=(CimRows 'Win32_BIOS' @('Manufacturer','SMBIOSBIOSVersion','ReleaseDate'))
    cpu=(CimRows 'Win32_Processor' @('Name','NumberOfCores','NumberOfLogicalProcessors'))
    video=(CimRows 'Win32_VideoController' @('Name','DriverVersion'))
    battery=(CimRows 'Win32_Battery' @('BatteryStatus','EstimatedChargeRemaining','DesignVoltage'))
    network_adapters=$network;service_presence=$services;scheduled_task_names=$tasks
    e_drive=$diskE;physical_disk_health=$physicalDisks
    projects=$apps;docker=$dockerSummary;backup_metadata=$backups
    not_verified=@('BIOS AC recovery / boot prompts','BitLocker recovery key availability','Wi-Fi reconnect and remote access before sign-in','plug and PSU compatibility','E readback / SMART diagnostic','dedicated VRAM','battery condition and charger rating','wall power / thermals','actual application restore and single writer','Docker Compose dependencies and persistent volume map','private iPhone reachability')
    errors=@($ErrorLog)
}
$buffer | ConvertTo-Json -Depth 10
