#!/usr/bin/env python3
"""Two checks on PCB copper that compare shapes, not nets. Needs shapely 2. MIT license.

  narrow_gaps(shapes, ...)   gaps and slits narrower than the fab can etch, also inside one net
  pull_back(layers, ...)     what is left when copper is removed round unplated holes

All shapes are shapely polygons in mm. Read them from your Gerber files with a reader you trust.
Run this file without arguments to see an invented example.
"""
import math
from shapely import STRtree
from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union


def polygons(g):
    return [p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and not p.is_empty]


def narrow_gaps(shapes, min_gap=0.10, min_area=0.0012):
    """Close the copper with a disc, subtract the copper: what is left was a gap under min_gap.

    Returns dicts with x, y, area, length and pieces, longest first. pieces = 1: both sides are the
    same piece of copper on this layer, so they are one net for sure. 2 or more: look it up.
    """
    copper = unary_union(shapes)
    if copper.is_empty:
        raise ValueError("no copper, nothing measured")
    r = min_gap / 2 - 0.0015                            # a gap of exactly min_gap is allowed
    closed = copper.buffer(r).buffer(-r)
    all_pieces = polygons(copper)
    tree, out = STRtree(all_pieces), []
    for p in polygons(closed.difference(copper.buffer(0.004))):
        if p.area < min_area:                           # rounding, and the filled inside corners
            continue
        c, ring = p.representative_point(), list(p.minimum_rotated_rectangle.exterior.coords)
        out.append({"x": round(c.x, 2), "y": round(c.y, 2), "area": round(p.area, 4),
                    "length": round(max(math.dist(a, b) for a, b in zip(ring, ring[1:])), 2),
                    "pieces": len(tree.query(p, predicate="dwithin", distance=0.02))})
    return sorted(out, key=lambda q: -q["length"])


class Joined:
    """Pieces of copper on all layers, joined by the plated holes."""

    def __init__(self, layers, plated):
        self.pieces = {n: polygons(unary_union(s)) for n, s in layers.items()}
        self.tree = {n: STRtree(p) for n, p in self.pieces.items()}
        self.parent = {}
        for hole in plated:
            hit = [k for n in layers for k in self.touching(n, hole.buffer(0.02))]
            for k in hit[1:]:
                self.parent[self.root(k)] = self.root(hit[0])

    def touching(self, layer, shape):
        return [(layer, int(i)) for i in self.tree[layer].query(shape, predicate="intersects")]

    def root(self, k):
        while k in self.parent and self.parent[k] != k:
            k = self.parent[k]
        return k

    def net_at(self, layer_names, shape):
        for n in layer_names:
            hit = self.touching(n, shape)
            if hit:                                     # the piece that covers most of the shape
                return self.root(max(hit, key=lambda k: self.pieces[n][k[1]].intersection(shape).area))
        return None


def thin(pieces, width):
    r = width / 2 - 0.0005
    return [p.difference(p.buffer(-r).buffer(r + 0.001)) for p in pieces]


def pull_back(layers, plated, unplated, pads, keep=0.30, min_width=0.15, min_area=0.002):
    """Remove all copper closer than keep to an unplated hole, then look at what is left.

    layers: {"top": [polygons], ...}, plated: [polygons], unplated: [(x, y, diameter)],
    pads: {"name": ("top", polygon)}. Only pads and plated holes are tested for lost contact.
    """
    if not (unplated and pads and any(layers.values())):
        raise ValueError("need copper, unplated holes and pads, else nothing is measured")
    zone = unary_union([Point(x, y).buffer(d / 2 + keep, 64) for x, y, d in unplated])
    cut = {n: [p.difference(zone) for p in polygons(unary_union(s))] for n, s in layers.items()}
    old, new = Joined(layers, plated), Joined(cut, plated)
    ends = [(name, [layer], shape) for name, (layer, shape) in pads.items()]
    ends += [(f"plated hole {i}", list(layers), h.buffer(0.02)) for i, h in enumerate(plated)]
    lost, groups = [], {}
    for name, where, shape in ends:
        a, b = old.net_at(where, shape), new.net_at(where, shape)
        if a and not b:
            lost.append(name)
        elif a:
            groups.setdefault(a, {}).setdefault(b, []).append(name)
    narrow = []
    for n in layers:
        was = unary_union(thin(old.pieces[n], min_width)).buffer(0.01)
        for t in thin(new.pieces[n], min_width):
            for p in polygons(t.difference(was)):
                if p.area >= min_area:
                    c = p.representative_point()
                    narrow.append((n, round(c.x, 2), round(c.y, 2)))
    return {"holes": len(unplated), "ends": len(ends), "without copper": lost,
            "opened": [list(g.values()) for g in groups.values() if len(g) > 1], "too narrow": narrow}


# ---- invented example -------------------------------------------------------------------------------

def slit(width):
    """One net: two areas joined at the right end, with a slit between them."""
    return [box(0, 0, 4, 1), box(0, 1 + width, 4, 2 + width), box(3, 0, 4, 2 + width)]


def track(distance, width=0.25):
    """A track between two pads. It passes a 1.0 mm unplated hole at (0, 0) at this distance."""
    y = 0.5 + distance + width / 2
    pads = {"A": ("top", box(-3.4, y - .4, -2.6, y + .4)), "B": ("top", box(2.6, y - .4, 3.4, y + .4))}
    line = LineString([(-3, y), (3, y)]).buffer(width / 2)
    return {"top": [line] + [s for _, s in pads.values()]}, [], [(0, 0, 1.0)], pads


if __name__ == "__main__":
    for w in (0.06, 0.20):
        print(f"slit of {w:.2f} mm in one net:", narrow_gaps(slit(w)) or "clean")
    for d in (0.02, 0.15, 0.35):
        r = pull_back(*track(d))
        print(f"track {d:.2f} mm from the hole:", {k: v for k, v in r.items() if v and k not in ("holes", "ends")} or "clean")
