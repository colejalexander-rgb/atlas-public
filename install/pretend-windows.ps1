# For tests only. Answers like a Windows desktop, with a marked secret wherever a real one could appear.
param([string]$Root, [string]$Script, [string]$Change = '', [string]$Report = '', [switch]$Plain)
foreach ($letter in 'C','D','E') { [void](New-PSDrive -Name $letter -PSProvider FileSystem -Root (Join-Path $Root $letter) -Scope Global) }
$global:change = $Change
# Like Windows PowerShell 5.1, which drops double quotes inside a program's arguments and writes these states as numbers.
$global:PSNativeCommandArgumentPassing = 'Legacy'
enum Health { Healthy; Warning }
# On Windows the parts of a path are joined with a backslash, and the collector looks for that.
function global:Join-Path { param($Path,$ChildPath)
    if ("$Path" -match '^[A-Z]:') { "$Path".TrimEnd('\') + '\' + $ChildPath } else { Microsoft.PowerShell.Management\Join-Path $Path $ChildPath } }
# It also raises an error, not "no", for a folder it may not look into.
if ($Change -eq 'refused') { function global:Test-Path { param($LiteralPath,$PathType='Any')
    if ("$LiteralPath" -match 'SECRET-refused|SECRET-backup.') { throw (New-Object UnauthorizedAccessException) }
    Microsoft.PowerShell.Management\Test-Path -LiteralPath $LiteralPath -PathType $PathType } }
function global:Get-CimInstance { param($ClassName,$Filter)
    if ($ClassName -eq 'Win32_LogicalDisk') { return [pscustomobject]@{DriveType=3} }
    [pscustomobject]@{Caption='SECRET-os';Manufacturer='SECRET-maker';Model='SECRET-model';Name='SECRET-cpu';Product='SECRET-board'} }
function global:Get-Service { @([pscustomobject]@{Name='Tailscale';Status=4;StartType=2},[pscustomobject]@{Name='chromoting';Status='Stopped';StartType=2}) }
function global:Get-ScheduledTask { [pscustomobject]@{TaskName='backup SECRET-task';State=3} }
function global:Get-PhysicalDisk { [pscustomobject]@{DeviceId='0';HealthStatus='Healthy'} }
function global:Get-Partition { [pscustomobject]@{DiskNumber=1} }
function global:Get-Disk { [pscustomobject]@{Number=1;HealthStatus=[Health]::Healthy;OperationalStatus='Online';IsReadOnly=($global:change -eq 'e_read_only');IsOffline=$false;BusType='NVMe'} }
function global:Get-NetAdapter { [pscustomobject]@{InterfaceDescription='SECRET-adapter';Status='Up'} }
function global:Get-Volume { param($DriveLetter)
    $free = if ($global:change -eq 'space') { 5GB } else { 100GB }
    $all = foreach ($l in 'C','D','E','/') { [pscustomobject]@{DriveLetter=$l;DriveType='Fixed';SizeRemaining=$free;Size=500GB;HealthStatus=[Health]::Healthy;OperationalStatus='OK';FileSystem='NTFS'} }
    if ($DriveLetter) { $all | Where-Object { $_.DriveLetter -eq $DriveLetter } } else { $all } }
function global:Get-NetTCPConnection { @(445,3389) + $(if ($global:change -eq 'port') { 8876 }) | ForEach-Object { [pscustomobject]@{LocalPort=$_;LocalAddress='SECRET-address'} } }
function global:Get-SmbShare { @('AtlasBackup','C$','SECRET-share') | ForEach-Object { [pscustomobject]@{Name=$_;Path='D:\SECRET-path'} } }
function global:Get-SmbShareAccess { param($Name)
    if ($Name -eq 'AtlasBackup') { [pscustomobject]@{AccountName='SECRET-PC\atlas-backup';AccessControlType='Allow'}; if ($global:change -eq 'share') { [pscustomobject]@{AccountName='Everyone';AccessControlType='Allow'} } }
    else { [pscustomobject]@{AccountName='SECRET-PC\SECRET-user';AccessControlType='Allow'} } }
$options = @{ProjectRoot=@('D:\SECRET-projects','D:\not-there');EDrive='Checked';BackupFolder='D:\SECRET-backup';BackupPasswordSaved=($Change -ne 'password')}
if ($Change -eq 'backup') { $options.BackupFolder = 'D:\SECRET-gone' }
if ($Change -eq 'refused') { $options.ProjectRoot = @('D:\SECRET-refused') + $options.ProjectRoot }
if ($Change -eq 'e_drive') { $options.EDrive = 'Undecided' }
# Folders whose drive does not show in the first letter of the path. E: is not to be used in any of them.
$places = @{relative_e=@('E:\','SECRET-backup'); dot_e=@('E:\','.\SECRET-backup'); named_d_on_e=@('E:\','D-SECRET'); link_to_e=@('D:\','D:\SECRET-link'); relative_d=@('D:\','SECRET-backup'); dot_d=@('D:\','.\SECRET-backup')}
if ($places[$Change]) { $options.EDrive = 'NotUsed'; Set-Location $places[$Change][0]; $options.BackupFolder = $places[$Change][1] }
if ($Report) { $options.PrivateReport = $Report }
if ($Plain) { $options = @{} }
& $Script @options
exit $LASTEXITCODE
