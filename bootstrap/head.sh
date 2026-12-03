#!/usr/bin/env bash
# Подготовка главной ноды: k3s server, MPI, агент мониторинга.
# Запуск: sudo bash bootstrap/head.sh
source "$(dirname "$0")/common.sh"

require_root

log "Обновляем пакеты"
apt-get update -qq
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq \
  curl openssh-server rsync iperf3 sysbench nfs-kernel-server \
  python3-pip git >/dev/null

log "Ставим k3s server"
export INSTALL_K3S_VERSION="${K3S_VERSION:-v1.31.4+k3s1}"
export INSTALL_K3S_EXEC="server --disable traefik --node-name ${HEAD_NAME:-pi5-head}"
curl -sfL https://get.k3s.io | sh -

mkdir -p /srv/cluster
chmod 0755 /srv/cluster
grep -q '/srv/cluster' /etc/exports || \
  echo "/srv/cluster 10.0.0.0/24(rw,sync,no_subtree_check,no_root_squash)" >> /etc/exports
exportfs -ra || true

log "Ставим MPI и mpi4py"
apt-get install -y -qq libopenmpi-dev openmpi-bin >/dev/null
pip3 install --break-system-packages -q mpi4py

log "Копируем токен k3s"
mkdir -p "$ROOT/run"
cp /var/lib/rancher/k3s/server/node-token "$ROOT/run/k3s-token"
chown -R "$CLUSTER_USER":"$CLUSTER_USER" "$ROOT/run"
chmod 0700 "$ROOT/run"
chmod 0600 "$ROOT/run/k3s-token"

log "Ставим агент мониторинга"
AGENT_PORT="$AGENT_PORT" bash "$ROOT/scripts/install-agent.sh"

log "Готово. Токен: $ROOT/run/k3s-token"
log "Скопируй проект на воркеры и запусти: sudo bash bootstrap/worker.sh $HEAD_IP"
