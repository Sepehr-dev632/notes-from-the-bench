# Reference marks for a DIY CNC solder-paste dispenser: use asymmetric holes, mirror X for the flip

**TL;DR:** If you dispense paste with a home-built CNC and no camera, put **4 through-holes at round-number coordinates** from the board's bottom-left corner, asymmetric so the board can't be loaded rotated. Silkscreen crosshairs are the weakest option. For the second side, flipping the board about the Y axis changes only **X' = W − X** (W = board width). Y stays the same.

## Context

A multi-tool CNC gantry (the same one as in [klipper-macro-gotchas](../klipper-macro-gotchas/)) carries a pneumatic dispenser. The plan: clamp the bare PCB with its bottom-left corner at machine X0 Y0, jog the needle to each reference mark, correct offset/rotation/scale, then run G-code for the top side, flip the board, and run the bottom side.

## What I considered, in order of how much I'd trust it

| Mark | Position error source | Verdict |
|------|----------------------|---------|
| Silkscreen crosshair | Silk is printed after etching and is clipped on pads; position is looser than copper or drill (estimate: a tenth of a millimetre or worse, check your fab's rules) | Fine for finding the spot by eye, poor for a 0.3–0.5 mm paste pad |
| Bare copper disc with a larger mask opening (classic fiducial) | Etched, so tied to the other copper | Best for a camera; needs clear space around it, which corner-heavy boards rarely have |
| Plated or non-plated through-hole | Drilled; the hole is a physical stop | Best without a camera: the needle tip or a pin can seat in it. Works on both sides at once |

## Placement rules that mattered

- **Round numbers from the corner.** Give the holes integer coordinates measured from the outline's bottom-left (mine: four points near three corners and one edge). They drop straight into G-code and are easy to check with calipers.
- **Make the set asymmetric.** Four points at the four corners look the same upside down. Move one so a rotated board is obvious.
- **Keep them away from copper.** I scripted a clearance search over component boxes, vias and track points before placing anything. Two of my first copper candidates sat 0.4 mm and 2.4 mm from other features.
- **Same XY on both sides.** A drilled hole goes through, so one set serves top and bottom.

## The flip

Flipping about the Y axis keeps the bottom-left corner at the origin only if you re-seat it there. Then, for every top-side coordinate:

```text
X_bottom = W - X_top      # W = outline width (mine: 99.85 mm)
Y_bottom = Y_top
```

In the G-code that is a mirror in X plus the same reference holes, mirrored. Do a dry run with the needle raised before putting paste on.

## What I'd still verify

- That the clamp does not move the board between calibration and the run.
- Whether the first pad to be dispensed lines up within your pad size, using a dummy board.
- That the fab's drilled-hole tolerance (estimate: tens of microns on position) is smaller than your smallest pad.

## Not covered

Camera-based fiducial recognition, stencil printing, and reflow profiles.
