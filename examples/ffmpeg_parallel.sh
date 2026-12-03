#!/usr/bin/env bash
# Параллельное кодирование видео на всех нодах кластера.
# Требуется ffmpeg на каждой ноде и общий /srv/cluster (bootstrap/nfs.sh).
#
#   bash examples/ffmpeg_parallel.sh input.mp4 [crf]
#
# Результат: /srv/cluster/ffmpeg/out.mp4
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
source "$ROOT/bootstrap/common.sh"

IN="${1:?usage: ffmpeg_parallel.sh input.mp4 [crf]}"
CRF="${2:-23}"
NAME="$(basename "${IN%.*}")"
WORK="/srv/cluster/ffmpeg/$NAME"
REMOTE_IN="/srv/cluster/$(basename "$IN")"

mapfile -t NODES < <(all_ips)
[[ ${#NODES[@]} -gt 0 ]] || die "пустой список нод"
N=${#NODES[@]}

log "Копируем $IN на head"
scp -i "$SSH_KEY" -o StrictHostKeyChecking=accept-new "$IN" "$CLUSTER_USER@$HEAD_IP:$REMOTE_IN"
ssh_cmd "$HEAD_IP" "mkdir -p '$WORK' && ffmpeg -hide_banner -loglevel error -i '$REMOTE_IN' -c copy -f segment -segment_time 00:00:05 -reset_timestamps 1 '$WORK/seg_%03d.mp4'"
mapfile -t SEGS < <(ssh_cmd "$HEAD_IP" "ls '$WORK'/seg_*.mp4")
[[ ${#SEGS[@]} -gt 0 ]] || die "сегменты не создались"

log "Сегментов: ${#SEGS[@]}, нод: $N"

idx=0
pids=()
for seg in "${SEGS[@]}"; do
  node="${NODES[$((idx % N))]}"
  out="$WORK/enc_$(basename "$seg")"
  log "  $node  $seg -> $(basename "$out")"
  ssh_cmd "$node" "ffmpeg -hide_banner -loglevel error -y -i '$seg' -c:v libx264 -crf $CRF -preset veryfast -c:a aac '$out'" &
  pids+=($!)
  idx=$((idx + 1))
  # не больше N параллельных задач
  if (( ${#pids[@]} >= N )); then
    wait "${pids[0]}"
    pids=("${pids[@]:1}")
  fi
done
for pid in "${pids[@]}"; do wait "$pid"; done

ssh_cmd "$HEAD_IP" "cd '$WORK' && : > list.txt && for f in enc_seg_*.mp4; do echo \"file '\$f'\" >> list.txt; done && ffmpeg -hide_banner -loglevel error -y -f concat -safe 0 -i list.txt -c copy out.mp4 && ls -lh out.mp4"
log "Готово: $WORK/out.mp4"
