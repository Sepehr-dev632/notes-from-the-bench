# DC drop and hot spots from an EasyEDA Pro board with KiPI

We ran [KiPI](https://github.com/drewsum/KiPI) (open source, GPL-3.0, by Drew Maatman) on a 4-layer battery-powered audio board drawn in EasyEDA Pro. KiPI meshes the copper, then solves DC drop, current density and the copper heating for each power rail. It found three real problems that our own layout scoring and DRC had passed.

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

## What it found that our scoring and DRC missed

| Finding | Why rule checks miss it |
|---|---|
| A 0.5 mm copper neck in an inner-layer battery pour, about 480 A/mm², +16 °C | Two tracks moved to that layer to raise a layout score cut the pour. Each step passed DRC, but nothing checked how wide the remaining pour was. |
| A charger ground return carrying about 3 A through a single 0.2 mm via | DRC checks via size, not the current through it. |
| Vias near the battery wire landing carrying 1 to 1.5 A each | Same reason: nothing ties a via to its current. |

The rails still passed: the worst one dropped 2.95 % against a 5 % limit. The problem is the heat in those necks, not the voltage.

**Lesson:** any change that moves copper on a power layer needs a fresh drop and density check. A layout score can go up while the power path gets worse.

## How far to trust estimated series resistances

We entered the fuse, the two MOSFETs and the power-path switch as estimates (about 24 mΩ in total, roughly 90 mV of a 318 mV drop at 3.76 A). The copper part comes from the real geometry, so it is exact. If the estimates are off by ±50 %, the result moves from about 2.5 % to 3.4 %. That does not change PASS/FAIL. Datasheet maximum values make the number tighter, but the verdict holds.

## Sources

- KiPI README and user guide: https://github.com/drewsum/KiPI
- EasyEDA Pro API, `pcb_ManufactureData`: https://prodocs.easyeda.com/en/api/guide/
