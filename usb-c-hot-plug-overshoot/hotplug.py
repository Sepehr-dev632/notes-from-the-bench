#!/usr/bin/env python3
"""hotplug - peak voltage when a live USB-C (or any DC) cable meets a ceramic input capacitor.

One loop with lumped parts, integrated with RK4. Standard library only. MIT license.

    Vsrc -- contact -- R cable -- L cable --+--------+----------+--- what your IC sees
                                            |        |          |
                                           TVS    ESR+C(V)   Rd+Cd(V)  <- optional damper
    0 --------------------------------------+--------+----------+

* R and L of the cable scale with its length; contacts, fuse and source are a fixed R.
* C(V) follows --bias, a list "volts:fraction left" read from the DC-bias curve of the
  capacitor. Values between the points are interpolated; above the last point it is kept.
* The TVS is a straight line: no current below VBR, then (V - VBR) / Rdyn.

    python hotplug.py                                       # bare 10 uF X5R 0805, real curve
    python hotplug.py --bias 0:1                            # ideal capacitor: the textbook answer
    python hotplug.py --cin 1.1u --bias 0:1                 # "just use the derated value"
    python hotplug.py --cin 1u --damper 0.5,10u
    python hotplug.py --tvs 24.4,0.3
"""
import argparse
import bisect
import math

MULT = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "m": 1e-3, "k": 1e3}
# Murata GRM21BR61E106KA73 (10 uF, 25 V, X5R, 0805), read by eye from the data sheet curve.
X5R_0805 = ((0, 1.0), (5, 0.52), (10, 0.24), (15, 0.15), (20, 0.11), (25, 0.09))


def bias_curve(points):
    """Return f(V) = fraction of the nominal capacitance left."""
    volts, left = zip(*sorted(points))

    def fraction(v):
        v = abs(v)
        if v <= volts[0]:
            return left[0]
        if v >= volts[-1]:
            return left[-1]
        k = bisect.bisect_right(volts, v)
        t = (v - volts[k - 1]) / (volts[k] - volts[k - 1])
        return left[k - 1] + t * (left[k] - left[k - 1])
    return fraction


def simulate(vsrc=20.0, length=1.0, r_per_m=0.11, l_per_m=0.5e-6, r_fixed=0.05, l_fixed=3e-9,
             cin=10e-6, esr=5e-3, bias=X5R_0805, tvs=None, damper=None, damper_bias=None,
             t_end=None, dt=None):
    """Integrate the loop. tvs = (VBR, Rdyn) or None, damper = (Rd, Cd) or None."""
    r = r_per_m * length + r_fixed
    ell = l_per_m * length + l_fixed
    c_left = bias_curve(bias)
    d_left = bias_curve(damper_bias or bias)
    rd, cd = damper if damper else (None, 0.0)
    vbr, rdyn = tvs if tvs else (math.inf, 1.0)
    if t_end is None:                       # about 1.5 periods of the slowest ringing
        t_end = 3 * math.pi * math.sqrt(ell * (cin + cd))
    if dt is None:                          # well below ESR * C at high voltage
        dt = min(2e-9, 0.5 * esr * cin * min(left for _, left in bias))

    def node(i, vc, vd):
        g, s = 1.0 / esr, vc / esr
        if rd:
            g += 1.0 / rd
            s += vd / rd
        v = (i + s) / g
        return v if v <= vbr else (i + s + vbr / rdyn) / (g + 1.0 / rdyn)

    def slope(i, vc, vd):
        v = node(i, vc, vd)
        return ((vsrc - i * r - v) / ell,
                (v - vc) / esr / (cin * c_left(vc)),
                (v - vd) / rd / (cd * d_left(vd)) if rd else 0.0)

    state = (0.0, 0.0, 0.0)
    out = {"v": 0.0, "i": 0.0, "i_tvs": 0.0, "t_peak": 0.0, "e_rd": 0.0, "wave": []}
    steps = int(t_end / dt)
    every = max(1, steps // 1500)
    for k in range(steps):
        i, vc, vd = state
        v = node(i, vc, vd)
        if v > out["v"]:
            out["v"], out["t_peak"] = v, k * dt
        out["i"] = max(out["i"], i)
        out["i_tvs"] = max(out["i_tvs"], (v - vbr) / rdyn)
        if rd:
            out["e_rd"] += (v - vd) ** 2 / rd * dt
        if k % every == 0:
            out["wave"].append((k * dt, v, i))
        a = slope(*state)
        b = slope(*(s + dt / 2 * x for s, x in zip(state, a)))
        c = slope(*(s + dt / 2 * x for s, x in zip(state, b)))
        d = slope(*(s + dt * x for s, x in zip(state, c)))
        state = tuple(s + dt / 6 * (w + 2 * x + 2 * y + z) for s, w, x, y, z in zip(state, a, b, c, d))
    return out


def rlc_peak(vsrc, r, ell, c):
    """Textbook series RLC step response with a constant C. Returns (peak, damping ratio)."""
    zeta = r / 2.0 * math.sqrt(c / ell)
    if zeta >= 1.0:
        return vsrc, zeta
    return vsrc * (1.0 + math.exp(-math.pi * zeta / math.sqrt(1.0 - zeta * zeta))), zeta


def worst_length(r_per_m, l_per_m, r_fixed, l_fixed):
    """Cable length with the least damping (constant C): where d(zeta)/d(length) = 0."""
    return max(0.0, r_fixed / r_per_m - 2.0 * l_fixed / l_per_m)


def number(text):
    text = text.strip()
    return float(text[:-1]) * MULT[text[-1]] if text[-1] in MULT else float(text)


def pair(text):
    first, second = text.split(",")
    return number(first), number(second)


def curve(text):
    return tuple(tuple(float(x) for x in point.split(":")) for point in text.split(","))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--vsrc", type=float, default=20.0)
    p.add_argument("--lengths", default="0.1,0.3,0.5,1,2,4", help="cable lengths in metres")
    p.add_argument("--r-per-m", type=number, default=0.11, help="loop resistance per metre (0.11)")
    p.add_argument("--l-per-m", type=number, default=0.5e-6, help="loop inductance per metre (0.5u)")
    p.add_argument("--r-fixed", type=number, default=0.05, help="contacts + fuse + source (0.05)")
    p.add_argument("--l-fixed", type=number, default=3e-9)
    p.add_argument("--cin", type=number, default=10e-6, help="nominal input capacitance (10u)")
    p.add_argument("--esr", type=number, default=5e-3)
    p.add_argument("--bias", type=curve, default=X5R_0805, help="'V:fraction,...'; default 10u 25V X5R 0805")
    p.add_argument("--tvs", type=pair, help="VBR,Rdyn")
    p.add_argument("--damper", type=pair, help="Rd,Cd")
    p.add_argument("--damper-bias", type=curve, help="curve of Cd (default: the same as --bias)")
    p.add_argument("--limit", type=float, default=28.0, help="absolute maximum of the part you protect")
    a = p.parse_args()
    print(f"least damping (constant C) at {worst_length(a.r_per_m, a.l_per_m, a.r_fixed + a.esr, a.l_fixed):.2f} m")
    print(f"{'cable m':>8}{'peak V':>8}{'I peak A':>10}{'I TVS A':>9}   limit {a.limit:g} V")
    for length in (float(x) for x in a.lengths.split(",")):
        o = simulate(a.vsrc, length, a.r_per_m, a.l_per_m, a.r_fixed, a.l_fixed, a.cin, a.esr,
                     a.bias, a.tvs, a.damper, a.damper_bias)
        print(f"{length:8.2f}{o['v']:8.1f}{o['i']:10.1f}{max(0.0, o['i_tvs']):9.1f}   "
              f"{'OVER' if o['v'] > a.limit else 'ok'}")


if __name__ == "__main__":
    main()
