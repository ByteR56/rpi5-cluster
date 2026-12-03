#!/usr/bin/env python3
"""Вычисление числа pi методом Монте-Карло на всех ядрах кластера.

 demo: mpirun --hostfile mpi/hostfile.example -np 16 python3 mpi/pi_monte_carlo.py 2000000
"""

from __future__ import annotations

import argparse
import time

import numpy as np
from mpi4py import MPI


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("samples", nargs="?", type=int, default=1_000_000,
                    help="число точек на ранг")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    comm = MPI.COMM_WORLD
    rank, size = comm.Get_rank(), comm.Get_size()
    rng = np.random.default_rng(args.seed + rank)

    t_start = MPI.Wtime()
    xy = rng.random((args.samples, 2))
    inside = int(np.count_nonzero(np.sum(xy * xy, axis=1) <= 1.0))

    total_inside = comm.reduce(inside, op=MPI.SUM, root=0)
    total_samples = comm.reduce(args.samples, op=MPI.SUM, root=0)
    wall = MPI.Wtime() - t_start

    if rank == 0:
        pi = 4.0 * total_inside / total_samples
        print(f"ranks       : {size}")
        print(f"samples     : {total_samples:,}")
        print(f"pi          : {pi:.8f}")
        print(f"error       : {abs(pi - np.pi):.8f}")
        print(f"wall time   : {wall:.3f} s")
        print(f"throughput  : {total_samples/wall/1e6:.2f} M samples/s")


if __name__ == "__main__":
    main()
