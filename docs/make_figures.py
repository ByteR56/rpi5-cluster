#!/usr/bin/env python3
"""Генерация технических схем и графиков для README.

Все числа на графиках помечены как демонстрационные: измери свои
скриптами bench/run.sh и перегенерируй после реального замера.

Запуск: python3 docs/make_figures.py
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle

OUT = Path(__file__).resolve().parent
FONT = "DejaVu Sans Mono"

plt.rcParams["font.family"] = FONT
plt.rcParams["font.size"] = 9
plt.rcParams["axes.edgecolor"] = "#555555"
plt.rcParams["text.color"] = "#202020"
plt.rcParams["axes.labelcolor"] = "#202020"
plt.rcParams["xtick.color"] = "#333333"
plt.rcParams["ytick.color"] = "#333333"


def _box(ax, x, y, w, h, title, lines, fc="#f2f2f2", ec="#555555"):
    ax.add_patch(FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.02,rounding_size=0.06",
        linewidth=1.0, edgecolor=ec, facecolor=fc,
    ))
    ax.text(x + w / 2, y + h - 0.28, title, ha="center", va="top",
            fontsize=9.5, fontweight="bold")
    for i, line in enumerate(lines):
        ax.text(x + 0.15, y + h - 0.62 - i * 0.30, line,
                ha="left", va="top", fontsize=8, color="#444444")
    return (x, y, w, h)


def _arrow(ax, a, b, label="", style="-"):
    ax.add_patch(FancyArrowPatch(
        a, b, arrowstyle="-|>", mutation_scale=10,
        linewidth=1.0, color="#666666", linestyle=style,
        shrinkA=2, shrinkB=2,
    ))
    if label:
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        ax.text(mx, my + 0.08, label, ha="center", va="bottom",
                fontsize=7.5, color="#555555",
                bbox=dict(facecolor="white", edgecolor="none", pad=0.5))


def architecture() -> None:
    fig, ax = plt.subplots(figsize=(12, 5.8), dpi=170)
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 6)
    ax.axis("off")

    ax.text(0.3, 5.68, "rpi5-cluster / architecture", fontsize=13, fontweight="bold")
    ax.text(0.3, 5.38, "2+ Raspberry Pi 5 in one compute system", fontsize=9, color="#555555")

    boxes = []
    head = _box(ax, 0.35, 3.55, 2.55, 1.55, "pi5-head", [
        "10.0.0.1",
        "k3s server",
        "OpenMPI entrypoint",
        "NFS /srv/cluster",
    ], fc="#e8f0f7")
    boxes.append(head)

    for i in range(3):
        b = _box(ax, 3.15 + i * 2.85, 3.55, 2.55, 1.55, f"pi5-0{i+2}", [
            f"10.0.0.{i+2}",
            "k3s agent",
            "MPI rank",
            "metrics agent :9101",
        ])
        boxes.append(b)

    # общая шина
    bus_y = 2.45
    ax.plot([0.35, 11.6], [bus_y, bus_y], color="#666666", linewidth=1.2)
    for b in boxes:
        _arrow(ax, (b[0] + b[2] / 2, b[1]), (b[0] + b[2] / 2, bus_y))
    ax.text(0.45, bus_y + 0.08, "1 GbE  /  10.0.0.0/24", fontsize=8, color="#555555")

    switch = _box(ax, 4.0, 1.15, 4.0, 0.85, "gigabit switch", [
        "5-port unmanaged is enough",
    ], fc="#f7f7e8")
    _arrow(ax, (6.0, bus_y), (6.0, switch[1] + switch[3]))

    ax.text(0.4, 0.62, "MPI   mpirun --hostfile mpi/hostfile  ->  ranks on all nodes", fontsize=8.5)
    ax.text(0.4, 0.36, "k3s   kubectl apply -f examples/k3s-job.yaml  ->  pods across nodes", fontsize=8.5)
    ax.text(0.4, 0.10, "NFS   /srv/cluster shared by head, mounted on workers", fontsize=8.5)

    fig.savefig(OUT / "architecture.png", bbox_inches="tight", facecolor="white")
    fig.savefig(OUT / "architecture.svg", bbox_inches="tight", facecolor="white")
    plt.close(fig)


def main() -> None:
    architecture()
    print("written:", ", ".join(p.name for p in sorted(OUT.glob("architecture.*"))))


if __name__ == "__main__":
    main()
