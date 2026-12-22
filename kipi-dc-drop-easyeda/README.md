# DC drop and hot spots from an EasyEDA Pro board with KiPI

We ran [KiPI](https://github.com/drewsum/KiPI) (open source, GPL-3.0, by Drew Maatman) on a 4-layer battery-powered audio board drawn in EasyEDA Pro. KiPI meshes the copper, then solves DC drop, current density and the copper heating for each power rail. It found three real problems that our own layout scoring and DRC had passed.

> **Corrected on 22 December 2026.** The first version of this note gave 480 A/mm² and +16 °C for the worst neck, and "pass". The exported board carried the wrong layer stack-up. With the real one it is about 970 A/mm² and +26 °C, over our 20 °C limit. See [Check the stack-up first](#check-the-stack-up-first). All numbers here are computed; nothing is measured on hardware yet.

## The pipeline

1. **Export ODB++ from EasyEDA Pro.** From a script or the CLI (`easyeda-pro invoke`), call `eda.pcb_ManufactureData.getOpenDatabaseDoublePlusFile()` and save the `.tgz`. This only reads the board. Nothing in the design changes.
2. **Run KiPI standalone.** Its launcher installs its own Python environment on the first start. KiCad is not needed.
3. **Describe the rails.** Sources (VRMs), loads with their currents, and series parts (fuse, MOSFETs, sense resistor) entered as resistances.
4. **Solve.** You get the drop at every load pin, PASS/FAIL against your tolerance, current density maps and a temperature map.

## Setup traps we hit on Windows

- **Python 3.13.0 venv has no working Tk.** Run from a venv, the launcher says *"this Python cannot open a setup window (it has no tkinter)"*. Tk is installed, but the venv can't find `init.tcl`. Fix: set `TCL_LIBRARY` and `TK_LIBRARY` to the base install's `tcl\tcl8.6` and `tcl\tk8.6` before starting the launcher. A 10-line `.pyw` wrapper that sets them and then calls `runpy.run_path("kipi_launcher.pyw")` works, and you can point a desktop shortcut at it.
- **The setup file is not imported, it is found.** *Import...* only takes power-tree formats (`.pdn.json`, `.bud`, `.json`). KiPI reads `<board>.kipi-setup.yml` from the board's own folder. To keep two cases (charge and discharge), give each its own folder with a copy of the board and its setup file.
- **PARDISO is optional.** It adds about 200 MB to the download and about 670 MB on disk. It makes big solves several times faster (about 8 s down to 1 s for one rail). On a small board you can skip it.
- **The environment is installed on C:** (`%LOCALAPPDATA%\KiPI`), wherever the launcher itself is.

## Check the stack-up first

This one cost us a wrong verdict. EasyEDA Pro keeps a *physical* stack-up that is separate from the number of copper layers. Ours was still the 2-layer default, although the board has four layers. The ODB++ export carries it, and KiPI believed it: 35 µm copper on every layer, and dielectrics of 1.51, 0.012 and 0.012 mm.

We noticed only the inner copper thickness (17.5 µm in reality) and compensated by doubling the inner resistivity. That is right for the voltage drop and wrong for everything else:

| Same board, same loads, 35 °C ambient | Battery-to-amplifier drop | Peak density, inner layer | Peak rise, inner layer (limit 20 °C) |
|---|---|---|---|
| Exported stack-up, inner resistivity × 2 | 318 mV | 483 A/mm² | 15.9 °C, pass |
| Dielectrics as ordered, still 35 µm and resistivity × 2 | 317 mV | 483 A/mm² | 22.4 °C, **fail** |
| Dielectrics as ordered, 17.5 µm inner copper | 317 mV | **966 A/mm²** | 26.2 °C, **fail** |

- **Drop** depends on resistivity ÷ thickness, so the trick works.
- **Current density** is current ÷ (width × thickness). With the wrong thickness it is wrong by the same factor of two.
- **Heat** needs the real dielectrics. A 12 µm "dielectric" glues the hot inner layer to the outer copper, and all four layers come out almost equally warm (14.6 to 15.9 °C). That flat result was the hint we missed.

So, before you believe a temperature or an A/mm² value, print the stack-up that the solver loaded:

```python
# SPDX-License-Identifier: GPL-3.0-or-later   (imports KiPI)
from kipi.sources.registry import open_board      # KiPI 6737430, PYTHONPATH = its clone
board = open_board("board.tgz").load()
for layer in board.stackup.copper + board.stackup.dielectrics:
    print(type(layer).__name__, layer.thickness_mm)
```

Fix it in EasyEDA Pro (physical stack-up settings) before the export. In a script you can also set `thickness_mm` on those objects before solving.

## What it found that our scoring and DRC missed

| Finding | Why rule checks miss it |
|---|---|
| A copper neck of 0.3 mm in an inner-layer battery pour that was 3 mm wide before, about 970 A/mm², +26 °C | Two tracks moved to that layer to raise a layout score cut the pour. Each step passed DRC, but nothing checked how wide the remaining pour was. |
| A charger ground return carrying about 3 A through a single 0.2 mm via | DRC checks via size, not the current through it. |
| Vias near the battery wire landing carrying 1 to 1.5 A each | Same reason: nothing ties a via to its current. |

The rails still passed on voltage: 3.0 % from the battery to the amplifier, and 4.3 % at the worst pin of the USB input, against a 5 % limit. The heat in the neck did not pass.

**Lesson:** any change that moves copper on a power layer needs a fresh drop and density check. A layout score can go up while the power path gets worse.

## How far to trust estimated series resistances

We entered the fuse, the two MOSFETs and the power-path switch as estimates (about 24 mΩ in total, roughly 90 mV of a 318 mV drop at 3.76 A). The copper part comes from the real geometry, but it is only as good as its inputs: nominal copper thickness, 20 µm of plating in the vias, a 0.5 mm mesh and cold copper. With the heating included, the drop grows from 318 to about 340 mV. If the estimates are off by ±50 %, the result moves from about 2.5 % to 3.4 %. That does not change the verdict for this rail. The USB input is different: it has only 34 mV of margin and an estimated switch in its path, so it needs datasheet maximum values before we trust the pass.

## Sources

- KiPI README and user guide: https://github.com/drewsum/KiPI
- EasyEDA Pro API, `pcb_ManufactureData`: https://prodocs.easyeda.com/en/api/guide/
