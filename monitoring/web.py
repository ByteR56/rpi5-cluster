#!/usr/bin/env python3
"""Веб-дашборд кластера Raspberry Pi 5.

Два режима:
  python3 monitoring/web.py --sim 4          # демо без железа
  python3 monitoring/web.py --nodes 10.0.0.1 10.0.0.2 10.0.0.3

Открыть http://127.0.0.1:8080
"""

from __future__ import annotations

import argparse
import json
import os
import threading
import time
import urllib.request
from collections import deque
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

BASE = Path(__file__).resolve().parent
STATIC = BASE / "static"

state = {
    "history": {},      # host -> deque[(ts, cpu)]
    "last": {},
    "source": "sim",
    "error": None,
    "polls": 0,
}
LOCK = threading.Lock()
HISTORY_LEN = 180


def _record(nodes: list[dict]) -> None:
    now = time.time()
    with LOCK:
        state["last"] = {n["host"]: n for n in nodes}
        state["polls"] += 1
        for n in nodes:
            h = n["host"]
            hist = state["history"].setdefault(h, deque(maxlen=HISTORY_LEN))
            hist.append((now, n.get("cpu_pct")))
        for h in list(state["history"]):
            if h not in state["last"]:
                del state["history"][h]


def _fetch(ip: str, port: int) -> dict | None:
    url = f"http://{ip}:{port}/metrics"
    try:
        with urllib.request.urlopen(url, timeout=1.5) as r:
            data = json.loads(r.read().decode("utf-8", "replace"))
        data["ip"] = ip
        data.setdefault("role", "worker")
        return data
    except Exception:
        return None


def _poll_loop(nodes: list[tuple[str, str, str]], port: int, interval: float) -> None:
    while True:
        started = time.perf_counter()
        rows = []
        for host, ip, role in nodes:
            data = _fetch(ip, port)
            if data is None:
                rows.append({
                    "host": host, "ip": ip, "role": role,
                    "ts": time.time(), "cpu_pct": None, "temp_c": None,
                    "loadavg": [None, None, None], "mem": {}, "net": {},
                    "online": False,
                })
            else:
                data["online"] = True
                data["host"] = host
                data["role"] = role
                rows.append(data)
        _record(rows)
        time.sleep(max(0.2, interval - (time.perf_counter() - started)))


def _sim_loop(sim, interval: float) -> None:
    while True:
        nodes = sim.state()["nodes"]
        for n in nodes:
            n["online"] = True
        _record(nodes)
        time.sleep(interval)


app = FastAPI()
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
async def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
async def api_state():
    with LOCK:
        nodes = list(state["last"].values())
        history = {
            h: [[round(ts, 1), v] for ts, v in list(d)]
            for h, d in state["history"].items()
        }
        polls = state["polls"]
        source = state["source"]
    return {
        "type": "state",
        "source": source,
        "ts": time.time(),
        "polls": polls,
        "nodes": nodes,
        "history": history,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--nodes", nargs="*", default=[], help="IP нод")
    ap.add_argument("--sim", type=int, default=0, help="число симулируемых нод")
    ap.add_argument("--port", type=int, default=8080, help="HTTP-порт дашборда")
    ap.add_argument("--agent-port", type=int, default=int(os.getenv("AGENT_PORT", "9101")))
    ap.add_argument("--interval", type=float, default=1.5)
    ap.add_argument("--host", default="127.0.0.1")
    args = ap.parse_args()

    if args.sim:
        import sys
        sys.path.insert(0, str(BASE))
        from sim import SimCluster

        sim = SimCluster(args.sim)
        state["source"] = "simulator"
        t = threading.Thread(target=_sim_loop, args=(sim, args.interval), daemon=True)
        t.start()
        print(f"dashboard: http://{args.host}:{args.port}  (sim {args.sim} nodes)")
    else:
        if not args.nodes:
            ap.error("нужно --sim N или --nodes IP ...")
        state["source"] = "live"
        nodes = []
        for i, ip in enumerate(args.nodes):
            role = "head" if i == 0 else "worker"
            host = "pi5-head" if i == 0 else f"pi5-{i+1:02d}"
            nodes.append((host, ip, role))
        threading.Thread(target=_poll_loop, args=(nodes, args.agent_port, args.interval),
                         daemon=True).start()
        print(f"dashboard: http://{args.host}:{args.port}  ({len(nodes)} nodes)")

    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
