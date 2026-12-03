#!/usr/bin/env bash
# Монтирует /srv/cluster с head-ноды на всех воркерах.
# Запуск на любой машине, откуда есть ssh: bash bootstrap/nfs.sh
source "$(dirname "$0")/common.sh"

log "Проверяем экспорт на $HEAD_IP"
ssh_cmd "$HEAD_IP" "test -d /srv/cluster && echo ok" || die "нет /srv/cluster на head"

while read -r ip; do
  [[ -z "$ip" ]] && continue
  log "mount $ip"
  ssh_cmd "$ip" "sudo mkdir -p /srv/cluster && \
    grep -q '$HEAD_IP:/srv/cluster' /etc/fstab || \
    echo '$HEAD_IP:/srv/cluster /srv/cluster nfs defaults,noatime 0 0' | sudo tee -a /etc/fstab >/dev/null && \
    sudo mount -a"
  ssh_cmd "$ip" "df -h /srv/cluster | tail -1"
done < <(worker_ips)

log "Готово"
