#!/usr/bin/env python3
"""How many writes does a "look, then write my name" lock file lose? Synthetic stress test.

    python lock_race.py [writers] [writes per writer]

Every writer reads a counter, waits 5 ms and writes counter + 1, like an agent that reads a
board, plans and writes back. With a working lock the counter ends at writers x writes.
"""
import multiprocessing as mp
import os
import sys
import tempfile
import time

from onewriter import Lock


def look_then_write(path, me):
    """The pattern we used first: free? then put my name in the file."""
    while True:
        with open(path) as f:
            if f.read().startswith("free"):
                break
        time.sleep(0.002)
    with open(path, "w") as f:
        f.write(me)


def add_one(doc):
    with open(doc) as f:
        value = int(f.read() or 0)
    time.sleep(0.005)
    with open(doc, "w") as f:
        f.write(str(value + 1))


def writer(kind, folder, me, count, gate):
    path, doc = os.path.join(folder, "lock"), os.path.join(folder, "doc")
    gate.wait()
    for _ in range(count):
        if kind == "look, then write":
            look_then_write(path, me)
            add_one(doc)
            with open(path, "w") as f:
                f.write("free")
        else:
            lock = Lock(path)
            while not lock.take(60):
                pass
            add_one(doc)
            lock.drop()


def trial(kind, writers, count):
    with tempfile.TemporaryDirectory() as folder:
        for name, text in (("lock", "free"), ("doc", "0")):
            with open(os.path.join(folder, name), "w") as f:
                f.write(text)
        gate = mp.Barrier(writers)
        jobs = [mp.Process(target=writer, args=(kind, folder, f"w{i}", count, gate)) for i in range(writers)]
        [j.start() for j in jobs]
        [j.join() for j in jobs]
        with open(os.path.join(folder, "doc")) as f:
            kept = int(f.read() or 0)
        return writers * count - kept, sum(j.exitcode != 0 for j in jobs)


if __name__ == "__main__":
    writers = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    count = int(sys.argv[2]) if len(sys.argv) > 2 else 100
    for kind in ("look, then write", "operating-system lock"):
        lost, crashed = zip(*(trial(kind, writers, count) for _ in range(5)))
        print(f"{kind}: lost {list(lost)} of {writers * count} writes in 5 runs, crashed writers {sum(crashed)}")
