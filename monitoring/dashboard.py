#!/usr/bin/env python3
"""Терминальный дашборд кластера.

Читает JSON с http://<node>:AGENT_PORT/metrics и показывает таблицу.
Зависимостей нет. Для красивого вывода использует обычный ANSI.

Примеры:
  python3 monitoring/dashboard.py --nodes 10.0.0.1 10.0.0.2 10.0.0.3
  python3 monitoring/dashboard.py --inventory inventory.env
  python3 monitoring/dashboard.py --inventory inventory.env --once
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.request
from pathlib import Path


def load_nodes_from_inventory(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8", errors="replace")
    ips: list[str] = []
    m_head = re.search(r"^HEAD_IP\s*=\s*([0-9.]+)", text, re.M)
    if m_head:
        ips.append(m_head.group(1))
    m_workers = re.search(r'^WORKERS\s*=\s*"?(.*?)"?\s*$', text, re.M)
    if m_workers:
        for token in m_workers.group(1).split():
            if re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+", token):
                ips.append(token)
    return ips


def fetch(url: str, timeout: float = 1.5) -> dict | None:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8", "replace"))
    except Exception:
        return None


def bar(pct: float | None, width: int = 10) -> str:
    if pct is None:
        return "-" * width
    pct = max(0.0, min(100.0, pct))
    fill = int(round(pct / 100.0 * width))
    return "#" * fill + "." * (width - fill)


def fmt(v, suffix="") -> str:
    if v is None:
        return "n/a"
    if isinstance(v, float):
        return f"{v:.1f}{suffix}"
    return f"{v}{suffix}"


def render(rows: list[dict]) -> str:
    headers = ["NODE", "CPU", "CPU%", "MEM%", "TEMP", "LOAD1", "RX Mbps", "TX Mbps", "UP"]
    lines = []
    lines.append("  ".join(h.ljust(w) for h, w in zip(headers, [14, 10, 7, 7, 7, 7, 8, 8, 8])))
    lines.append("-" * 92)
    for r in rows:
        mem = (r.get("mem") or {})
        net = (r.get("net") or {})
        up = r.get("uptime_s")
        up_s = f"{int(up // 3600)}h{int((up % 3600) // 60):02d}m" if isinstance(up, (int, float)) else "n/a"
        row = [
            str(r.get("host") or r.get("_addr", "?"))[:14].ljust(14),
            bar(r.get("cpu_pct")).ljust(10),
            fmt(r.get("cpu_pct"), "%").ljust(7),
            fmt(mem.get("used_pct"), "%").ljust(7),
            fmt(r.get("temp_c"), "C").ljust(7),
            fmt((r.get("loadavg") or [None])[0]).ljust(7),
            fmt(net.get("rx_mbps")).ljust(8),
            fmt(net.get("tx_mbps")).ljust(8),
            up_s.ljust(8),
        ]
        lines.append("  ".join(row))
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--nodes", nargs="*", default=[], help="IP или host:port")
    ap.add_argument("--inventory", default="", help="Путь к inventory.env")
    ap.add_argument("--port", type=int, default=int(os.getenv("AGENT_PORT", "9101")))
    ap.add_argument("--interval", type=float, default=2.0)
    ap.add_argument("--once", action="store_true")
    args = ap.parse_args()

    nodes = list(args.nodes)
    if args.inventory:
        nodes.extend(load_nodes_from_inventory(Path(args.inventory)))
    # дедуп с сохранением порядка
    seen = set()
    uniq = []
    for n in nodes:
        if n not in seen:
            uniq.append(n)
            seen.add(n)
    nodes = uniq
    if not nodes:
        ap.error("Укажи --nodes или --inventory")

    targets = [n if ":" in n else f"{n}:{args.port}" for n in nodes]
    try:
        while True:
            rows = []
            for t in targets:
                host = t.split(":")[0]
                data = fetch(f"http://{t}/metrics")
                if data is None:
                    rows.append({"_addr": host, "host": host, "cpu_pct": None, "mem": {}, "net": {}})
                else:
                    data["_addr"] = host
                    rows.append(data)
            if not args.once:
                sys.stdout.write("\033[2J\033[H")
            print(time.strftime("%Y-%m-%d %H:%M:%S"), f"  nodes={len(rows)}")
            print(render(rows))
            if args.once:
                break
            time.sleep(max(0.5, args.interval))
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
