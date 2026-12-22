"""Draws overshoot.png with hotplug.py. Needs matplotlib."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from hotplug import simulate

FLAT = ((0, 1.0),)
CASES = (("10 µF, real DC-bias curve", dict(), "#c0392b"),
         ("1.1 µF constant (its value at 20 V)", dict(cin=1.1e-6, bias=FLAT), "#d68910"),
         ("10 µF constant (as printed)", dict(bias=FLAT), "#2471a3"),
         ("1 µF real + 0.5 Ω in series with 10 µF stable",
          dict(cin=1e-6, damper=(0.5, 10e-6), damper_bias=FLAT), "#1e8449"))
fig, ax = plt.subplots(figsize=(8, 4.4))
for name, options, color in CASES:
    wave = simulate(length=1.0, t_end=20e-6, **options)["wave"]
    ax.plot([1e6 * w[0] for w in wave], [w[1] for w in wave], color=color, lw=1.8, label=name)
ax.axhline(20, color="gray", lw=0.8, ls="--")
ax.set(xlabel="time after contact, µs", ylabel="voltage at the input capacitor, V", xlim=(0, 20), ylim=(0, 55),
       title="20 V supply, 1 m cable, no load (simulated, not measured)")
ax.grid(alpha=0.25)
ax.legend(frameon=False, loc="upper right", fontsize=9)
fig.tight_layout()
fig.savefig("overshoot.png", dpi=110)
