#!/usr/bin/env bash
# Подготовка воркера: k3s agent, MPI, агент мониторинга.
# Запуск: sudo bash bootstrap/worker.sh <IP_главной>
source "$(dirname "$0")/common.sh"

require_root

HEAD="${1:-$HEAD_IP}"
TOKEN=""

for candidate in "$ROOT/run/k3s-token" /vagrant/k3s-token; do
  [[ -f "$candidate" ]] && TOKEN="$(tr -d '\n' < "$candidate")" && break
done

if [[ -z "$TOKEN" ]]; then
  echo "Нет токена k3s. Сначала выполни bootstrap/head.sh на $HEAD" >&2
  echo "Или передай токен: K3S_TOKEN=xxx sudo -E bash bootstrap/worker.sh $HEAD" >&2
  TOKEN="${K3S_TOKEN:-}"
fi
[[ -n "$TOKEN" ]] || die "Токен не найден"

log "Ставим базовые пакеты"
apt-get update -qq
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq \
  curl openssh-server iperf3 sysbench python3-pip git >/dev/null

log "Присоединяемся к k3s ($HEAD)"
export INSTALL_K3S_VERSION="${K3S_VERSION:-v1.31.4+k3s1}"
export INSTALL_K3S_EXEC="agent --node-name $(hostname)"
K3S_URL="https://${HEAD}:6443" K3S_TOKEN="$TOKEN" curl -sfL https://get.k3s.io | sh -

log "Ставим MPI"
apt-get install -y -qq libopenmpi-dev openmpi-bin >/dev/null
pip3 install --break-system-packages -q mpi4py

log "Устанавливаем агент мониторинга"
AGENT_PORT="$AGENT_PORT" bash "$ROOT/scripts/install-agent.sh"

log "Готово. Проверь: kubectl --server https://${HEAD}:6443 get nodes"
