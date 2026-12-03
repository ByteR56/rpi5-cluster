#!/usr/bin/env bash
# Масштабирование MPI: один и тот же объём работы на 4..N процессах.
#   bash bench/mpi_scaling.sh
# Выход: bench/results/scaling.csv  (nodes,ranks,wall_s,speedup)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="${OUT:-$ROOT/bench/results}"
mkdir -p "$OUT"
# shellcheck disable=SC1091
source "$ROOT/bootstrap/common.sh"

[[ -f "$ROOT/mpi/hostfile" ]] || bash "$ROOT/bootstrap/mpi.sh"

SAMPLES=4000000
echo "nodes,ranks,wall_s,speedup" > "$OUT/scaling.csv"
base=""

for ranks in 4 8 12 16; do
  echo "== ranks $ranks =="
  out="$(mpirun --hostfile "$ROOT/mpi/hostfile" -np "$ranks" \
      python3 "$ROOT/mpi/pi_monte_carlo.py" "$(( SAMPLES / ranks ))" 2>&1)"
  wall="$(printf '%s\n' "$out" | awk '/wall time/ {print $4}')"
  [[ -n "$wall" ]] || { echo "$out"; die "не удалось распарсить время"; }
  if [[ -z "$base" ]]; then base="$wall"; fi
  speed="$(awk -v b="$base" -v w="$wall" 'BEGIN{printf "%.2f", b/w}')"
  echo "$((ranks / 4)),$ranks,$wall,$speed" | tee -a "$OUT/scaling.csv"
done

echo "ok: $OUT/scaling.csv  (speedup относительно 4 ranks)"
