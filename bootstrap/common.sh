#!/usr/bin/env bash
# Общие функции для скриптов разворачивания.
# Не запускать напрямую.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
INVENTORY="${INVENTORY:-$ROOT/inventory.env}"

if [[ ! -f "$INVENTORY" ]]; then
  echo "Нет инвентаря: $INVENTORY" >&2
  echo "Скопируй inventory.example.env -> inventory.env и заполни IP." >&2
  exit 1
fi

# shellcheck disable=SC1090
source "$INVENTORY"

: "${CLUSTER_USER:=pi}"
: "${SSH_KEY:=$HOME/.ssh/id_rsa}"
: "${HEAD_IP:=10.0.0.1}"
: "${WORKERS:=}"
: "${AGENT_PORT:=9101}"

log() { printf '[%s] %s\n' "$(date +%H:%M:%S)" "$*"; }
die() { echo "FAIL: $*" >&2; exit 1; }

ssh_cmd() {
  local host="$1"; shift
  ssh -i "$SSH_KEY" \
      -o StrictHostKeyChecking=accept-new \
      -o ConnectTimeout=5 \
      -o BatchMode=yes \
      "$CLUSTER_USER@$host" "$@"
}

# Список IP воркеров из пары "имя IP"
worker_ips() {
  local out=()
  local item
  for item in $WORKERS; do
    if [[ "$item" =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
      out+=("$item")
    fi
  done
  printf '%s\n' "${out[@]}"
}

all_ips() {
  printf '%s\n' "$HEAD_IP"
  worker_ips
}

require_root() {
  [[ $EUID -eq 0 ]] || die "Запусти с sudo"
}

remote() {
  local host="$1"; shift
  # Команды с sudo на удалённой машине
  ssh_cmd "$host" "sudo -n bash -s" <<<"$*"
}
