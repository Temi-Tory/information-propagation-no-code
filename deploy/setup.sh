#!/usr/bin/env bash
# One-shot setup of the hosted workbench on a fresh Ubuntu 24.04 VM. Run as root, with this
# repo already at /opt/infoprop/app:
#
#   bash /opt/infoprop/app/deploy/setup.sh
#
# Safe to re-run: it rebuilds the UI, re-instantiates the server environment and restarts
# the service. Preloaded sessions under server/temp_uploads are left alone.
set -euo pipefail

APP=/opt/infoprop/app
JULIA_CHANNEL=1.12
NODE_MAJOR=22

as_infoprop() { sudo -u infoprop -H bash -lc "$*"; }

echo "== packages"
export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get install -y -q curl git python3 ufw gnupg debian-keyring debian-archive-keyring apt-transport-https

if ! command -v caddy >/dev/null; then
    curl -1sLf https://dl.cloudsmith.io/public/caddy/stable/gpg.key | gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
    curl -1sLf https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt > /etc/apt/sources.list.d/caddy-stable.list
    apt-get update -q && apt-get install -y -q caddy
fi

if ! command -v node >/dev/null || [[ "$(node -v)" != v${NODE_MAJOR}.* ]]; then
    curl -fsSL "https://deb.nodesource.com/setup_${NODE_MAJOR}.x" | bash -
    apt-get install -y -q nodejs
fi

echo "== swap (headroom for the UI build next to a running server)"
if ! swapon --show | grep -q /swapfile; then
    fallocate -l 4G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
    grep -q /swapfile /etc/fstab || echo "/swapfile none swap sw 0 0" >> /etc/fstab
fi

echo "== service user + Julia"
id infoprop >/dev/null 2>&1 || useradd --system --home-dir /opt/infoprop --shell /bin/bash infoprop
chown -R infoprop:infoprop /opt/infoprop
chmod 755 /opt/infoprop
if [[ ! -x /opt/infoprop/.juliaup/bin/julia ]]; then
    as_infoprop "curl -fsSL https://install.julialang.org | sh -s -- --yes --default-channel ${JULIA_CHANNEL}"
fi

echo "== build UI"
as_infoprop "cd $APP/frontend && npm ci --no-audit --no-fund && npx nx build info-prop-ui --skip-nx-cache"

echo "== server environment (first time: several minutes)"
# ProbabilityBoundsAnalysis prints a precompile error on Julia 1.12 (known upstream); it loads
# interpreted and works. Don't let that abort the script.
as_infoprop "cd $APP/server && /opt/infoprop/.juliaup/bin/julia --project=. -e 'using Pkg; Pkg.instantiate(); try Pkg.precompile() catch e; @warn e end'"

echo "== firewall"
ufw allow OpenSSH >/dev/null
ufw allow 80/tcp >/dev/null
ufw allow 443/tcp >/dev/null
ufw --force enable >/dev/null

echo "== services"
install -m 644 "$APP/deploy/Caddyfile" /etc/caddy/Caddyfile
install -m 644 "$APP/deploy/infoprop.service" "$APP/deploy/infoprop-cleanup.service" "$APP/deploy/infoprop-cleanup.timer" /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now infoprop-cleanup.timer
systemctl enable infoprop
systemctl restart infoprop
systemctl reload caddy || systemctl restart caddy

echo "== waiting for the server (first start ~1-2 min)"
for _ in $(seq 1 60); do
    curl -fs http://127.0.0.1:8080/health >/dev/null && { echo "server up"; break; }
    sleep 5
done
curl -fs http://127.0.0.1:8080/health || { echo "server not up yet: journalctl -u infoprop -f"; exit 1; }
echo
echo "done. next: preload (see deploy/README.md)"
