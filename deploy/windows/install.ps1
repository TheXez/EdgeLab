# EdgeLab on Windows Server: install once, as Administrator.
#   powershell -ExecutionPolicy Bypass -File install.ps1
# Puts the code in C:\EdgeLab, runs the daemon as a scheduled task at boot (restarts itself on failure),
# and checks GitHub every 2 minutes for a new main (deploy\windows\update.ps1). nginx is configured separately.
$ErrorActionPreference = "Stop"
$Root = "C:\EdgeLab"
$Repo = "https://github.com/TheXez/EdgeLab.git"

foreach ($tool in "git", "python") {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) { throw "$tool is not on PATH. Install it (winget install Git.Git / Python.Python.3.12) and rerun." }
}
if (-not (Test-Path "$Root\.git")) {
    git clone $Repo $Root
}
Set-Location $Root
if (-not (Test-Path "$Root\.venv")) { python -m venv .venv }
& "$Root\.venv\Scripts\pip" install --quiet -r requirements.txt
if (-not (Test-Path "$Root\config.json")) {
    [IO.File]::WriteAllText("$Root\config.json", '{ "tray": false, "dashboard_port": 8765 }')   # no BOM: Python's JSON parser rejects one
}
& "$Root\.venv\Scripts\python" -m unittest discover tests
if ($LASTEXITCODE -ne 0) { throw "tests failed; not installing" }

# the daemon: runs as SYSTEM whether or not anyone is logged in, restarts within a minute if it dies
$py = "$Root\.venv\Scripts\python.exe"
$act = New-ScheduledTaskAction -Execute $py -Argument "-m edgelab daemon" -WorkingDirectory $Root
$trg = New-ScheduledTaskTrigger -AtStartup
$set = New-ScheduledTaskSettingsSet -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew -StartWhenAvailable
$pri = New-ScheduledTaskPrincipal -UserId "SYSTEM" -RunLevel Highest
Register-ScheduledTask -TaskName "EdgeLab" -Action $act -Trigger $trg -Settings $set -Principal $pri -Force | Out-Null

# the updater: every 2 minutes, pull main if it moved, run the tests, restart the daemon only if they pass
$act2 = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$Root\deploy\windows\update.ps1`"" -WorkingDirectory $Root
$trg2 = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 2)
$set2 = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Minutes 20) -MultipleInstances IgnoreNew -StartWhenAvailable
Register-ScheduledTask -TaskName "EdgeLab Update" -Action $act2 -Trigger $trg2 -Settings $set2 -Principal $pri -Force | Out-Null

Start-ScheduledTask -TaskName "EdgeLab"
Start-Sleep -Seconds 8
Get-ScheduledTask -TaskName "EdgeLab", "EdgeLab Update" | Format-Table TaskName, State -AutoSize
try { (Invoke-WebRequest -UseBasicParsing http://127.0.0.1:8765/api/overview -TimeoutSec 10).Content.Substring(0, 120) } catch { "dashboard not answering yet: $_" }
"Installed. Log: $Root\data\daemon.log   Update log: $Root\data\update.log"
