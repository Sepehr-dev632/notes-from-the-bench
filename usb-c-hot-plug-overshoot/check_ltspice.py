"""Compare hotplug.py with LTspice in batch mode. Needs LTspice and `pip install spicelib`.

    python check_ltspice.py "C:/path/to/LTspice.exe"
"""
import os
import subprocess
import sys
import tempfile

from spicelib import RawRead

from hotplug import X5R_0805, bias_curve, simulate


def cap(name, node, c, bias, esr):
    """Nonlinear capacitor as a charge table Q(V), the integral of C(V)."""
    left, step, q, points = bias_curve(bias), 0.25, 0.0, []
    for k in range(401):
        points.append(f"{k * step},{q:.6e}")
        q += c * (left(k * step) + left((k + 1) * step)) / 2 * step
    neg = f"{-1000 * c * left(0):.6e}"
    return [f"R{name} {node} x{name} {esr}", f"C{name} x{name} 0 Q=table(x,-1000,{neg},{','.join(points)})"]


def ltspice(exe, length, cin, bias, tvs, damper, damper_bias):
    r, ell = 0.11 * length + 0.05, 0.5e-6 * length + 3e-9
    net = ["* hot plug", "V1 s 0 PWL(0 0 1n 20)", f"R1 s m {r}", f"L1 m v {ell} Rser=0"]
    net += cap("in", "v", cin, bias, 5e-3)
    if damper:
        net += cap("d", "v", damper[1], damper_bias or bias, damper[0])
    if tvs:
        net += [f"B1 v 0 I=if(V(v)>{tvs[0]},(V(v)-{tvs[0]})/{tvs[1]},0)"]
    net += [".options reltol=1e-5 plotwinsize=0", ".tran 0 25u 0 1n", ".end"]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        path = os.path.join(folder, "h.net")
        with open(path, "w") as f:
            f.write("\n".join(net))
        subprocess.run([exe, "-b", path], timeout=300)
        return float(max(RawRead(path[:-4] + ".raw").get_trace("V(v)").get_wave()))


FLAT = ((0, 1.0),)
CASES = (("10 uF, ideal", 10e-6, FLAT, None, None, None),
         ("1.1 uF, ideal", 1.1e-6, FLAT, None, None, None),
         ("10 uF, real curve", 10e-6, X5R_0805, None, None, None),
         ("10 uF, real curve, TVS 24.4 V / 0.3 ohm", 10e-6, X5R_0805, (24.4, .3), None, None),
         ("1 uF + damper 0.5 ohm / 10 uF, both real curve", 1e-6, X5R_0805, None, (.5, 10e-6), None),
         ("1 uF + damper 0.5 ohm / 10 uF, stable damper", 1e-6, X5R_0805, None, (.5, 10e-6), FLAT))

if __name__ == "__main__":
    for name, cin, bias, tvs, damper, dbias in CASES:
        for length in (0.3, 1.0, 2.0):
            mine = simulate(length=length, cin=cin, bias=bias, tvs=tvs, damper=damper, damper_bias=dbias)["v"]
            spice = ltspice(sys.argv[1], length, cin, bias, tvs, damper, dbias)
            print(f"{length:4} m  {name:48} hotplug {mine:6.2f}  LTspice {spice:6.2f}  diff {mine - spice:+.2f} V")
