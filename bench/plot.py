#!/usr/bin/env python3
"""Графики по результатам bench/*.sh.

Если CSV нет, рисует демонстрационные данные и ставит watermark DEMO.
  python3 bench/plot.py
  python3 bench/plot.py --results bench/results --out docs/charts
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams["font.family"] = "DejaVu Sans Mono"
plt.rcParams["font.size"] = 9


DEMO_NODES = [
    ("pi5-01", 1234.0), ("pi5-02", 1210.0),
    ("pi5-03", 1256.0), ("pi5-04", 1198.0),
]
DEMO_NET = [("pi5-02", 941.0), ("pi5-03", 938.0), ("pi5-04", 936.0)]
DEMO_SCALE = [(1, 4, 3.81, 1.00), (2, 8, 1.98, 1.92),
              (3, 12, 1.37, 2.78), (4, 16, 1.07, 3.56)]


def read_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def demo_mark(fig, demo: bool) -> None:
    if demo:
        fig.text(0.5, 0.5, "DEMO DATA - NOT MEASURED", fontsize=28,
                 color="#000000", alpha=0.08, ha="center", va="center",
                 fontweight="bold", rotation=18)


def cpu_chart(rows: list[dict], out: Path, demo: bool) -> None:
    names = [r.get("host") or r.get("ip") for r in rows]
    vals = [float(r["cpu_events_per_sec"]) for r in rows]
    fig, ax = plt.subplots(figsize=(7.4, 3.4), dpi=170)
    bars = ax.bar(names, vals, color="#9ab6cc", edgecolor="#4a6d8c", linewidth=0.8)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + max(vals) * 0.02, f"{v:.0f}",
                ha="center", fontsize=8)
    ax.set_ylabel("sysbench cpu, events/s")
    ax.set_ylim(0, max(vals) * 1.15)
    ax.grid(axis="y", color="#dddddd", linewidth=0.7)
    ax.set_axisbelow(True)
    ax.set_title("CPU per node", fontsize=10)
    demo_mark(fig, demo)
    fig.tight_layout()
    fig.savefig(out, facecolor="white")
    plt.close(fig)


def net_chart(rows: list[dict], out: Path, demo: bool) -> None:
    names = [f"{r['src']} -> {r['dst']}" for r in rows]
    vals = [float(r["mbps"]) for r in rows]
    fig, ax = plt.subplots(figsize=(7.4, 3.0), dpi=170)
    bars = ax.barh(names, vals, color="#c9c9c9", edgecolor="#555555", linewidth=0.8)
    for b, v in zip(bars, vals):
        ax.text(v + max(vals) * 0.01, b.get_y() + b.get_height() / 2,
                f"{v:.0f} Mb/s", va="center", fontsize=8)
    ax.set_xlim(0, max(vals) * 1.18)
    ax.set_xlabel("iperf3, Mb/s")
    ax.grid(axis="x", color="#dddddd", linewidth=0.7)
    ax.set_axisbelow(True)
    ax.set_title("Network to head", fontsize=10)
    demo_mark(fig, demo)
    fig.tight_layout()
    fig.savefig(out, facecolor="white")
    plt.close(fig)


def scale_chart(rows: list[dict], out: Path, demo: bool) -> None:
    nodes = [int(r["nodes"]) for r in rows]
    speed = [float(r["speedup"]) for r in rows]
    fig, ax = plt.subplots(figsize=(7.4, 3.4), dpi=170)
    ax.plot(nodes, nodes, "o-", color="#333333", linewidth=1.0,
            markersize=4, label="linear (ideal)")
    ax.plot(nodes, speed, "s-", color="#4a6d8c", linewidth=1.4,
            markersize=5, label="measured")
    for x, y in zip(nodes, speed):
        ax.text(x, y - 0.18, f"{y:.2f}x", ha="center", fontsize=8)
    ax.set_xlabel("nodes (4 cores each)")
    ax.set_ylabel("speedup vs 1 node")
    ax.set_xticks(nodes)
    ax.grid(color="#dddddd", linewidth=0.7)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="upper left")
    ax.set_title("MPI scaling", fontsize=10)
    demo_mark(fig, demo)
    fig.tight_layout()
    fig.savefig(out, facecolor="white")
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default="bench/results")
    ap.add_argument("--out", default="docs/charts")
    args = ap.parse_args()

    res = Path(args.results)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    nodes_csv = res / "nodes.csv"
    net_csv = res / "network.csv"
    scale_csv = res / "scaling.csv"

    if nodes_csv.exists():
        cpu_chart(read_csv(nodes_csv), out / "cpu.png", demo=False)
    else:
        cpu_chart([{"host": h, "cpu_events_per_sec": v} for h, v in DEMO_NODES],
                  out / "cpu.png", demo=True)

    if net_csv.exists():
        net_chart(read_csv(net_csv), out / "network.png", demo=False)
    else:
        net_chart([{"src": s, "dst": "pi5-head", "mbps": v} for s, v in DEMO_NET],
                  out / "network.png", demo=True)

    if scale_csv.exists():
        scale_chart(read_csv(scale_csv), out / "scaling.png", demo=False)
    else:
        scale_chart([{"nodes": n, "speedup": s} for n, _, _, s in DEMO_SCALE],
                    out / "scaling.png", demo=True)

    print("written to", out)


if __name__ == "__main__":
    main()
