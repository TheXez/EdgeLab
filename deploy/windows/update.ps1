# Pull the latest main and restart EdgeLab only when something actually changed. Run by the "EdgeLab Update"
# scheduled task every 2 minutes; safe to run by hand. A push whose tests fail is rolled back and the running
# version stays up.
$ErrorActionPreference = "Stop"
$Root = "C:\EdgeLab"
Set-Location $Root
$log = "$Root\data\update.log"
New-Item -ItemType Directory -Force "$Root\data" | Out-Null
function Log($m) { "$(Get-Date -Format s) $m" | Add-Content $log }

git fetch --quiet origin main
$here = git rev-parse HEAD
$there = git rev-parse origin/main
if ($here -eq $there) { exit 0 }
Log "updating $($here.Substring(0,7)) -> $($there.Substring(0,7))"
git reset --hard --quiet origin/main
git diff --quiet $here HEAD -- requirements.txt
if ($LASTEXITCODE -ne 0) { & "$Root\.venv\Scripts\pip" install --quiet -r requirements.txt }
# unittest reports on stderr; with ErrorActionPreference=Stop that aborted the script before the restart,
# so run it through cmd and judge by the exit code only
cmd /c "`"$Root\.venv\Scripts\python.exe`" -m unittest discover tests > `"$Root\data\tests.log`" 2>&1"
if ($LASTEXITCODE -eq 0) {
    Stop-ScheduledTask -TaskName "EdgeLab" -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 5
    Start-ScheduledTask -TaskName "EdgeLab"
    Log "restarted at $($there.Substring(0,7))"
} else {
    git reset --hard --quiet $here
    Log "tests failed; kept $($here.Substring(0,7)) (see data\tests.log)"
}
