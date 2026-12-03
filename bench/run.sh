#!/usr/bin/env bash
# Замеры кластера: CPU, память, температура, сеть.
#   bash bench/run.sh
# Результаты: bench/results/nodes.csv и bench/results/network.csv
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="${OUT:-$ROOT/bench/results}"
mkdir -p "$OUT"
# shellcheck disable=SC1091
source "$ROOT/bootstrap/common.sh"

IPS=()
IPS+=("$HEAD_IP")
while read -r ip; do [[ -n "$ip" ]] && IPS+=("$ip"); done < <(worker_ips)

echo "host,ip,cores,mem_mb,cpu_events_per_sec,temp_c" > "$OUT/nodes.csv"
echo "src,dst,mbps" > "$OUT/network.csv"

for ip in "${IPS[@]}"; do
  echo "== $ip =="
  row="$(ssh_cmd "$ip" 'bash -s' <<'REMOTE'
cores=$(nproc)
mem=$(( $(grep MemTotal /proc/meminfo | awk '{print $2}') / 1024 ))
temp=$(awk '{printf "%.1f", $1/1000}' /sys/class/thermal/thermal_zone0/temp 2>/dev/null || echo "")
ev=$(sysbench cpu --cpu-max-prime=20000 --time=5 run 2>/dev/null | awk '/events per second/ {print $4}')
echo "$(hostname),${cores},${mem},${ev},${temp}"
REMOTE
)"
  host="$(printf '%s' "$row" | cut -d, -f1)"
rest="$(printf '%s' "$row" | cut -d, -f2-)"
echo "$host,$ip,$rest" >> "$OUT/nodes.csv"
done

ssh_cmd "$HEAD_IP" 'pkill -f "iperf3 -s" 2>/dev/null || true; iperf3 -s -D' || true
sleep 1
for ip in "${IPS[@]:1}"; do
  mbps="$(ssh_cmd "$ip" "iperf3 -c $HEAD_IP -t 5 -J 2>/dev/null | python3 -c 'import json,sys; print(round(json.load(sys.stdin)[\"end\"][\"sum\"][\"bits_per_second\"]/1e6, 1))'")"
  echo "$ip,$HEAD_IP,$mbps" >> "$OUT/network.csv"
done
ssh_cmd "$HEAD_IP" 'pkill -f "iperf3 -s" 2>/dev/null || true' || true

echo "ok: $OUT"
