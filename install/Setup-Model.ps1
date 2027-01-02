# Sets up the model on the owner's Windows desktop, LOCAL-01. Run it only with the owner's yes, as the user who plays.
#   Setup-Model.ps1 -Server 100.x.y.z -Atlas https://name.tailnet.ts.net     set up, or finish a setup that stopped
#   Setup-Model.ps1 -Server ... -Atlas ... -Build IQ3_XXS                     the larger file, for a second trial
#   Setup-Model.ps1 ... -NewSignIn                                   after a restore or a refused sign-in
#   Setup-Model.ps1 -Remove                                                  take it away again
# Nothing costs money. It downloads about 35 GB and checks every file against its checksum. HOST.md section 17.
param(
    [string]$Server, [string]$Atlas, [string]$Folder = (Join-Path $HOME 'AtlasModel'),
    [ValidateSet('IQ2_S','IQ3_XXS')][string]$Build = 'IQ2_S', [switch]$Remove, [switch]$NewSignIn
)
$ErrorActionPreference = 'Stop'
$llama = 'https://github.com/ggml-org/llama.cpp/releases/download/b13806/llama-b13806-bin-win-vulkan-x64.zip'
$llamaSum = 'cad0fecb890914a5e32cf04291d42978d59bf6d82bf71a3013f842336313378e'
$from = 'https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF/resolve/main'
$sums = @{ IQ2_S = 'd7d93422aa6c6dc9b98aec2e641f4d623c01345e51a7252056694c794e09af11'
           IQ3_XXS = '6c9edd5ee7913f23bb57160408b0f9c7acf9d92354b84dcaba7bdbc0a0e5b033' }
$tableSum = '537fac733dd303202d4d13e517fd27eb0726b4e6452a45ae6540fa5db067ba0e'

function Fetch($url, $file, $sum) {
    if ((Test-Path $file) -and (Get-FileHash $file).Hash -eq $sum) { return }
    Write-Host "Downloading $(Split-Path $file -Leaf)"
    & curl.exe -L --fail -C - -o $file $url
    if ($LASTEXITCODE -ne 0) { throw "The download stopped. Run this again to go on: $url" }
    if ((Get-FileHash $file).Hash -ne $sum) { Remove-Item $file; throw "Wrong checksum, so the file was deleted: $url" }
}
# Also doubles the curly quotes that end a string in PowerShell.
function Quote($text) { "'" + [Management.Automation.Language.CodeGeneration]::EscapeSingleQuotedStringContent($text) + "'" }
function Private($file) {
    & icacls $file /inheritance:r /grant:r "$($env:USERNAME):F" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Could not make $file private" }
}
function AsAdministrator($lines) {
    $code = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes("`$ErrorActionPreference='Stop'`n" + ($lines -join "`n")))
    $done = Start-Process powershell -Verb RunAs -Wait -PassThru -ArgumentList '-NoProfile', '-EncodedCommand', $code
    if ($done.ExitCode -ne 0) { throw 'The administrator part did not finish' }
}

if ($Remove) {
    AsAdministrator @(
        "Unregister-ScheduledTask -TaskName 'Atlas model' -Confirm:`$false -ErrorAction SilentlyContinue"
        "Get-CimInstance Win32_Process | Where-Object { `$_.CommandLine -like '*model_host.py*' -and `$_.Name -like 'python*' } | ForEach-Object { Stop-Process -Id `$_.ProcessId -Force }"
        "Remove-NetFirewallRule -DisplayName 'Atlas model*' -ErrorAction SilentlyContinue")
    Write-Host "Stopped and removed. Now delete $Folder, remove the two ATLAS_MODEL lines on the server and revoke model-host in Atlas."
    return
}

# Both go into commands, one of them run as administrator, so only their plain shape is taken.
if ($Server -notmatch '^100\.\d{1,3}\.\d{1,3}\.\d{1,3}$') { throw "-Server is the server's Tailscale address, which begins with 100." }
if ($Atlas -notmatch '^https://[A-Za-z0-9.-]+$') { throw "-Atlas is Atlas's address, as https://name.tailnet.ts.net" }
$desk = @(& tailscale ip -4)[0]
if ($desk -notmatch '^100\.') { throw 'Tailscale gave no address for this computer' }
$python = (Get-Command python).Source
& $python --version | Out-Null      # the Store's placeholder is found by name but runs nothing
if ($LASTEXITCODE -ne 0) { throw 'Python is not installed' }
$pythonw = Join-Path (Split-Path $python) 'pythonw.exe'
$helper = Join-Path $PSScriptRoot 'model_host.py'

New-Item -ItemType Directory -Force $Folder | Out-Null
$token = Join-Path $Folder 'token'
if ($NewSignIn -or -not (Test-Path $token)) {
    $said = (Read-Host 'Paste the model-host sign-in from Atlas').Trim()
    if ($said.Length -lt 20) { throw 'That is not a sign-in' }
    Set-Content $token $said -NoNewline -Encoding ascii
    Private $token
}
# Named by the version, so that a newer one is downloaded and unpacked beside the old.
$version = ($llama -split '/')[-2]
$zip = Join-Path $Folder "llama-$version.zip"
Fetch $llama $zip $llamaSum
$unpacked = Join-Path $Folder "llama-$version"
$exe = Join-Path $unpacked 'llama-server.exe'
if (-not (Test-Path (Join-Path $unpacked 'done'))) {
    Expand-Archive $zip $unpacked -Force
    Set-Content (Join-Path $unpacked 'done') $version
}

# The model is two files. The second is a table read from the disk, the same for every build, given with --ple.
$model = Join-Path $Folder "$Build-00001-of-00002.gguf"
$table = Join-Path $Folder 'table.gguf'
Fetch "$from/Qwen4-35B-A3B-GSQ-RCO-$Build-00001-of-00002.gguf" $model $sums[$Build]
Fetch "$from/ngram/Qwen4-35B-A3B-ngram-Q8_0.gguf" $table $tableSum

$key = Join-Path $Folder 'key'
if (-not (Test-Path $key)) {
    $bytes = New-Object byte[] 32
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    Set-Content $key (($bytes | ForEach-Object { '{0:x2}' -f $_ }) -join '') -NoNewline -Encoding ascii
}
Private $key
Private $token
@{ atlas = $Atlas; host = $desk; name = "qwen4-35b-$($Build.ToLower())"; server = $exe; model = $model; table = $table } |
    ConvertTo-Json | Set-Content (Join-Path $Folder 'config.json') -Encoding utf8

# The rules come before the model first starts, so that Windows does not ask about it.
$block = & $python $helper --firewall $Server
if ($LASTEXITCODE -ne 0 -or @($block).Count -ne 1 -or $block -notmatch '^New-NetFirewallRule [\w :"\-.,]+$') { throw 'The firewall rule could not be written' }
$me = "$env:USERDOMAIN\$env:USERNAME"
$argument = Quote "`"$helper`" --folder `"$Folder`""
AsAdministrator @(
    "Remove-NetFirewallRule -DisplayName 'Atlas model*' -ErrorAction SilentlyContinue"
    "New-NetFirewallRule -DisplayName 'Atlas model: the server' -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8878 -RemoteAddress $Server -Program $(Quote $exe) | Out-Null"
    "$block | Out-Null"
    "`$do = New-ScheduledTaskAction -Execute $(Quote $pythonw) -Argument $argument"
    "`$how = New-ScheduledTaskSettingsSet -ExecutionTimeLimit 0 -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -AllowStartIfOnBatteries"
    "`$who = New-ScheduledTaskPrincipal -UserId $(Quote $me) -LogonType Interactive -RunLevel Limited"
    "Stop-ScheduledTask -TaskName 'Atlas model' -ErrorAction SilentlyContinue"
    "Start-Sleep -Seconds 5"      # the old copy holds its name until it has ended
    "Register-ScheduledTask -TaskName 'Atlas model' -Action `$do -Settings `$how -Principal `$who -Trigger (New-ScheduledTaskTrigger -AtLogOn -User $(Quote $me)) -Force | Out-Null"
    "Start-ScheduledTask -TaskName 'Atlas model'")

& $python $helper --folder $Folder --check
if ($LASTEXITCODE -ne 0) { throw 'The check failed, so the setup is not finished. The line above says why' }
Start-Sleep -Seconds 5
if ((Get-ScheduledTask -TaskName 'Atlas model').State -ne 'Running') { throw "The helper is not running. See $Folder\log.txt" }
Write-Host "`nSet up. On the server add these two lines to Atlas's .env, the key being the text of $key"
Write-Host "ATLAS_MODEL_URL=http://$($desk):8878"
Write-Host 'ATLAS_MODEL_KEY='
