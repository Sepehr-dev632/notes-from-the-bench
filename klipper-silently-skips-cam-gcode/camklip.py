#!/usr/bin/env python3
"""camklip - make CAM G-code safe for Klipper, and show what Klipper would do with it as is.

    python camklip.py check   job.nc  [--config printer.cfg] [--known M3,M4,M5,G2,G3]
    python camklip.py convert job.nc out.gcode --dwell s|ms [--stops drop|MACRO] [--rapid 1500]

`check` splits every line the way Klipper does (first word = command, everything else =
parameters) and lists the lines that would be skipped, would raise an error, or would lose
a second command. Exit code 1 if anything is wrong.

`convert` reads the file as RS-274 (modal motion, several commands per line, "(...)"
comments, leading zeros) and writes one Klipper command per line. It refuses what it cannot
translate safely instead of guessing, then runs `check` on its own output and compares every
end point with the source.

Nothing is sent to a machine. Standard library only. MIT license.
"""
import argparse
import glob
import math
import os
import re
import sys

# Commands a stock Klipper knows without any config section (the ones CAM files can contain).
STOCK = {"G0", "G1", "G4", "G20", "G21", "G28", "G90", "G91", "G92", "M18", "M82", "M83", "M84", "M105",
         "M112", "M114", "M115", "M204", "M220", "M221", "M400"}
# What a CNC config usually adds: macros for spindle and coolant, and [gcode_arcs].
USUAL = {"M3", "M4", "M5", "M8", "M9", "G2", "G3", "G17", "G18", "G19"}


# --------------------------------------------------------------------------- Klipper's view
def klipper_split(line):
    """Return (command, params) the way Klipper's dispatcher sees one line."""
    line = line.strip().split(";", 1)[0].upper()
    parts = re.findall(r"([A-Z_]+|\*)([^A-Z_*]*)", line)
    lead = re.match(r"[^A-Z_*]*", line).group(0)
    words = list(parts)
    if lead == "" and words and words[0][0] == "N":
        words = words[1:]
        cmd = "".join(words[0]).strip() if words else ""
    else:
        cmd = (lead + ("".join(words[0]) if words else "")).strip()
    return cmd, {k: v.strip() for k, v in parts}


def is_float(text):
    try:
        float(text)
        return True
    except ValueError:
        return False


def bare(line):
    """The line without ';' and '(...)' comments, upper case."""
    return re.sub(r"\([^)]*\)", " ", line.split(";", 1)[0].upper()).strip()


def is_move(line):
    """Does the CAM program mean this line as a move?"""
    code = bare(line)
    return bool(re.search(r"[XYZIJ]\s*[-+.\d]", code)
                and not re.search(r"G\s*(4|04|28|30|53|92)(?!\d)", code))


def judge(line, known, absolute=True):
    """Return (verdict, detail) for one line, as Klipper would treat it.

    empty / runs / comment (skipped, harmless) / differs (runs, but not as CAM means it) /
    skipped / partial (a part of the line is lost) / error (the job stops here)
    """
    cmd, params = klipper_split(line)
    if not cmd:
        return "empty", ""
    if cmd not in known:
        off = {"M107": "0", "M106": params.get("S", "1"), "M104": params.get("S", "0"),
               "M140": params.get("S", "0")}.get(cmd)
        if off is not None and not is_float(off):
            return "error", f"cannot parse S{off!r}"
        if off is not None and float(off) == 0:
            return "empty", ""                         # Klipper ignores "off" for a missing part
        if cmd.startswith("(") and not bare(line):
            return "comment", ""
        return "skipped", cmd.split("(")[0].strip() or bare(line).split()[0]
    if cmd == "G20":
        return "error", "Klipper has no inch mode"
    numbers = {"G0": "XYZEF", "G1": "XYZEF", "G2": "XYZEFIJKR", "G3": "XYZEFIJKR", "G92": "XYZE"}.get(cmd, "")
    for key in numbers:
        if key in params and not is_float(params[key]):
            return "error", f"cannot parse {key}{params[key]!r}"
    if cmd in ("G0", "G1", "G2", "G3"):
        if "F" in params and float(params["F"]) <= 0:
            return "error", "feed rate must be above zero"
        if cmd in ("G2", "G3"):
            if "R" in params:
                return "error", "arc with R"
            if not any(float(params.get(k, 0)) for k in "IJK"):
                return "error", "arc without a centre (I, J)"
            if not absolute:
                return "error", "arc in relative mode"
    if cmd == "G4" and not is_float(params.get("P") or "0"):
        return "error", "cannot parse P"
    if re.fullmatch(r"[GM]\d+(\.\d+)?", cmd):
        found = re.findall(r"([GMT])\s*(\d+(?:\.\d+)?)", bare(line))
        if len(found) > 1:
            return "partial", f"only {cmd} runs, lost: " + " ".join(a + b for a, b in found[1:])
        if cmd not in ("G0", "G1", "G2", "G3", "G28", "G92") and any(k in params for k in "XYZ"):
            return "partial", f"only {cmd} runs, the coordinates are lost"
        lost = [k for k in "FS" if k in params and (cmd[0] == "G" or k == "F")
                and not (k == "F" and cmd in ("G0", "G1", "G2", "G3"))]
        if lost:
            return "partial", f"{cmd} ignores {' and '.join(lost)}"
        for key, value in params.items():
            if value and not is_float(value) and key not in "GM":
                return "partial", f"{key} arrives as {value!r}, a macro that wants a number gets 0"
    if cmd == "G28":
        return "differs", "homes the machine here"
    if cmd == "G4" and 0 < float(params.get("P") or 0) < 20:
        return "differs", f"waits {params['P']} milliseconds, not seconds"
    return "runs", cmd


def simulate(lines, known):
    """Follow the job as Klipper would run it, up to the first error.

    Returns [(command, end point, spindle on)] and the number of the line that stops the job.
    """
    pos, absolute, spindle, moves = {}, True, False, []
    for number, line in enumerate(lines, 1):
        verdict, _ = judge(line, known, absolute)
        if verdict == "error":
            return moves, number
        if verdict not in ("runs", "partial", "differs"):
            continue
        cmd, params = klipper_split(line)
        if cmd in ("G90", "G91"):
            absolute = cmd == "G90"
        elif cmd in ("M3", "M4"):
            speed = params.get("S") or "0"
            spindle = is_float(speed) and float(speed) > 0
        elif cmd == "M5":
            spindle = False
        elif cmd in ("G0", "G1", "G2", "G3"):
            axes = [a for a in "XYZ" if a in params]
            for a in axes:
                value = float(params[a])
                pos[a] = value if absolute else pos.get(a, 0.0) + value
            if axes or cmd in ("G2", "G3"):
                moves.append((cmd, dict(pos), spindle))
    return moves, None


def read_known(config):
    """Collect macro names and [gcode_arcs] from a printer.cfg and its includes."""
    known, todo, seen = set(), [config], set()
    while todo:
        path = os.path.abspath(todo.pop())
        if path in seen:
            continue
        seen.add(path)
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read()
        for kind, name in re.findall(r"(?m)^\[\s*(gcode_macro|include|gcode_arcs|pause_resume)\s*([^\]]*)\]", text):
            if kind == "gcode_macro":
                known.add(name.strip().upper())
            elif kind == "pause_resume":
                known |= {"PAUSE", "RESUME", "CANCEL_PRINT"}
            elif kind == "gcode_arcs":
                known |= {"G2", "G3", "G17", "G18", "G19"}
            else:
                files = glob.glob(os.path.join(os.path.dirname(path), name.strip()))
                if not files:
                    print(f"warning: [include {name.strip()}] matches no file", file=sys.stderr)
                todo += files
    return known


def check(lines, known, limit=12, out=print, translated=False):
    """Print a report. Returns True when Klipper would run the file completely and as meant.

    translated=True: short dwells are intended, because convert() has already set the unit.
    """
    count = dict.fromkeys(("runs", "empty", "comment", "differs", "skipped", "partial", "error"), 0)
    skipped, details, wanted, absolute = {}, [], 0, True
    for n, line in enumerate(lines, 1):
        verdict, detail = judge(line, known, absolute)
        count[verdict] += 1
        absolute = {"G90": True, "G91": False}.get(klipper_split(line)[0], absolute)
        wanted += is_move(line)
        if verdict == "skipped":
            skipped[detail] = skipped.get(detail, 0) + 1
        if verdict in ("error", "partial", "differs"):
            details.append(f"  line {n}: {verdict}: {detail}: {line.strip()}")
    moves, stopped = simulate(lines, known)
    cold = sum(1 for _, p, on in moves if p.get("Z", 0.0) < 0 and not on)
    out(f"move lines in the file: {wanted}, executed by Klipper: {len(moves)}")
    out(f"skipped lines: {count['skipped']}  errors: {count['error']}  partly lost: {count['partial']}"
        f"  other meaning: {count['differs']}  comment lines (harmless): {count['comment']}")
    for name, number in sorted(skipped.items(), key=lambda kv: -kv[1])[:limit]:
        out(f"  skipped {number:5d} x {name}")
    for text in details[:limit]:
        out(text)
    if stopped:
        out(f"STOP: Klipper ends the job with an error at line {stopped}")
    if cold:
        out(f"DANGER: {cold} moves end below Z0 with the spindle off")
    other = count["differs"] and not translated
    return not (count["skipped"] or count["error"] or count["partial"] or other or cold)


# --------------------------------------------------------------------------- RS-274 view
class Refused(Exception):
    pass


WORD = re.compile(r"([A-Z])\s*([-+]?(?:\d+\.?\d*|\.\d+))")
IGNORED_G = {"17", "40", "49", "54", "61", "64", "80", "91.1", "94"}   # defaults Klipper already has
MOTION = {"0", "1", "2", "3"}


def norm(number):
    """'01' -> '1', '00' -> '0', '91.10' -> '91.1'"""
    return f"{float(number):g}"


def convert(lines, dwell=None, stops=None, rapid=1500.0, name="source"):
    """Translate RS-274 lines. Returns (output lines, end points, notes). Raises Refused."""
    out, path, notes = [f"; converted by camklip from {name}"], [], []
    motion = feed = sent_feed = absolute = speed = None
    spindle, coolant, scale, units, ended = None, False, 1.0, False, False
    pos = {}

    def refuse(n, why, raw):
        raise Refused(f"line {n}: {why}: {raw.strip()}")

    def stop(n, m, raw):
        if stops is None:
            refuse(n, f"M{m} is a stop or tool change; Klipper would skip it. "
                      "Say --stops drop or --stops YOUR_MACRO", raw)
        if stops == "drop":
            notes.append(f"line {n}: M{m} dropped, the job will NOT stop here")
        else:
            out.append(stops)

    for n, raw in enumerate(lines, 1):
        text = raw.strip()
        remarks = re.findall(r"\(([^)]*)\)", text)
        code = re.sub(r"\([^)]*\)", " ", text)
        if ";" in code:
            code, tail = code.split(";", 1)
            remarks.append(tail)
        for remark in remarks:
            if remark.strip():
                out.append("; " + remark.strip())
        code = code.strip().upper()
        if code in ("", "%"):
            continue
        if ended:
            refuse(n, "code after the end of the program", raw)
        words = WORD.findall(code)
        if WORD.sub("", code).strip():
            refuse(n, "not plain G-code words", raw)
        gs = [norm(v) for k, v in words if k == "G"]
        ms = [norm(v) for k, v in words if k == "M"]
        val = {k: v for k, v in words if k not in "GMN"}
        letters = [k for k, _ in words if k not in "GM"]
        if len(letters) != len(set(letters)):
            refuse(n, "the same letter twice", raw)
        for group in (MOTION, {"20", "21"}, {"90", "91"}):
            if len(group & set(gs)) > 1:
                refuse(n, "two G codes of the same group", raw)
        if len({"3", "4", "5"} & set(ms)) > 1:
            refuse(n, "two spindle commands", raw)
        for g in gs:
            if g not in IGNORED_G | MOTION | {"4", "20", "21", "90", "91"}:
                refuse(n, f"G{g} has no safe translation", raw)
        for m in ms:
            if m not in {"0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "30"}:
                refuse(n, f"M{m} has no safe translation", raw)
        for letter in val:
            if letter not in "XYZIJFSPTHD":
                refuse(n, f"word {letter} is not supported", raw)
        # RS-274 order inside one line:
        # feed, speed, tool change, spindle, coolant, dwell, modes, motion, stop
        if "20" in gs or "21" in gs:
            scale, units = (25.4 if "20" in gs else 1.0), True
        if "F" in val:
            feed = float(val["F"]) * scale
        if "S" in val:
            speed = val["S"]
        if "6" in ms:
            if spindle:                                 # RS-274: a tool change stops the spindle
                out.append("M5")
                spindle = None
            stop(n, "6", raw)
        for m in ms:
            if m in ("3", "4"):
                if speed is None or float(speed) <= 0:
                    refuse(n, f"M{m} without a spindle speed", raw)
                spindle = f"M{m}"
                out.append(f"{spindle} S{speed}")
            elif m == "5":
                spindle = None
                out.append("M5")
            elif m in ("7", "8", "9"):
                coolant = m != "9"
                out.append(f"M{m}")
        if "S" in val and spindle and not {"3", "4", "5"} & set(ms):
            out.append(f"{spindle} S{speed}")
        if "4" in gs:
            if "P" not in val:
                refuse(n, "dwell without P", raw)
            if dwell not in ("s", "ms"):
                refuse(n, "dwell found: say --dwell s or --dwell ms (Klipper wants ms)", raw)
            if float(val["P"]) < 0:
                refuse(n, "negative dwell", raw)
            wait = float(val["P"]) * (1000 if dwell == "s" else 1)
            if wait > 120000:
                refuse(n, f"dwell of {wait / 1000:g} s, probably the wrong --dwell unit", raw)
            out.append(f"G4 P{wait:.0f}")
        for g in gs:
            if g in ("90", "91") and absolute != (g == "90"):
                absolute = g == "90"
                out.append(f"G{g}")
        for g in gs:
            if g in MOTION:
                motion = g
            elif g == "80":
                motion = None
        axes = [a for a in "XYZ" if a in val]
        if axes or "I" in val or "J" in val:
            if motion is None:
                refuse(n, "coordinates before any G0/G1/G2/G3", raw)
            if absolute is None:
                absolute = True
                out.append("G90")
                notes.append(f"line {n}: no G90/G91 before the first move, G90 assumed")
            arc = motion in ("2", "3")
            if arc and not absolute:
                refuse(n, "Klipper cannot do arcs in relative mode", raw)
            if arc and not any(float(val.get(k, 0)) for k in "IJ"):
                refuse(n, "arc without a centre (I, J)", raw)
            if not arc and ("I" in val or "J" in val):
                refuse(n, "I/J without an arc", raw)
            if arc:
                if "X" not in pos or "Y" not in pos:
                    refuse(n, "arc from an unknown start point", raw)
                cx, cy = (pos[a] + float(val.get(k, 0)) * scale for a, k in ("XI", "YJ"))
                ends = [float(val[a]) * scale if a in val else pos[a] for a in "XY"]
                r1, r2 = math.hypot(pos["X"] - cx, pos["Y"] - cy), math.hypot(ends[0] - cx, ends[1] - cy)
                if abs(r1 - r2) > 0.02 + 0.002 * r1:
                    refuse(n, f"start radius {r1:.3f} and end radius {r2:.3f} mm differ "
                              "(absolute arc centre?)", raw)
            if not units:
                units = True
                notes.append(f"line {n}: no G20/G21 before the first move, millimetres assumed")
            line = f"G{motion}"
            for a in axes + ([a for a in "IJ" if a in val] if arc else []):
                line += f" {a}{val[a]}" if scale == 1.0 else f" {a}{float(val[a]) * scale:.5f}"
            # In Klipper G0 is the same command as G1: it moves at the last F it has seen.
            want = rapid if motion == "0" else feed
            if want is None:
                refuse(n, "cutting move before any feed rate", raw)
            if want <= 0:
                refuse(n, "feed rate must be above zero", raw)
            if want != sent_feed:
                line += f" F{want:g}"
                sent_feed = want
            out.append(line)
            for a in axes:
                value = float(val[a]) * scale
                pos[a] = value if absolute else pos.get(a, 0.0) + value
            path.append(dict(pos))
        for m in ms:
            if m in ("0", "1"):
                stop(n, m, raw)
            elif m in ("2", "30"):
                ended = True
    if spindle:
        out.append("M5")
        notes.append("source never stops the spindle, M5 added at the end")
    if coolant:
        out.append("M9")
        notes.append("source never stops the coolant, M9 added at the end")
    return out, path, notes


def same_path(path, lines, known, tol=1e-4):
    """Do the converted lines visit the same end points as the source?"""
    moves, stopped = simulate(lines, known)
    moves = [p for _, p, _ in moves]
    if stopped or len(moves) != len(path):
        return False
    return all(a.keys() == b.keys() and all(abs(a[k] - b[k]) <= tol for k in a)
               for a, b in zip(path, moves))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=("check", "convert"))
    ap.add_argument("source")
    ap.add_argument("target", nargs="?")
    ap.add_argument("--config", help="printer.cfg: read macro names and [gcode_arcs] from it")
    ap.add_argument("--known", help="comma list of commands your config adds "
                                    f"(default without --config: {','.join(sorted(USUAL))})")
    ap.add_argument("--dwell", choices=("s", "ms"), help="unit of P in the source file")
    ap.add_argument("--stops", help="what to do with M0/M1/M6: 'drop' or the name of your macro")
    ap.add_argument("--rapid", type=float, default=1500.0, help="mm/min for G0 (default 1500)")
    a = ap.parse_args(argv)
    known = set(STOCK)
    if a.config:
        known |= read_known(a.config)
    if a.known:
        known |= {k.strip().upper() for k in a.known.split(",") if k.strip()}
    if not a.config and not a.known:
        known |= USUAL
    if a.stops and a.stops != "drop" and klipper_split(a.stops)[0] not in known:
        if a.config or a.known:
            ap.error(f"--stops {a.stops}: no such macro in your config")
        print(f"note: make sure that your config has a macro {a.stops}; not checked without --config")
        known.add(klipper_split(a.stops)[0])
    with open(a.source, encoding="utf-8", errors="replace") as f:
        lines = f.read().splitlines()
    if a.mode == "check":
        return 0 if check(lines, known) else 1
    if not a.target:
        ap.error("convert needs an output file")
    try:
        out, path, notes = convert(lines, a.dwell, a.stops, a.rapid, os.path.basename(a.source))
    except Refused as e:
        print("REFUSED:", e, file=sys.stderr)
        return 2
    for note in notes:
        print("note:", note)
    ok = check(out, known, translated=True) and same_path(path, out, known)
    if not ok:
        print("NOT WRITTEN: the converted file did not pass its own check", file=sys.stderr)
        return 1
    with open(a.target, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n")
    print(f"written: {a.target}, {len(path)} moves, end points as read from the source")
    return 0


if __name__ == "__main__":
    sys.exit(main())
