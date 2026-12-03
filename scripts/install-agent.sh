#!/usr/bin/env bash
# Ручная установка агента мониторинга без полной перенастройки ноды.
# sudo bash scripts/install-agent.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PORT="${AGENT_PORT:-9101}"

cp "$ROOT/monitoring/agent.py" /usr/local/bin/rpi-cluster-agent
chmod 0755 /usr/local/bin/rpi-cluster-agent

cp "$ROOT/systemd/rpi-cluster-agent.service" /etc/systemd/system/rpi-cluster-agent.service
sed -i "s/AGENT_PORT=9101/AGENT_PORT=$PORT/g" /etc/systemd/system/rpi-cluster-agent.service

systemctl daemon-reload
systemctl enable --now rpi-cluster-agent
systemctl status --no-pager rpi-cluster-agent || true
