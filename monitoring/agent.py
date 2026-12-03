#!/usr/bin/env python3
"""Тихий агент метрик для Raspberry Pi 5.

Слушает 0.0.0.0:AGENT_PORT и отдаёт JSON по GET /metrics.
Без зависимостей - только stdlib. Запускается root-ом через systemd,
потому что читает /sys и /proc.

Формат продуман для сбора через dashboard.py и для ручной проверки curl-ом.
"""

from __future__ import annotations

import json
import os
import socket
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(os.getenv("AGENT_PORT", "9101"))
_prev_cpu: tuple[int, int] | None = None
_prev_net: tuple[int, float, int, int] | None = None


def _read(path: str) -> str:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except OSError:
        return ""


def cpu_percent() -> float | None:
    global _prev_cpu
    data = _read("/proc/stat")
    for line in data.splitlines():
        if not line.startswith("cpu "):
            continue
        parts = [int(x) for x in line.split()[1:]]
        idle = parts[3] + (parts[4] if len(parts) > 4 else 0)
        total = sum(parts)
        if _prev_cpu is None:
            _prev_cpu = (total, idle)
            return None
        dt, di = total - _prev_cpu[0], idle - _prev_cpu[1]
        _prev_cpu = (total, idle)
        return round(100.0 * (1.0 - di / dt), 2) if dt > 0 else 0.0
    return None


def mem() -> dict[str, float]:
    info: dict[str, int] = {}
    for line in _read("/proc/meminfo").splitlines():
        k, _, rest = line.partition(":")
        val = rest.strip().split()
        if val:
            info[k] = int(val[0]) * 1024  # kB -> bytes
    total = info.get("MemTotal", 0)
    avail = info.get("MemAvailable", 0)
    used = max(0, total - avail)
    return {
        "total_mb": round(total / 1e6, 1),
        "used_mb": round(used / 1e6, 1),
        "available_mb": round(avail / 1e6, 1),
        "used_pct": round(100.0 * used / total, 2) if total else 0.0,
    }


def loadavg() -> list[float]:
    parts = _read("/proc/loadavg").split()
    return [float(parts[i]) for i in range(3)] if len(parts) >= 3 else [0.0, 0.0, 0.0]


def temp_c() -> float | None:
    for path in (
        "/sys/class/thermal/thermal_zone0/temp",
        "/sys/devices/virtual/thermal/thermal_zone0/temp",
    ):
        raw = _read(path).strip()
        if raw.isdigit():
            val = int(raw)
            return round(val / 1000.0, 1) if val > 1000 else float(val)
    return None


def throttle() -> str | None:
    # На Raspberry Pi: vcgencmd get_throttled. Не всем доступно.
    try:
        import subprocess

        out = subprocess.check_output(
            ["vcgencmd", "get_throttled"], text=True, timeout=1.5
        ).strip()
        return out.split("=", 1)[-1] if "=" in out else out
    except Exception:
        return None


def net_mbps() -> dict[str, float] | None:
    global _prev_net
    rx = tx = 0
    for line in _read("/proc/net/dev").splitlines()[2:]:
        iface, _, rest = line.partition(":")
        iface = iface.strip()
        if iface == "lo" or not rest.strip():
            continue
        cols = rest.split()
        if len(cols) < 16:
            continue
        rx += int(cols[0])
        tx += int(cols[8])
    now = time.monotonic()
    if _prev_net is None:
        _prev_net = (rx, now, tx, 0)
        return None
    prev_rx, prev_t, prev_tx, _ = _prev_net
    dt = now - prev_t
    _prev_net = (rx, now, tx, 0)
    if dt <= 0:
        return {"rx_mbps": 0.0, "tx_mbps": 0.0}
    return {
        "rx_mbps": round((rx - prev_rx) * 8 / dt / 1e6, 3),
        "tx_mbps": round((tx - prev_tx) * 8 / dt / 1e6, 3),
    }


def uptime_s() -> float:
    raw = _read("/proc/uptime").split()
    return float(raw[0]) if raw else 0.0


def snapshot() -> dict:
    cpu = cpu_percent()
    net = net_mbps()
    return {
        "host": socket.gethostname(),
        "ts": time.time(),
        "uptime_s": round(uptime_s(), 1),
        "cpu_pct": cpu,
        "loadavg": loadavg(),
        "mem": mem(),
        "temp_c": temp_c(),
        "throttled": throttle(),
        "net": net,
    }


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        if self.path not in ("/metrics", "/health", "/"):
            self.send_error(404)
            return
        if self.path == "/health":
            body = b"ok\n"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
        else:
            body = (json.dumps(snapshot(), ensure_ascii=False) + "\n").encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):  # тише в journald
        return


def main() -> None:
    cpu_percent()  # прогрев дельты
    net_mbps()
    srv = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"rpi-cluster-agent listening on :{PORT}")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
