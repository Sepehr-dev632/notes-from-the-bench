#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# (this one file loads Klipper's own GPLv3 modules, so it is not under the MIT license of the rest)
"""Feed G-code to Klipper's real parser, without a printer, and compare with camklip.

    python replay_with_klipper.py /path/to/klipper file.gcode [...]     # replay files
    python replay_with_klipper.py /path/to/klipper --fuzz 20000         # parser comparison

It loads klippy/gcode.py, extras/gcode_move.py and extras/gcode_arcs.py from your own Klipper
checkout and replaces the printer, the reactor and the toolhead by small stubs.
"""
import importlib
import logging
import os
import random
import sys
import types
from collections import Counter, defaultdict

import camklip


class Any:
    """Accept every call a stub does not care about."""
    def __getattr__(self, name):
        return lambda *a, **k: None


class Mutex:
    def __enter__(self): return self
    def __exit__(self, *a): return False


class Reactor(Any):
    def mutex(self): return Mutex()


class Toolhead(Any):
    def __init__(self): self.pos = [0.0] * 4
    def move(self, pos, speed): self.pos = list(pos)
    def get_position(self): return list(self.pos)
    def get_extra_axes(self): return []


class Printer(Any):
    config_error = Exception

    def __init__(self, gcode_module):
        self.command_error = gcode_module.CommandError
        self.events, self.objects = defaultdict(list), {}
    def get_start_args(self): return {}
    def get_reactor(self): return Reactor()
    def register_event_handler(self, event, cb): self.events[event].append(cb)
    def send_event(self, event, *a): return [cb(*a) for cb in self.events[event]]
    def lookup_object(self, name, default=None): return self.objects.get(name, default)
    def load_object(self, config, name, default=None): return self.objects.get(name, default)


class Config:
    def __init__(self, printer): self.printer = printer
    def get_printer(self): return self.printer
    def getfloat(self, name, default=None, **k): return default


class Replay:
    def __init__(self, klipper):
        klippy = os.path.join(os.path.abspath(klipper), "klippy")
        sys.path.insert(0, klippy)
        package = types.ModuleType("extras")
        package.__path__ = [os.path.join(klippy, "extras")]
        sys.modules["extras"] = package
        self.gcode = importlib.import_module("gcode")
        self.printer = Printer(self.gcode)
        self.g = self.gcode.GCodeDispatch(self.printer)
        self.toolhead = Toolhead()
        self.printer.objects.update(gcode=self.g, toolhead=self.toolhead)
        self.move = importlib.import_module("extras.gcode_move").GCodeMove(Config(self.printer))
        self.printer.objects["gcode_move"] = self.move
        importlib.import_module("extras.gcode_arcs").ArcSupport(Config(self.printer))
        self.axis_lines = 0     # G0-G3 lines with a coordinate; "G1 F100" alone is not a move
        for name in ("G0", "G1", "G2", "G3"):
            handler = self.g.register_command(name, None)
            self.g.register_command(name, lambda gcmd, h=handler: self.count(gcmd, h))
        self.calls = []
        for name in ("M3", "M4", "M5", "M8", "M9", "PAUSE"):
            self.g.register_command(name, lambda gcmd, n=name: self.calls.append(
                (n, dict(gcmd.get_command_parameters()))))
        self.g.register_command("G4", lambda gcmd: self.calls.append(("G4", gcmd.get_float("P", 0.0))))
        self.printer.send_event("klippy:ready")
        self.said = []
        self.g.register_output_handler(self.said.append)

    def count(self, gcmd, handler):
        handler(gcmd)
        self.axis_lines += any(a in gcmd.get_command_parameters() for a in "XYZIJ")

    def run(self, lines):
        """Returns the number of move lines, the last point, unknown commands and errors."""
        unknown, errors = Counter(), []
        for n, line in enumerate(lines, 1):
            mark = len(self.said)
            try:
                self.g._process_commands([line], need_ack=False)
            except self.gcode.CommandError as e:
                errors.append((n, str(e)))
                break                   # a job from the virtual SD card ends here
            for text in self.said[mark:]:
                if "Unknown command" in text and camklip.bare(line):    # not for pure comments
                    unknown[text.split('"')[1]] += 1
        return self.axis_lines, tuple(round(v, 4) for v in self.toolhead.pos[:3]), unknown, errors


PIECES = ["G0", "G1", "G01", "g1", "G2", "G3", "G4", "G20", "G21", "G28", "G90", "G91", "G92", "M0", "M3", "M05",
          "M5", "M8", "M104", "M106", "M107", "S0", "S12000", "X1.5", "Y-.2", "Z 3", "F120", "F0", "N10", "(note)",
          "( up )", ";", "*", "%", " ", "  ", "P1", "P500", "T1", "_A", "=", "#1", "I0", "I2", "J1", "R5", "-", "7", "X"]


def fuzz(replay, count, seed=1):
    """Random lines: does camklip split and judge them like Klipper does?"""
    rng, seen, bad = random.Random(seed), [], Counter()
    lines = ["".join(rng.choice(PIECES) + rng.choice(["", " "]) for _ in range(rng.randint(1, 6)))
             for _ in range(count)]
    known = set(replay.g.gcode_handlers)
    for line in lines:                                  # 1. what happens to each line
        absolute = rng.random() < 0.7
        replay.g.run_script_from_command("G90" if absolute else "G91")
        _, _, unknown, errors = replay.run([line])
        verdict, detail = camklip.judge(line, known, absolute)
        real = "error" if errors else "skipped" if unknown else "other"
        mine = verdict if verdict == "error" else "skipped" if verdict == "skipped" else "other"
        if real != mine:
            bad["judged"] += 1
            if bad["judged"] < 8:
                print("differs:", repr(line), "camklip", verdict, detail, "klipper", real, errors, dict(unknown))
    replay.g.gcode_handlers = {}                        # 2. command and parameters
    replay.g.cmd_default = lambda gcmd: seen.append((gcmd.get_command(), gcmd.get_command_parameters()))
    for line in lines:
        seen.clear()
        replay.g._process_commands([line], need_ack=False)
        if seen and camklip.klipper_split(line) != seen[0]:
            bad["split"] += 1
            print("differs:", repr(line), "camklip", camklip.klipper_split(line), "klipper", seen[0])
    print(f"{count} random lines: {bad['split']} split differently, {bad['judged']} judged differently")
    return sum(bad.values())


def main():
    logging.disable(logging.WARNING)
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    if sys.argv[2] == "--fuzz":
        sys.exit(1 if fuzz(Replay(sys.argv[1]), int(sys.argv[3])) else 0)
    status = 0
    for path in sys.argv[2:]:
        with open(path, encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
        replay = Replay(sys.argv[1])
        count, end, unknown, errors = replay.run(lines)
        mine, _ = camklip.simulate(lines, camklip.STOCK | camklip.USUAL | {"PAUSE"})
        real = unknown
        source = sum(bool(camklip.is_move(line)) for line in lines)
        print(f"{os.path.basename(path)}: {count} of {source} move lines executed by Klipper (camklip says {len(mine)}), "
              f"{sum(real.values())} commands skipped, {len(errors)} errors")
        print("   macros called:", [c[0] for c in replay.calls][:8])
        last = tuple(round(mine[-1][1].get(a, 0.0), 4) for a in "XYZ") if mine else None
        if count != len(mine) or (mine and last != end):
            print("   camklip DISAGREES", len(mine), last, "klipper", count, end)
            status = 1
        status |= bool(real or errors or count != source)
    sys.exit(status)


if __name__ == "__main__":
    main()
