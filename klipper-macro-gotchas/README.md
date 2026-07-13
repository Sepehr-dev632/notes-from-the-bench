# Klipper macros: two silent gotchas (digits in names, SET_KINEMATIC_POSITION)

**TL;DR:** Two Klipper behaviours fail without any startup error:
- **Macro names:** a `[gcode_macro]` named `MODE_3DPRINT` loads fine, but it is dispatched as `MODE_3` and never runs.
- **Homing state:** `SET_KINEMATIC_POSITION Z=0` marks **X, Y and Z** as homed, not just Z.

Only live-testing every macro through the API caught them.

## Context

These came up in mode-switch macros on a multi-tool CNC gantry (print head, spindle, dispenser) running Klipper (host v0.13.0) with Moonraker. X and Y home on endstops; Z is zeroed by hand per tool.

## Gotcha 1: a digit followed by a letter in a macro name

Klipper splits every incoming line with one regex and builds the command name from the first three parts (`klippy/gcode.py`):

```python
args_r = re.compile('([A-Z_]+|[A-Z*])')
parts = args_r.split(line.upper())
cmd = ''.join(parts[:3]).strip()
```

- **What happens:** `MODE_3DPRINT` splits into `['', 'MODE_', '3', 'DPRINT', '']`. The command becomes `MODE_3`, and `DPRINT` is treated as a parameter.
- **Result:** Klipper answers `Unknown command:"MODE_3"`. The macro itself *is* registered under its full name, so the config loads with no error. It just can't be reached.
- **Symptom:** the button in the UI "does nothing". The error shows up only in the G-code console (Moonraker `/server/gcode_store`) or `klippy.log`.
- **Fix:** never put a digit directly before a letter in a macro name. Use `MODE_PRINT`, not `MODE_3DPRINT`.
- **Trailing digits:** a name like `TEST_2` parses back to `TEST_2` from the same code, so it should be safe. We derived this from the code and did not test it live.

## Gotcha 2: SET_KINEMATIC_POSITION marks all axes homed

- **Observed:** `SET_KINEMATIC_POSITION Z=0` with X and Y not homed left `printer.toolhead.homed_axes` = `'xyz'`.
- **Documented:** the current Klipper docs say `SET_HOMED` defaults to `XYZ`, so even a bare `SET_KINEMATIC_POSITION` marks every axis homed. Unspecified axes keep their position value.
- **Risk:** in a hybrid scheme (endstops for X/Y, manual zero for Z), zeroing Z first makes X and Y look "homed" at a random position. `G1` moves on them are then allowed with no real reference.
- **Fix, either one:**
  - pass `SET_HOMED=Z` (or `SET_HOMED=` to change nothing), if your Klipper version supports the parameter. Check `G-Codes.md` for your version;
  - guard the macro: refuse to run unless `'x'` and `'y'` are already in `printer.toolhead.homed_axes`.

```ini
[gcode_macro UNLOCK_Z]
gcode:
  {% if 'x' not in printer.toolhead.homed_axes or 'y' not in printer.toolhead.homed_axes %}
    { action_raise_error("Home X and Y first (HOME_XY)") }
  {% endif %}
  SET_KINEMATIC_POSITION Z=0 SET_HOMED=Z
```

On a Klipper version without `SET_HOMED`, drop that parameter; the guard alone still protects X and Y.

## Checklist for new macros

- [ ] Name has only letters, underscores and trailing digits.
- [ ] Each macro is run once through the API (`POST /printer/gcode/script`), not just loaded.
- [ ] The console (`/server/gcode_store`) is read after each call. "Config loaded" is not "macro works".
- [ ] Any use of `SET_KINEMATIC_POSITION` names the axes it marks homed, or checks `homed_axes` first.

## References

- Klipper G-code parser, `klippy/gcode.py`: <https://github.com/Klipper3d/klipper/blob/master/klippy/gcode.py>
- Klipper G-Codes, `SET_KINEMATIC_POSITION`: <https://www.klipper3d.org/G-Codes.html#set_kinematic_position>
- Klipper command templates: <https://www.klipper3d.org/Command_Templates.html>
- Moonraker API (`/printer/gcode/script`, `/server/gcode_store`): <https://moonraker.readthedocs.io/en/latest/web_api/>

*Found while building tool-change macros for a hobby CNC, July 2026.*
