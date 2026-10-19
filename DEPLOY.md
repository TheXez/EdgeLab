# Running EdgeLab on a server

**Windows Server (the Hetzner box, 37.27.59.80):** `deploy\windows\install.ps1` as Administrator puts the code in
`C:\EdgeLab`, runs the daemon as a scheduled task at boot (restarts itself if it dies) and checks GitHub every
2 minutes (`deploy\windows\update.ps1`: pull, test, restart only if the tests pass). The repo is private, so the
box pulls over SSH with a read-only deploy key at `C:\EdgeLab-keys\deploy_key`, wired in with
`git config core.sshCommand`. jads.gg is served by Caddy (`X:\402 Payout\deploy\Caddyfile`); the `/edgelab/`
route with its login is `deploy\windows\Caddyfile.snippet`. Logs: `C:\EdgeLab\data\daemon.log` and `update.log`.
Restart by hand: `Stop-ScheduledTask EdgeLab; Start-ScheduledTask EdgeLab`.

# Running EdgeLab on a Linux server

EdgeLab runs 24/7 on a Linux box as a systemd service, behind nginx with a login, at
`https://jads.gg/edgelab/`. Every push to `main` on GitHub reaches the server within two
minutes: a timer pulls, runs the tests, and restarts the service only if they pass.

Tested layout: Ubuntu/Debian, Python 3.10+, nginx already serving `jads.gg` with a
certbot certificate. Everything below runs as root unless noted.

## 1. User, code, Python

```bash
adduser --system --group --home /opt/edgelab --shell /bin/bash edgelab
sudo -u edgelab -H bash -c '
  ssh-keygen -t ed25519 -N "" -f ~/.ssh/id_ed25519 -C edgelab-server
  cat ~/.ssh/id_ed25519.pub'
```

Add that public key as a **read-only deploy key** on the GitHub repo
(Settings → Deploy keys). Then:

```bash
sudo -u edgelab -H bash -c '
  cd /opt/edgelab
  git clone git@github.com:TheXez/EdgeLab.git .
  python3 -m venv .venv
  .venv/bin/pip install -r requirements.txt'
```

`pystray` and `pillow` install fine but stay unused on a headless box: the daemon detects
that no tray is available and runs in the foreground, which is what systemd wants.

## 2. Settings and data

```bash
sudo -u edgelab -H bash -c 'cd /opt/edgelab && cat > config.json <<EOF
{
  "tray": false,
  "dashboard_port": 8765
}
EOF'
```

Anything else (Telegram, Claude API key, GoldRush, WhatsApp) goes in the same file; the
keys are the ones the desktop menu writes. Desktop toasts don't exist on a server, so set up
Telegram if you want alerts: `sudo -u edgelab /opt/edgelab/.venv/bin/python -m edgelab telegram-setup`.

The database lives in `/opt/edgelab/data/`. A fresh server starts empty and needs a few hours
of downloads before it has anything to say. To keep your history, stop EdgeLab on the PC, then
copy the database once:

```bash
# on the PC (PowerShell), after EdgeLab is stopped:
scp "E:\EdgeLab\dist\EdgeLab\data\edgelab.db" root@37.27.59.80:/opt/edgelab/data/
# on the server:
chown edgelab:edgelab /opt/edgelab/data/edgelab.db
```

## 3. The service and the auto-updater

```bash
cp /opt/edgelab/deploy/edgelab.service /opt/edgelab/deploy/edgelab-update.service /opt/edgelab/deploy/edgelab-update.timer /etc/systemd/system/
chmod +x /opt/edgelab/deploy/update.sh
echo 'edgelab ALL=(root) NOPASSWD: /bin/systemctl restart edgelab' > /etc/sudoers.d/edgelab
chmod 440 /etc/sudoers.d/edgelab
systemctl daemon-reload
systemctl enable --now edgelab edgelab-update.timer
systemctl status edgelab --no-pager
```

What the updater does (`deploy/update.sh`, every 2 minutes): fetch `origin/main`; if it
moved, `git reset --hard` to it, reinstall requirements if they changed, run the test suite,
and restart the service only when the tests pass. A failing push is rolled back and the
running version stays up. Its log: `journalctl -u edgelab-update -n 20`.

## 4. nginx: HTTPS, login, the `/edgelab/` path

```bash
apt-get install -y apache2-utils
htpasswd -c /etc/nginx/edgelab.htpasswd xez          # choose the dashboard password here
```

Open the server block that serves `jads.gg` on 443 (usually under
`/etc/nginx/sites-enabled/`) and add, inside it:

```nginx
include /opt/edgelab/deploy/nginx-edgelab.conf;
```

Then `nginx -t && systemctl reload nginx`. The dashboard only listens on `127.0.0.1:8765`, so
nginx with the login is the only way in. The pages resolve their API calls relative to the
`/edgelab/` mount, so no further configuration is needed for the sub-path.

## 5. Check

- `https://jads.gg/edgelab/` asks for the password, then shows the dashboard; the status line
  turns green within a minute.
- `https://jads.gg/edgelab/deck` is the Deck.
- `journalctl -u edgelab -f` streams the engine log (the same lines as the Activity tab).
- Push a commit to `main`; within two minutes `journalctl -u edgelab-update -n 5` shows the
  update and the version next to the EdgeLab name changes.

## Operating it

| Need | Command |
|---|---|
| Restart | `systemctl restart edgelab` |
| Stop / start | `systemctl stop edgelab` / `systemctl start edgelab` |
| Engine log | `journalctl -u edgelab -f` |
| Update now | `sudo -u edgelab /opt/edgelab/deploy/update.sh` |
| Pin a version | `systemctl disable --now edgelab-update.timer`, then manage git by hand |
| Database size | `du -h /opt/edgelab/data/` (plan for 10+ GB; it grows with history) |

Claude Desktop on the PC can keep its MCP connection to a local copy, but the server is the
source of truth once it runs; don't run both against the same database.
