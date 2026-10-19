# Prompt for Claude Code on the server

Paste this into Claude Code running on the Hetzner box (as root, or a user with sudo).
It assumes the repository is private on GitHub at `TheXez/EdgeLab` and that `jads.gg` is
already served by nginx with a certbot certificate on this machine.

---

Deploy EdgeLab on this server following `DEPLOY.md` in the repository
https://github.com/TheXez/EdgeLab (private; I will add the deploy key you generate).

Goal: EdgeLab runs 24/7 as a systemd service, reachable only at
https://jads.gg/edgelab/ behind HTTP basic auth, and every push to `main` is live
within two minutes via the `edgelab-update.timer` in `deploy/`.

Do it in this order and stop to ask me where noted:

1. Create the `edgelab` system user with home `/opt/edgelab`, generate an ed25519 SSH key
   for it, print the public key, and STOP: I will add it as a read-only deploy key on GitHub
   and tell you when done.
2. Clone the repo into `/opt/edgelab` as that user, create `.venv` with python3 (3.10+),
   install `requirements.txt`. Confirm `python -m unittest discover tests` passes there.
3. Write `/opt/edgelab/config.json` with `{"tray": false, "dashboard_port": 8765}`.
   Do not add any API keys; I will add Telegram and Claude keys myself later.
4. Install the systemd units from `deploy/` (`edgelab.service`, `edgelab-update.service`,
   `edgelab-update.timer`), the sudoers line that lets the `edgelab` user restart the
   service, make `deploy/update.sh` executable, `daemon-reload`, enable and start both the
   service and the timer. Show me `systemctl status edgelab` and the last 20 lines of
   `journalctl -u edgelab`.
5. Install `apache2-utils`, create `/etc/nginx/edgelab.htpasswd` for user `xez` with a
   password you generate (24 random characters) and show me the password ONCE, then include
   `/opt/edgelab/deploy/nginx-edgelab.conf` inside the existing 443 server block for
   `jads.gg`. Run `nginx -t` and reload nginx. Do not touch any other site on this box.
6. Verify from the server: `curl -u xez:<password> -I https://jads.gg/edgelab/` returns 200
   and `curl -s -u xez:<password> https://jads.gg/edgelab/api/overview` returns JSON with
   `"running": true` (give it a minute after the start). Also check
   `https://jads.gg/edgelab/deck` returns 200.
7. Test the auto-update path without waiting: run
   `sudo -u edgelab /opt/edgelab/deploy/update.sh` and show its output; then show
   `systemctl list-timers edgelab-update.timer`.

Report at the end: the public URL, the username, where the logs are, and how to stop or
restart the service. Do not push anything to GitHub from this machine; the deploy key is
read-only on purpose.
