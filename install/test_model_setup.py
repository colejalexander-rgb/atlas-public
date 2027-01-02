"""LOCAL-8 of LOCAL-01: Setup-Model.ps1 run against a pretend Windows desktop. Not a check on Windows itself."""
import base64, json, os, shutil, subprocess, tempfile, unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent/"Setup-Model.ps1"
PWSH = shutil.which("pwsh") or shutil.which("powershell")
# Functions stand in for the Windows commands. Each writes what it was asked to, and nothing leaves the test's folder.
PRETEND = r"""
$env:USERNAME = 'player'; $env:USERDOMAIN = 'PC'
function said($text) { Add-Content $env:SAID $text }
function tailscale { '100.100.0.0'; $global:LASTEXITCODE = 0 }
function curl.exe { said "download $($args[-1])"; Set-Content $args[-2] $args[-1] -NoNewline; $global:LASTEXITCODE = 0 }
function Get-FileHash($file) {
    $url = Get-Content $file -Raw
    $sum = switch -wildcard ($url) { '*llama*' { 'cad0fecb890914a5e32cf04291d42978d59bf6d82bf71a3013f842336313378e' }
        '*ngram*' { '537fac733dd303202d4d13e517fd27eb0726b4e6452a45ae6540fa5db067ba0e' }
        default { 'd7d93422aa6c6dc9b98aec2e641f4d623c01345e51a7252056694c794e09af11' } }
    if ($env:WRONG) { $sum = '0' }
    @{ Hash = $sum }
}
function Expand-Archive($zip, $to) { said 'unpack'; New-Item -ItemType Directory -Force $to | Out-Null }
function Start-Sleep {}
function Get-ScheduledTask { @{ State = 'Running' } }
function python { if ("$args" -like '*--version*' -or "$args" -like '*--check*') { $global:LASTEXITCODE = [int]($env:BADCHECK -and "$args" -like '*--check*'); return }; 'New-NetFirewallRule -DisplayName "Atlas model: only the server" -Action Block'; $global:LASTEXITCODE = 0 }
function Get-Command($name) { @{ Source = 'python' } }
function Split-Path($path, [switch]$Leaf) { if ($path -eq 'python') { return '.' }; Microsoft.PowerShell.Management\Split-Path $path -Leaf:$Leaf }
function icacls { said "private $($args[0])"; $global:LASTEXITCODE = 0 }
function Read-Host { 'made-up-sign-in-' + ('t' * 20) }
function Start-Process { said "administrator $($args[-1][-1])"; @{ ExitCode = 0 } }
"""

class Source(unittest.TestCase):
    def test_is_plain_text_and_takes_nothing_it_did_not_check(self):
        code = SCRIPT.read_text(encoding="ascii")
        self.assertNotRegex(code,r"(?i)Invoke-Expression|DownloadString|Invoke-WebRequest")
        self.assertNotIn("GetInt32(",code)      # Windows PowerShell 5.1 has no such method

@unittest.skipUnless(PWSH and os.name=="posix","PowerShell is not installed, so the setup itself did not run")
class Run(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.dir = Path(d.name)
        self.folder,self.said = self.dir/"AtlasModel",self.dir/"said.txt"
    def run_it(self,words,**env):
        code = PRETEND+f"\n& '{SCRIPT}' -Folder '{self.folder}' {words}"
        return subprocess.run([PWSH,"-NoProfile","-Command",code],capture_output=True,text=True,timeout=120,env={**os.environ,"SAID":str(self.said),**env})
    def lines(self): return self.said.read_text(encoding="utf-8-sig").splitlines() if self.said.exists() else []
    def admin(self): return base64.b64decode([l for l in self.lines() if l.startswith("administrator ")][-1].split()[1]).decode("utf-16-le")

    def test_sets_up_once_and_goes_on_where_it_stopped(self):
        words = "-Server 100.64.0.0 -Atlas https://atlas.example"
        r = self.run_it(words); self.assertEqual(r.returncode,0,r.stdout+r.stderr)
        key = (self.folder/"key").read_text(); self.assertRegex(key,r"^[0-9a-f]{64}$")
        self.assertNotIn(key,r.stdout)
        said = json.loads((self.folder/"config.json").read_text(encoding="utf-8-sig"))
        self.assertEqual((said["host"],said["name"],Path(said["model"]).name),("100.100.0.0","qwen4-35b-iq2_s","IQ2_S-00001-of-00002.gguf"))
        self.assertEqual(Path(said["table"]).name,"table.gguf")
        argument = [l for l in self.admin().splitlines() if "-Argument" in l][0]
        for part in ("model_host.py","--folder",str(self.folder)): self.assertIn(part,argument.split("-Argument")[1])
        admin = self.admin()
        for part in ("-RemoteAddress 100.64.0.0","-Action Block","Register-ScheduledTask","-RunLevel Limited"): self.assertIn(part,admin)
        downloads = [l for l in self.lines() if l.startswith("download")]
        self.assertEqual(len(downloads),3)
        self.assertEqual(self.run_it(words).returncode,0)
        self.assertEqual(([l for l in self.lines() if l.startswith("download")],(self.folder/"key").read_text()),(downloads,key))
    def test_a_wrong_checksum_deletes_the_file_and_starts_nothing(self):
        r = self.run_it("-Server 100.64.0.0 -Atlas https://atlas.example",WRONG="1")
        self.assertNotEqual(r.returncode,0); self.assertFalse(list(self.folder.glob("llama*.zip")))
        self.assertFalse([l for l in self.lines() if l.startswith("administrator")])
    def test_a_failed_check_is_not_called_set_up(self):
        r = self.run_it("-Server 100.64.0.0 -Atlas https://atlas.example",BADCHECK="1")
        self.assertNotEqual(r.returncode,0); self.assertNotIn("Set up.",r.stdout)
    def test_refuses_anything_but_a_plain_address(self):
        for words in ("-Server '100.64.0.0; calc' -Atlas https://atlas.example","-Server 100.64.0.0 -Atlas http://atlas.example"):
            r = self.run_it(words); self.assertNotEqual(r.returncode,0); self.assertEqual(self.lines(),[])
    def test_the_way_back_stops_and_removes(self):
        self.assertEqual(self.run_it("-Remove").returncode,0)
        for part in ("Unregister-ScheduledTask","Remove-NetFirewallRule","model_host.py"): self.assertIn(part,self.admin())

if __name__=="__main__": unittest.main()
