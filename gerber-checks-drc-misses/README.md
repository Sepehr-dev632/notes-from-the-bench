# Two measurements on the Gerber that a DRC does not do

**TL;DR**

- A design rule check normally compares copper of **different** nets. A slit inside one net can be narrower than the fab can etch, and no rule reports it.
- A fab may remove copper round unplated holes without asking. We saw about 0.1 mm on a delivered board. Test beforehand what your board looks like after that.
- [`copper_checks.py`](copper_checks.py) does both on plain shapes, in about 100 lines of logic. It needs [shapely](https://shapely.readthedocs.io/) 2.

We ran both on the order files of a real 4-layer board. For parts, bodies and nets before the fuse, see [DRC clean and still wrong](../drc-clean-check-the-bodies/).

## 1. Narrow gaps inside one net

Two vias, two areas, or a track beside its own area: same net, so the DRC is silent. The fab still has to etch the gap between them. If it is too narrow, it may come out closed, or open in some places only.

Method, per layer:

1. Join all copper into one shape.
2. Grow it by half the minimum gap, then shrink it by the same amount. Every narrower gap is now filled. (This is called a morphological closing.)
3. Subtract the original copper. What is left are the narrow places, with position, area and length.

Our result, limit 0.10 mm:

| Layer | Places under 0.10 mm | Both sides are one piece of copper on this layer |
|---|---|---|
| Top | 108 | 107 |
| Inner 1 | 12 | 2 |
| Inner 2 | 12 | 2 |
| Bottom | 43 | 43 |
| **Sum** | **175** | **154** |

That sounds worse than it is. Half of the places are not longer than about 0.09 mm. Only four are longer than 0.3 mm, the longest 0.82 mm.

The last column needs no netlist. If both sides belong to the same connected piece, they are one net for sure, and a closed gap changes nothing electrically. The other places have to be looked up in the design. In the biggest ones we looked up, both sides were one net.

**When it does matter:** when the slit is there on purpose.

- Kelvin sense lines that may meet the power copper at one point only
- net ties and star points
- split grounds
- antennas and other copper whose shape is the function

Go through these places by hand. For the rest, close the gap in the layout if it is easy: fill it, or move the via.

## 2. Copper pulled back round unplated holes

On a delivered board, the copper round small unplated holes started about 0.28 to 0.30 mm from the hole. We had drawn 0.19 mm. So about 0.1 mm was gone, and nobody had asked. We measured this in a photo, so take it as a rough value from one board.

You can test for this before you order:

1. Cut everything closer than 0.30 mm to an unplated hole out of the copper, on all layers.
2. Join the remaining pieces through the plated holes. Every pad and plated hole that was connected before must still be connected.
3. Look for copper that is now narrower than 0.15 mm and was not before.

| Our result | |
|---|---|
| Unplated holes | 146 |
| Nets opened | 0 |
| Places that became narrower than 0.15 mm | 0 |

If a net opens in this test, move the track or the hole. Do not rely on a note to the fab: the file should be safe by itself. The 0.30 mm and 0.15 mm are values we picked after that one board, not a standard. Ask your fab for its numbers.

Routed edges and slots can be tested in the same way. The script here does holes only.

## The script

```
$ python copper_checks.py

slit of 0.06 mm in one net: [{'x': 1.5, 'y': 1.03, 'area': 0.1554, 'length': 2.99, 'pieces': 1}]
slit of 0.20 mm in one net: clean
track 0.02 mm from the hole: {'opened': [[['A'], ['B']]], 'too narrow': [('top', -0.41, 0.71), ('top', 0.41, 0.71)]}
track 0.15 mm from the hole: {'too narrow': [('top', -0.0, 0.83)]}
track 0.35 mm from the hole: clean
```

The example is invented. For your own board:

```python
from copper_checks import narrow_gaps, pull_back

narrow_gaps(top_copper, min_gap=0.10)              # a list of shapely polygons, one layer
pull_back({"top": top_copper, "bottom": bottom_copper},
          plated=[...],                            # polygons of the plated holes
          unplated=[(x, y, diameter), ...],
          pads={"R1.1": ("top", polygon), ...})
```

It does not read Gerber files. Use a reader you trust, and compare its picture with a Gerber viewer first. If there is nothing to measure, both functions raise an error instead of reporting a clean board.

The tables above come from our internal scripts. This shorter version finds 174 instead of 175 places in the same files (the missing one has an area right at the 0.0012 mm² cut-off), and the same two zeros in the second test. That took about 10 seconds for the gaps and 40 seconds for the holes. The tests take less than a second: `python test_copper_checks.py`.

## Limits

- Gerber copper often has no net names. If the two sides are separate pieces, only the design file can tell whose copper it is.
- A list from the first test holds candidates, not faults. Sharp inside corners show up too.
- Curves are polygons with short edges. Values within a few micrometres of the limit can fall on either side.
- The second test sees only the pads and plated holes you pass in. It checks contact and width, not current or heat.
- Neither check replaces the DRC or the fab's own review.
- The order files were checked. That board has not been made yet, so we do not know how the narrow gaps come out.

## Credit

The idea for the first check came from point 5 of an [article by Michael W.](https://x.com/Michaelskywal/status/2136121216729510228) The method, the script and the numbers are ours.
