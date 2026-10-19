#!/usr/bin/env bash
# Pull the latest main and restart EdgeLab only when something actually changed.
# Run by edgelab-update.timer every 2 minutes. Safe to run by hand.
set -euo pipefail
cd /opt/edgelab
git fetch --quiet origin main
if [ "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)" ]; then
  exit 0
fi
echo "$(date -Is) updating $(git rev-parse --short HEAD) -> $(git rev-parse --short origin/main)"
git reset --hard --quiet origin/main
if ! git diff --quiet HEAD@{1} HEAD -- requirements.txt; then
  .venv/bin/pip install --quiet -r requirements.txt
fi
# tests gate the restart: a broken push never takes the live engine down
if .venv/bin/python -m unittest discover tests >/tmp/edgelab-tests.log 2>&1; then
  sudo /bin/systemctl restart edgelab
  echo "$(date -Is) restarted at $(git rev-parse --short HEAD)"
else
  echo "$(date -Is) tests failed; keeping the running version (see /tmp/edgelab-tests.log)"
  git reset --hard --quiet HEAD@{1}
fi
