#!/usr/bin/env bash
# Генерирует hostfile из inventory.env и проверяет MPI через mpirun.
# Запуск на head-ноде: bash bootstrap/mpi.sh
source "$(dirname "$0")/common.sh"

OUT="$ROOT/mpi/hostfile"
: > "$OUT"

echo "$HEAD_IP slots=4" >> "$OUT"
while read -r ip; do
  [[ -n "$ip" ]] && echo "$ip slots=4" >> "$OUT"
done < <(worker_ips)

log "hostfile: $OUT"
cat "$OUT"

log "Проверка ssh без пароля"
for ip in $(all_ips); do
  if ssh_cmd "$ip" true; then
    log "  ok  $ip"
  else
    die "нет ssh на $ip (настрой ключи: ssh-copy-id $CLUSTER_USER@$ip)"
  fi
done

if command -v mpirun >/dev/null 2>&1; then
  log "Запускаем mpi/ping.py"
  mpirun --hostfile "$OUT" -np 4 python3 "$ROOT/mpi/ping.py"
else
  log "mpirun не найден, пропускаю проверку"
fi
