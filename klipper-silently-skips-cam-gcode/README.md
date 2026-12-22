# "Print complete", ruined board: Klipper silently skips CAM G-code

**TL;DR:** Klipper takes the **first word** of a line as the command and compares it as text. `G00`, `G01`, `M03`, `S12000M03`, `F120` and a bare `X2Y17` are all unknown to it. An unknown command is not an error: Klipper prints one console line, skips the whole line and goes on. The job still ends as complete.

- Default FlatCAM output: **0 of 429** moves run. pcb2gcode isolation output: **0 of 231**. That is the harmless case, because nothing happens.
- pcb2gcode **drill** output: 13 of 15 moves run and `M3` does not. The bit plunges **with the spindle off**.
- [`camklip.py`](camklip.py) in this folder shows what Klipper would do with a file, and rewrites it so that every move runs. We checked it against Klipper's own parser.

## Context

A hobby CNC gantry runs Klipper instead of GRBL or Mach3, with `M3`/`M5`/`M8`/`M9` as macros and `[gcode_arcs]` for `G2`/`G3`. The first PCB isolation job on it went wrong:

- the spindle seemed to start late;
- the bit was never lifted between features and cut through the traces into the fibreglass;
- the final retract never came;
- Klipper logged `Finished SD card print`, and the web interface showed the job as completed.

## What the log said

| Skipped in that job (from `klippy.log`) | Lines | Effect |
|---|---|---|
| `G00 ...` | 34 | 33 lifts and rapid moves, and the opening line `G00G21G90`; all moves that did run ended at Z −0.08 mm |
| `S12000M03` | 1 | read as command `S12000`; `M3` never ran |
| `X2Y17.125F170.0` | 1 | a modal move without a G word, read as command `X2` |
| `M09` | 1 | coolant/air off is missing |

We found the `G00` lines on the same day and left the late spindle open as a separate problem. In December we went back to the same log. The commanded spindle PWM was **0 % for the first 27 s of the job**, then 95 %. The file asks for S12000, which our `M3` macro turns into 100 %, so the 95 % did not come from the file. It matches the incident report: the operator had switched the spindle on by hand.

## Why: one line of parser

Klipper splits a line into letters and the text after them, and joins the first pair into the command name. There is no number parsing, so `G00` and `G0` are two different names. Only `;` starts a comment.

| CAM line | Klipper sees | Result |
|---|---|---|
| `G01 X1 Y2` | command `G01` | skipped |
| `G00 S10000`, then a bare `M3` | command `G00`, then `M3` without `S` | speed is lost; a macro with a default of 0 stays off |
| `S12000M03` | command `S12000` | skipped |
| `F120.0` alone | command `F120.0` | skipped, the old feed rate stays |
| `X2Y17` (modal) | command `X2` | skipped |
| `M5 (Spindle stop.)` | command `M5 (` | skipped, **the spindle keeps running** |
| `M3 S12000 (on)` | `S` = `12000 (` | `M3` runs, but a macro that reads `params.S\|float` gets 0 (Jinja's documented default) |
| `G0 Z2 ( retract )` | `Z` = `2 (` | a real error: `Unable to parse move`, the job stops |
| `G21 G90` | command `G21`, `G90` becomes a parameter | the second command is lost |
| `M6`, `M0` | unknown | the tool-change stop does **not** stop |
| `G04 P1.0` | skipped; as `G4 P1.0` it waits 1 **ms** | pcb2gcode means 1 second |

Two more traps appear once the numbers are fixed:

- **`G0` is not a rapid move.** In Klipper `G0` and `G1` are the same function and share the last `F`. A travel move after a slow plunge crawls. If you add a fast `F` to the travel move, the next cut without its own `F` runs at that speed.
- **Fixing only the leading zeros is not enough.** With `G00` → `G0` the machine moves again, but `S12000M03` and `M5 (Spindle stop.)` are still skipped and a bare `M3` still has no speed. That is the more dangerous half.

## What Klipper runs from real CAM files

Replayed offline through Klipper's own `gcode.py`, `gcode_move.py` and `gcode_arcs.py` with a stub printer:

| File (our 40 × 40 mm test board, and the bad job) | Moves in file | Run as it is | Run after `camklip convert` |
|---|---|---|---|
| FlatCAM 8.994, default preprocessor, isolation | 429 | **0** | 429 |
| pcb2gcode 2.4.0, isolation | 231 | **0** | 231 |
| pcb2gcode 2.4.0, outline | 41 | **0** | 41 |
| pcb2gcode 2.4.0, drill | 15 | **13, spindle off** | 15 |
| The job that ruined the board (Vectric, Mach-style post, through our own old adapter) | 289 | **255, spindle off** | 289 |

The parser in Klipper v0.13.0-740 (our machine) and in the master branch of 11 December 2026 (`9ef7a5b018`) is identical in this part.

## The tool

```
python camklip.py check   drill.ngc
python camklip.py convert drill.ngc drill.gcode --dwell s --stops drop
```

`check` prints what would be lost and returns exit code 1, so it can block an upload:

```
move lines in the file: 15, executed by Klipper: 13
skipped lines: 18  errors: 0  partly lost: 0  other meaning: 0  comment lines (harmless): 5
  skipped     3 x G00
  ...
DANGER: 4 moves end below Z0 with the spindle off
```

Give it `--config printer.cfg` and it reads your macro names, so `M3` only counts as known if you really have an `M3` macro.

`convert` does this:

1. Turns `( )` comments into `;` comments and drops `%` and line numbers.
2. Writes one command per line, in the RS-274 order: tool change, spindle, coolant, dwell, modes, motion, stop. A tool change also stops the spindle first.
3. Repeats the modal `G0`-`G3` on every move, and puts the remembered `S` after a bare `M3`.
4. Gives travel moves their own feed (`--rapid`) and restores the cutting feed on the next cut.
5. Converts `G4 P` to milliseconds. You must say which unit the source uses; it does not guess.
6. **Refuses** canned cycles, `G28`, `G43`, `G92`, arcs with `R` or with a centre that does not fit, expressions, and `M0`/`M1`/`M6` until you say what they should do. In CAM files `G28` means "go through a reference point"; in Klipper it starts homing.
7. Adds `M5` if the source never stops the spindle, runs `check` on the result, and compares every end point with its own reading of the source. A file that fails is not written.

## The lesson that cost more than the bug

We had a checker and an adapter before that job. The checker had a list of bad words, and leading zeros were not on it. After the incident we added them to both tools. In December we ran the repaired pair on the same file again: the checker said "looks safe to run", and Klipper would still have skipped `S12000M3`, because the checker sees a perfectly normal `M3` in it.

**A list of known mistakes only finds the mistakes you already know.** What works is to ask the real parser two questions: were any lines skipped, and did as many moves come out as went in?

[`replay_with_klipper.py`](replay_with_klipper.py) does that with your own Klipper checkout, on a PC, without a printer. We also used it to test `camklip`: 100,000 random lines on each of the two Klipper versions, no difference in how a line is split or whether it is skipped, runs or stops the job. The first version of our own tool failed this kind of test in several places, which is the point of having it.

```
python replay_with_klipper.py ~/klipper drill.gcode
python replay_with_klipper.py ~/klipper --fuzz 100000
```

## Checklist

- [ ] `check` ends with exit code 0: nothing skipped, lost, stopped or read differently, and equal move counts.
- [ ] The spindle command stands alone on its line: `M3 S12000`.
- [ ] The first job from a new CAM tool or post-processor runs in the air, 5 mm up.
- [ ] After a job, search the log: `grep "Unknown command" klippy.log`. "Complete" only means the end of the file was reached.
- [ ] Tool changes: decide what `M6`/`M0` do. Skipped is not a decision.

## Limits

- `camklip` does not know your machine: no travel limits, no clamps. It compares end points, not arc centres or feeds.
- Its converted files were checked with the real parser on a PC. On the machine we have so far cut only one small file in this one-command-per-line form (22 moves, written by hand).
- We tested only the default post-processors named above. Others may write clean `G0`/`G1` already; `check` tells you.
- `replay_with_klipper.py` loads Klipper's GPLv3 modules and is therefore GPL-3.0-or-later, unlike the other code here (MIT).

## References

- Klipper G-code dispatcher: <https://github.com/Klipper3d/klipper/blob/master/klippy/gcode.py>
- Klipper move handling (`G0` and `G1`): <https://github.com/Klipper3d/klipper/blob/master/klippy/extras/gcode_move.py>
- Klipper G-Codes: <https://www.klipper3d.org/G-Codes.html>
- Jinja `float` filter and its default: <https://jinja.palletsprojects.com/en/stable/templates/#jinja-filters.float>
- RS-274 order of execution within a line (LinuxCNC manual): <https://linuxcnc.org/docs/html/gcode/overview.html>, section "G-code Order of Execution"
- pcb2gcode: <https://github.com/pcb2gcode/pcb2gcode>
- The same scripts as an agent skill: [klipper-cnc-gcode](https://github.com/Sepehr-dev632/bench-skills/tree/main/klipper-cnc-gcode)
- Related note: [klipper-macro-gotchas](../klipper-macro-gotchas/), where the same parser rule hides macros

*Found after a ruined test board, September 2026; replayed and tool written December 2026.*
