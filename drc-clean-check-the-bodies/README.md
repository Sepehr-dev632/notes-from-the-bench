# DRC clean and still wrong: check the bodies, not only the pads

**TL;DR**

- A design rule check compares copper with copper. Whether it also looks at the plastic of a part depends on your tool and rules. Ours did not.
- After a rework, pads of small parts touched the outline of a pin header. No new DRC item, no open line, netlist unchanged.
- Four checks for one evening: pads against tall bodies, a wider gap around the unfused battery net, before and after pictures at the same scale, and an object-by-object comparison of the **stored** file.
- [`body_gap.py`](body_gap.py) does the first and most of the last one from a simple JSON file.

## What happened

We re-routed three small sub-boards to save layers. Parts had to move closer together. All automatic gates passed: copper gaps, open lines, netlist, resistance of the current paths.

| Measured on the board data | Before the rework | After it | After the repair |
|---|---|---|---|
| Smallest gap, small-part pad to header plastic | 0.67 mm | 0.00 mm, touching or below it | 0.60 mm |
| Silkscreen of one part over a pad of another, per board | 0 | 28, 28 and 4 places | 0 |
| New DRC items | – | 0 | 0 |

An AI agent had also looked at a picture of the new layout and called it fine. The owner saw the crowding, and asked why the arrangement had changed at all.

Why it matters, our judgement (no such board was built): if the header goes in first, the iron cannot reach those pads. If the small parts go in first, their solder can keep the header from sitting flat.

## Check 1: pads against bodies

For every tall or through-hole part, take the real outline of the plastic and measure to the pads of all neighbours.

- Use the outline from the data sheet or the 3D model. The hull of the pads is too small: the plastic of a 2.54 mm header reaches 1.27 mm from the pin row, a 1.6 mm pad only 0.8 mm.
- Pads count on the side where the body sits. Through-hole pads count on both sides, because the pins come through.
- **Choose the gap yourself.** We use 0.6 mm for hand soldering 0402 parts beside a header. That is a house value, not a standard.
- If your EDA tool has a courtyard rule, turn it on and check that the footprints have a courtyard at all. A missing outline passes silently.

```
python body_gap.py example_after.json --gap 0.6

J1    R1     -0.17 mm  pad under the body
J1    R2     -0.17 mm  pad under the body
J1    R3     -0.17 mm  pad under the body
3 findings, 0 unexpected changes, 6 pads measured, limit 0.6 mm
```

![Invented example: before and after the rework at the same scale](example.svg)

*Invented example. Grey: header plastic. Orange: pads.*

Input format:

```json
{"parts": {
  "J1": {"side": "top", "tall": true, "body": [3.81, 0, 10.16, 2.54, 0],
         "pads": [[0, 0, 1.6, 1.6, 0, "through"]]},
  "R1": {"side": "top", "pads": [[1.27, 1.4, 0.6, 0.6, 0], [1.27, 2.4, 0.6, 0.6, 0]]}
}}
```

Each box is centre x, centre y, width, height, rotation, in mm on the board and seen from the top. Only parts marked `tall` are checked as bodies. A part with through-hole pads has to say `true` or `false`, otherwise it is a finding. If nothing was measured, the exit code is 2, not 0.

We had to learn that last part before: a checker sees only what is in its list. Our own [`placement_check.py`](https://github.com/Sepehr-dev632/pcb-agent-playbook/blob/main/scripts/placement_check.py) measures around ICs. A 4-pin header is no IC and has too few pads for its warning, so that script does not report the header in the example above.

## Check 2: the fab limit is not your design limit

In the layout of the repair, a second reviewer found gaps of 0.150 to 0.159 mm between the positive cell net and its neighbours. Before it, nothing there was under 0.20 mm. The fab limit was 0.127 mm, so the DRC had nothing to say.

The board can be made that way. But this net comes straight from the cell, with no fuse before it. A solder bridge on a signal line costs a signal. A bridge here shorts the cell.

So give such nets their own rule:

| Net class | Gap | Kind of number |
|---|---|---|
| Everything else | fab limit or a little more | from the fab |
| Before the fuse: cell plus, and what lies next to it | we use 0.20 mm | judgement, not a standard |

Put it into the DRC as a net class rule, not into a note. Then the next rework cannot forget it. For mains or higher voltages this is not enough; creepage and clearance come from the safety standard there.

## Check 3: before and after, same scale, side by side

Numbers answer only the questions somebody asked. None of our gates asked for the distance to the header plastic.

- Same scale, same crop, same layers, same colours. Two screenshots with different zoom hide exactly this kind of change.
- Draw the bodies and the silkscreen, not only the copper.
- Ask first **what changed and why**, then whether it looks good. The picture of the new state alone had already passed once.
- Turn what the eye found into a number. That is how the 0.6 mm rule came about.

## Check 4: compare the stored board with the state before

Write down which objects the job may change. Then compare everything else, object by object.

```
python body_gap.py example_after.json --before example_before.json --moved R1,R2

...
diff  R3: changed, not on the list
3 findings, 1 unexpected changes, 6 pads measured, limit 0.6 mm
```

The script compares parts and pads only. On a real board also compare tracks, vias, areas, keep-outs, texts and the net of every pad.

**Compare what is stored, not what the tool says it has.** When we wrote the repair, four deleted tracks were gone for the scripting interface and for every export. After closing and opening the file they were back, now as shorts to signal lines: 26 spacing errors. The rule check had seen them, the object comparison had not. So the order is: back up, save, close, open, export, compare, rule check. In the final file 36 parts had moved, all of them on the list, and no pad had changed its net.

## Checklist

- [ ] Every tall and through-hole part has a real body outline
- [ ] Pads of the neighbours keep your gap to it, on the right side
- [ ] The checker reports how much it measured, and 0 counts as a failure
- [ ] Unfused nets have their own, wider rule in the DRC
- [ ] Before and after pictures at the same scale, with bodies and silkscreen
- [ ] File closed, opened again, compared with the state before the job
- [ ] Rule check run on the reopened file

## Limits

- The script knows rectangles only. A round pad is treated as a square, so a gap at its corner can read too small, never too large.
- It has no heights and does not know the space your iron needs.
- Tested with seven unit tests and the invented example, not with the export of a particular EDA tool. You have to write that export.
- The numbers come from one board design and were read from its data. That board has not been built yet.

## Related

- [Failure log](https://github.com/Sepehr-dev632/pcb-agent-playbook/blob/main/references/failure-log.md) of pcb-agent-playbook: row 5 (previews without a body check), 27 (parts missing in the checker's list) and 30 (the editor joins tracks by itself) are earlier cases of the same kind.
- [Placement rules](https://github.com/Sepehr-dev632/pcb-agent-playbook/blob/main/references/placement-rules.md): body gaps for hand assembly.

Files: [`body_gap.py`](body_gap.py), [`test_body_gap.py`](test_body_gap.py), [`make_example.py`](make_example.py) (writes the example files and the picture).
