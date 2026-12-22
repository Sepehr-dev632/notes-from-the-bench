"""Unit tests with small synthetic files. Run: python -m unittest -v test_camklip"""
import os
import tempfile
import unittest

import camklip as c

KNOWN = c.STOCK | c.USUAL


def conv(text, **kw):
    out, path, notes = c.convert(text.strip().splitlines(), **kw)
    return [line for line in out if not line.startswith(";")], path, notes


class KlipperView(unittest.TestCase):
    def test_first_word_is_the_command(self):
        self.assertEqual(c.klipper_split("S12000M03")[0], "S12000")
        self.assertEqual(c.klipper_split("G00X1Y2")[0], "G00")
        self.assertEqual(c.klipper_split("X2Y17.125F170.0")[0], "X2")
        self.assertEqual(c.klipper_split("N10 G1 X5")[0], "G1")
        self.assertEqual(c.klipper_split("M5 (Spindle stop.)")[0], "M5 (")
        self.assertEqual(c.klipper_split("g1 x5 ; y6")[1], {"G": "1", "X": "5"})

    def test_verdicts(self):
        for line, verdict in {
            "G01 X1": "skipped", "G1 X1": "runs", "F120": "skipped", "G0 Z2 ( retract )": "error",
            "G91 G1 X5": "partial", "G20": "error", "; note": "empty", "G2 X1 Y1 R5": "error",
            "M6": "skipped", "G1 X1 (go)": "error", "G4 P1.0": "differs", "G4 P1000": "runs",
            "(only a note)": "comment", "(cut) G1 X5 F9": "skipped", "(stop) M5": "skipped",
            "M106 S255": "skipped", "M106 S0": "empty", "M107": "empty", "M104 S200": "skipped",
            "G90 X5 Y5": "partial", "M8 X7": "partial", "M3 S12000 (on)": "partial", "M3 S12000": "runs",
            "G1 X1 F0": "error", "G2 X1 Y1": "error", "G2 X1 Y1 I0 J0": "error", "G2 I5 J0": "runs",
            "G1 X1 S9000": "partial", "G90 F100": "partial", "G28 X0": "differs", "G92 X0": "runs",
        }.items():
            self.assertEqual(c.judge(line, KNOWN)[0], verdict, line)

    def test_arc_in_relative_mode_and_job_stop(self):
        said = []
        self.assertFalse(c.check(["G91", "G2 X1 Y1 I1 J0 F9", "G1 X5"], KNOWN, out=said.append))
        self.assertTrue(any(s.startswith("STOP") and s.endswith("line 2") for s in said))
        self.assertEqual(c.simulate(["G1 X1 F0", "G1 X5"], KNOWN), ([], 1))

    def test_other_meaning_blocks(self):
        for line in ("G28", "G4 P1"):
            self.assertFalse(c.check([line], KNOWN, out=lambda *_: None), line)

    def test_cold_plunge_is_reported(self):
        said = []
        ok = c.check(["M3 (on)", "G1 Z-1 F60"], KNOWN, out=said.append)
        self.assertFalse(ok)
        self.assertTrue(any("DANGER: 1 moves" in s for s in said))


class Convert(unittest.TestCase):
    def test_the_file_that_ruined_a_board(self):
        out, path, _ = conv("G00G21G90\nG00Z2.000\nS12000M03\nX2Y17.125F170.0\nG1Z-0.08\nM09\nM30")
        self.assertEqual(out, ["G90", "G0 Z2.000 F1500", "M3 S12000", "G0 X2 Y17.125",
                               "G1 Z-0.08 F170", "M9", "M5"])
        self.assertEqual(path[-1], {"Z": -0.08, "X": 2.0, "Y": 17.125})

    def test_rapid_speed_does_not_leak_into_the_cut(self):
        out, _, _ = conv("G90\nG1 X1 F100\nG0 X2\nG1 X3")
        self.assertEqual(out[1:], ["G1 X1 F100", "G0 X2 F1500", "G1 X3 F100"])

    def test_speed_set_before_bare_m3(self):
        out, _, _ = conv("G90\nG00 S8000\nM3 (on)")
        self.assertEqual(out, ["G90", "M3 S8000", "M5"])

    def test_dwell_units(self):
        self.assertEqual(conv("G04 P1.0", dwell="s")[0], ["G4 P1000"])
        self.assertEqual(conv("G04 P1000", dwell="ms")[0], ["G4 P1000"])
        for unit, text in ((None, "G04 P1"), ("s", "G04 P3000")):
            with self.assertRaises(c.Refused):
                conv(text, dwell=unit)

    def test_stops_need_a_decision(self):
        with self.assertRaises(c.Refused):
            conv("M6")
        self.assertEqual(conv("M0", stops="PAUSE")[0], ["PAUSE"])
        out, _, notes = conv("M0", stops="drop")
        self.assertEqual((out, len(notes)), ([], 1))

    def test_tool_change_comes_first_and_stops_the_spindle(self):
        self.assertEqual(conv("T1 M6 S12000 M3", stops="PAUSE")[0], ["PAUSE", "M3 S12000", "M5"])
        self.assertEqual(conv("G90\nT2 M6 G0 X50", stops="PAUSE")[0], ["G90", "PAUSE", "G0 X50 F1500"])
        self.assertEqual(conv("S9 M3\nM6\nS8 M3", stops="PAUSE")[0], ["M3 S9", "M5", "PAUSE", "M3 S8", "M5"])
        self.assertEqual(conv("G90\nG0 X1 M0", stops="PAUSE")[0], ["G90", "G0 X1 F1500", "PAUSE"])

    def test_full_circle(self):
        out, path, _ = conv("G90\nG1 X1 Y0 F9\nG2 I5 J0")
        self.assertEqual(out[-1], "G2 I5 J0")
        self.assertTrue(c.same_path(path, out, KNOWN))

    def test_inches(self):
        out, path, _ = conv("G20 G90\nG1 X1 Y0.5 F10")
        self.assertEqual(out[1], "G1 X25.40000 Y12.70000 F254")
        self.assertAlmostEqual(path[0]["Y"], 12.7)

    def test_relative_moves(self):
        _, path, _ = conv("G90\nG0 X1\nG91\nG0 X2\nX3")
        self.assertEqual([p["X"] for p in path], [1, 3, 6])

    def test_refusals(self):
        for text in ("G81 X1 Y1 Z-1 R1 F50", "G28", "G43 H1", "#1=5", "G1 X[1+2] F9", "G91\nG2 X1 I1 F9",
                     "X5", "G90\nG1 X5", "G90\nG2 X1 Y1 R5 F9", "M3", "G90\nM30\nG0 X1", "G92 X0", "O100",
                     "G90\nG2 X1 Y1 I0 J0 F9", "G20 G21", "G90 G91", "G0 G1 X1", "S9 M3 M5", "G90\nG1 X1 I2 F9 G4",
                     "G53 G0 X1", "G90.1", "(open G0 X1", "G4 X2", "X1 X9",
                     "G90\nG1 X1 I1 F9", "G90\nG0 X1\nG80\nX2", "G4 P-1", "G90\nG2 X1 Y1 I1 F9",
                     "G90\nG0 X10 Y5\nG3 X5 Y10 I5 J5 F9"):
            with self.assertRaises(c.Refused, msg=text):
                conv(text)

    def test_output_passes_its_own_check(self):
        text = "%\nN10 G21 G90 G17\nN20 M03 S9000\nN30 G00 X1. Y.5\nG01 Z-.1 F60\nG02 X2 Y.5 I.5 J0\nG0 Z2 (up)\nM05\nM30\n%"
        out, path, _ = c.convert(text.splitlines())
        self.assertTrue(c.check(out, KNOWN, out=lambda *_: None))
        self.assertTrue(c.same_path(path, out, KNOWN))


class Files(unittest.TestCase):
    def test_config_reader_and_cli(self):
        with tempfile.TemporaryDirectory() as d:
            def put(name, text):
                with open(os.path.join(d, name), "w") as f:
                    f.write(text)

            put("printer.cfg", "[include tools/*.cfg]\n[gcode_arcs]\n")
            os.mkdir(os.path.join(d, "tools"))
            put("tools/a.cfg", "[gcode_macro M3]\ngcode:\n[gcode_macro my_stop]\ngcode:\n")
            known = c.read_known(os.path.join(d, "printer.cfg"))
            self.assertTrue({"M3", "MY_STOP", "G2"} <= known)
            put("in.nc", "G21 G90\nS100 M03\nG00 X1\nG01 Y1 F50\nM05\nM30\n")
            src, dst = os.path.join(d, "in.nc"), os.path.join(d, "out.gcode")
            self.assertEqual(c.main(["check", src]), 1)
            self.assertEqual(c.main(["convert", src, dst]), 0)
            self.assertEqual(c.main(["check", dst]), 0)
            self.assertEqual(c.main(["convert", src, dst, "--config", os.path.join(d, "printer.cfg")]), 1)
            put("stop.nc", "G90\nM0\nG0 X1\n")
            stop, cfg = os.path.join(d, "stop.nc"), os.path.join(d, "printer.cfg")
            self.assertEqual(c.main(["convert", stop, dst, "--config", cfg, "--stops", "MY_STOP"]), 0)
            with self.assertRaises(SystemExit):
                c.main(["convert", stop, dst, "--config", cfg, "--stops", "MY_TYPO"])
            put("bad.nc", "G90\nG81 X1 Z-1 R1 F10\n")
            self.assertEqual(c.main(["convert", os.path.join(d, "bad.nc"), dst]), 2)


if __name__ == "__main__":
    unittest.main()
