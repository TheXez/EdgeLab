# Handover: EdgeLab on this server (for Claude Code running on the Hetzner box)

You are on the Windows Server at 37.27.59.80. EdgeLab (a Hyperliquid perps research tool, private repo
`TheXez/EdgeLab`) is installed here and served at https://jads.gg/edgelab/ . This file is the state of things as
of 2026-10-19 21:00 UTC+3, written by the Claude session that set it up from the owner's PC over RDP.

## Layout

| What | Where |
|---|---|
| Code (git checkout of `main`) | `C:\EdgeLab` |
| Python venv | `C:\EdgeLab\.venv` (Python 3.12.2 at `C:\Program Files\Python312`) |
| Settings | `C:\EdgeLab\config.json` (`{"tray": false, "dashboard_port": 8765}`; no API keys yet) |
| Database + logs | `C:\EdgeLab\data\` (`edgelab.db`, `daemon.log`, `update.log`, `tests.log`) |
| Git deploy key (read-only on GitHub) | `C:\EdgeLab-keys\deploy_key`, `known_hosts` next to it; wired via `git config core.sshCommand` in the repo |
| Git | MinGit 2.56 at `C:\Git\cmd` (on the machine PATH); `core.pager` is off globally |
| Web server | Caddy 2.11.7, config `X:\402 Payout\deploy\Caddyfile`, started as `caddy run --config ... --adapter caddyfile`. A backup from before EdgeLab: `Caddyfile.bak-edgelab` |
| EdgeLab route | inside the `jads.gg { ... }` block: `redir /edgelab /edgelab/` and `handle_path /edgelab/* { basic_auth { xez <bcrypt> } reverse_proxy 127.0.0.1:8765 }` |
| Dashboard | listens on 127.0.0.1:8765 only; the login in Caddy is the only way in |

## The two scheduled tasks (run as SYSTEM)

- **`EdgeLab`**: `C:\EdgeLab\.venv\Scripts\python.exe -m edgelab daemon`, at startup, restarts within a minute if it
  dies. Restart by hand: `Stop-ScheduledTask EdgeLab; Start-Sleep 6; Start-ScheduledTask EdgeLab`.
- **`EdgeLab Update`**: every 2 minutes runs `C:\EdgeLab\deploy\windows\update.ps1`: `git fetch`; if `origin/main`
  moved, `git reset --hard`, reinstall requirements if they changed, run the test suite through `cmd` (judged by
  exit code only), and restart the `EdgeLab` task if the tests pass; otherwise roll back. It logs to
  `C:\EdgeLab\data\update.log` as `updating a -> b` then `restarted at b` (or `tests failed; kept a`).

## What already went wrong, and was fixed

1. `config.json` written with a UTF-8 BOM broke the tests (fixed: code tolerates it, installer writes none).
2. The updater pulled every push but never restarted: the test runner's stderr, under
   `$ErrorActionPreference = "Stop"`, aborted the script one line before the restart. Fixed in commit `65a05b8`
   (tests run via `cmd /c`). Proven after the fix: a push at 20:56:39 was live at 20:57:12.

## How to check "is the site current?"

```powershell
git -C C:\EdgeLab --no-pager log --oneline -1          # commit on disk
Get-Content C:\EdgeLab\data\update.log | Select-Object -Last 5
Get-ScheduledTaskInfo 'EdgeLab Update' | Select-Object LastRunTime,LastTaskResult,NextRunTime
(Invoke-WebRequest -UseBasicParsing http://127.0.0.1:8765/api/overview).Content   # "version" is what the running process serves
```

The running process serves the code it started with. If `git log` is ahead of the version the API reports, the
daemon was not restarted after the pull: restart it by hand (above) and read `update.log` for why.
Browser side: the pages set `Cache-Control: no-store`, but a hard refresh (Ctrl+F5) rules out a stale tab.

## Rules of the road

- Do not push from this machine; the deploy key is read-only on purpose. Changes are made on the owner's PC and
  pushed to `main`; this box only pulls.
- Do not touch anything outside `C:\EdgeLab`, `C:\EdgeLab-keys` and the EdgeLab lines of the Caddyfile. Other
  services on this box (game servers, OmegaManager, the 402 Payout site/API) are not yours.
- The dashboard login (`xez`) is in the Caddyfile as a bcrypt hash; change it with `caddy hash-password` and
  `caddy reload --config Caddyfile --adapter caddyfile` from `X:\402 Payout\deploy`.
- The database starts empty on this box; it fills in over hours. The owner's PC copy can be copied into
  `C:\EdgeLab\data\edgelab.db` with the task stopped if history matters.
