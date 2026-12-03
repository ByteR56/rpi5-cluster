"""Симулятор кластера для проверки дашборда без Raspberry Pi.

Не изображает реальные замеры: только правдоподобные колебания нагрузки,
чтобы проверить вёрстку, опрос и графики.
"""

from __future__ import annotations

import math
import random
import time


class SimCluster:
    def __init__(self, count: int = 4, seed: int = 7):
        self.count = max(1, count)
        self.rng = random.Random(seed)
        self.t0 = time.time()
        self.nodes = []
        for i in range(self.count):
            self.nodes.append({
                "host": "pi5-head" if i == 0 else f"pi5-0{i+1}",
                "ip": f"10.0.0.{i+1}",
                "role": "head" if i == 0 else "worker",
                "phase": self.rng.uniform(0, 6.28),
                "bias": self.rng.uniform(0.15, 0.55),
                "temp0": self.rng.uniform(41, 47),
            })

    def state(self) -> dict:
        t = time.time() - self.t0
        out = []
        for i, n in enumerate(self.nodes):
            wave = 0.5 + 0.5 * math.sin(0.25 * t + n["phase"])
            burst = 15.0 if (int(t) % 17) in (0, 1, 2) and i == 0 else 0.0
            cpu = max(1.0, min(99.0, n["bias"] * 55 + wave * 35 + burst
                               + self.rng.uniform(-3, 3)))
            temp = n["temp0"] + 0.42 * cpu + self.rng.uniform(-0.6, 0.6)
            mem = 18 + 0.25 * cpu + self.rng.uniform(-2, 2)
            rx = max(0.0, 0.8 + 0.06 * cpu + self.rng.uniform(-0.4, 0.4))
            out.append({
                "host": n["host"],
                "ip": n["ip"],
                "role": n["role"],
                "ts": time.time(),
                "uptime_s": 3600 * 5 + t,
                "cpu_pct": round(cpu, 2),
                "loadavg": [round(cpu / 25, 2), round(cpu / 30, 2), round(cpu / 35, 2)],
                "mem": {
                    "total_mb": 8050.0,
                    "used_mb": round(8050 * mem / 100, 1),
                    "available_mb": round(8050 * (1 - mem / 100), 1),
                    "used_pct": round(mem, 2),
                },
                "temp_c": round(temp, 1),
                "throttled": "0x0",
                "net": {"rx_mbps": round(rx, 2), "tx_mbps": round(rx * 0.7, 2)},
            })
        return {"source": "simulator", "nodes": out}
