#!/usr/bin/env python3
"""MPI smoke-test: все ранги отчитываются и делают ring-ping.

Запуск:
  mpirun --hostfile mpi/hostfile.example -np 8 python3 mpi/ping.py
"""

from __future__ import annotations

import platform
import socket
import time

from mpi4py import MPI


def main() -> None:
    comm = MPI.COMM_WORLD
    rank = comm.Get_rank()
    size = comm.Get_size()
    host = socket.gethostname()

    info = {
        "rank": rank,
        "host": host,
        "platform": platform.platform(),
        "python": platform.python_version(),
    }
    all_info = comm.gather(info, root=0)

    # ring: передаём токен по кругу N раз
    token = rank
    t0 = time.perf_counter()
    rounds = 200
    for _ in range(rounds):
        dest = (rank + 1) % size
        src = (rank - 1) % size
        if rank == 0:
            comm.send(token, dest=dest)
            token = comm.recv(source=src)
        else:
            token = comm.recv(source=src)
            comm.send(token, dest=dest)
    t1 = time.perf_counter()

    latency_us = (t1 - t0) / rounds / 2 * 1e6  # грубо, туда-обратно / 2
    stats = comm.gather({"rank": rank, "latency_us": latency_us}, root=0)

    if rank == 0:
        print(f"MPI OK: {size} ranks")
        for row in all_info:
            print(f"  rank {row['rank']:>2} @ {row['host']:<16} {row['platform']}")
        avg = sum(s["latency_us"] for s in stats) / len(stats)
        print(f"ring latency ~{avg:.1f} us/hop (rough, {rounds} rounds)")
        print("token:", token)


if __name__ == "__main__":
    main()
