#!/usr/bin/env python3
"""Pads against the plastic outline of tall and through-hole parts. MIT license.

usage: body_gap.py board.json [--gap 0.6] [--before old.json] [--moved R1,R2]
exit:  0 = clean, 1 = findings, 2 = nothing was measured or the input is broken

board.json, mm, seen from the top, rot in degrees counter-clockwise, all places on the board:
{"parts": {"J1": {"side": "top", "tall": true, "body": [x, y, w, h, rot],
                  "pads": [[x, y, w, h, rot, "through"], ...]},
           "R1": {"side": "top", "pads": [[x, y, w, h, rot], ...]}}}
"tall" says whether the body is checked. A part with through pads must say true or false.
"""
import argparse, json, math, sys


def corners(b):
    x, y, w, h = b[:4]
    a = math.radians(b[4] if len(b) > 4 else 0)
    return [(x + u * w / 2 * math.cos(a) - v * h / 2 * math.sin(a),
             y + u * w / 2 * math.sin(a) + v * h / 2 * math.cos(a))
            for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def point_to_edge(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = dx * dx + dy * dy
    t = max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / n)) if n else 0
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def gap(a, b):
    """Distance of two rectangles; 0 or less = they touch or overlap (then: how deep)."""
    P, Q = corners(a), corners(b)
    depth = math.inf
    for R in (P, Q):                                    # separating axis test
        for i in (0, 1):
            ax, ay = R[i + 1][0] - R[i][0], R[i + 1][1] - R[i][1]
            n = math.hypot(ax, ay)
            p, q = ([(x * ax + y * ay) / n for x, y in S] for S in (P, Q))
            depth = min(depth, max(p) - min(q), max(q) - min(p))
    if depth >= 0:
        return -depth
    return min(point_to_edge(p, S[i], S[i - 1]) for R, S in ((P, Q), (Q, P)) for p in R for i in range(4))


def check(parts, limit):
    found, measured = [], 0
    for n, p in parts.items():
        through = any("through" in pad for pad in p["pads"])
        if through and "tall" not in p:
            found.append((n, "", None, "has through pads: set tall to true or false"))
        if not p.get("tall"):
            continue
        for m, q in parts.items():
            if m == n:
                continue
            pads = [d for d in q["pads"] if q["side"] == p["side"] or "through" in d]
            if pads:
                measured += len(pads)
                g = min(gap(p["body"], d[:5]) for d in pads)
                if g < limit - 1e-6:
                    found.append((n, m, g, "pad under the body" if g < 0 else "pad too close to the body"))
    return found, measured


def changes(old, new, moved):
    out = [f"{n}: {'gone' if n not in new else 'new'}" for n in sorted(old.keys() ^ new.keys())]
    different = {n for n in old.keys() & new.keys() if old[n] != new[n]}
    out += [f"{n}: changed, not on the list" for n in sorted(different - moved)]
    out += [f"{n}: on the list, not changed" for n in sorted(moved - different)]
    return out


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument("board"); a.add_argument("--gap", type=float, default=0.6)
    a.add_argument("--before"); a.add_argument("--moved", default="")
    a = a.parse_args(argv)

    def read(name):
        with open(name, encoding="utf-8") as f:
            return json.load(f)["parts"]
    try:
        new = read(a.board)
        found, measured = check(new, a.gap)
        old = read(a.before) if a.before else None
    except (OSError, ValueError, KeyError, TypeError, IndexError) as e:
        print(f"broken input: {e!r}")
        return 2
    for n, m, g, text in found:
        print(f"{n:5} {m:5} {'' if g is None else f'{g:6.2f} mm'}  {text}")
    diff = [] if old is None else changes(old, new, set(filter(None, a.moved.split(","))))
    for line in diff:
        print("diff ", line)
    print(f"{len(found)} findings, {len(diff)} unexpected changes, {measured} pads measured, limit {a.gap} mm")
    return 1 if found or diff else 0 if measured else 2


if __name__ == "__main__":
    sys.exit(main())
