# Hot-plugging 20 V into a ceramic capacitor: the peak is not "twice the input"

**TL;DR:** Plug a live 20 V cable into a board whose input is one 10 µF X5R capacitor, and the usual rule says "up to 2 × Vin, 40 V". In our simulation it is about **50 V**. The capacitor loses most of its value while the voltage rises, so the energy in the cable goes into less and less capacitance. A 1 µF capacitor plus **0.5 Ω in series with 10 µF** brings the same case down to about 20 V.

> **Everything here is simulated, not measured.** We have not put an oscilloscope on it yet. The model agrees with LTspice, but that only shows that the equations are solved correctly, not that your cable behaves like the model.

![Four simulated waveforms: 49 V, 34 V, 26 V and 20 V peak](overshoot.png)

## When does this happen with USB-C?

A correct USB-C to USB-C source keeps VBUS off until it detects a sink, starts at 5 V and goes higher only after negotiation. You do not plug a live 20 V contact then. The cases to worry about:

- **USB-A to USB-C cables:** VBUS is live at 5 V before the plug is in.
- **Supplies that always output their voltage:** some "USB-C" bricks, barrel-jack supplies with an adapter, bench supplies.
- **A fast unplug and replug,** before the source has switched off and discharged VBUS.

So 20 V is the worst case, not every plug-in. The same physics applies to any DC input.

## Why the usual estimate is too low

Cable inductance and input capacitance form a series resonant circuit. With a constant capacitor and little resistance the voltage swings to at most 2 × Vin. An X5R capacitor is not constant. For one common 10 µF, 25 V, 0805 part we read this curve from the maker's data sheet by eye:

| DC voltage | 0 | 5 V | 10 V | 15 V | 20 V | 25 V |
|---|---|---|---|---|---|---|
| Capacitance left | 100 % | 52 % | 24 % | 15 % | 11 % | 9 % |

Peak voltage at the capacitor for a 20 V supply:

| Input capacitor in the model | 0.1 m | 0.3 m | 0.5 m | 1 m | 2 m | 4 m |
|---|---|---|---|---|---|---|
| 10 µF constant (as printed) | 24.1 | 26.1 | 26.3 | 25.8 | 24.4 | 22.5 |
| 1.1 µF constant (its value at 20 V) | 32.4 | 33.8 | 33.9 | 33.6 | 32.7 | 31.1 |
| **10 µF with the real curve** | 46.1 | 49.9 | **50.3** | 49.4 | 46.8 | 42.6 |
| 22 µF with the same curve | 38.8 | 43.4 | 43.9 | 42.8 | 39.7 | 34.8 |
| 1 µF with the same curve | 59.5 | 61.1 | 61.3 | 60.9 | 59.8 | 58.0 |

- **Using the derated value is not enough.** It gives 34 V instead of 50 V. While the capacitor is still at low voltage it is large and lets the current build up; then it shrinks, and that current has nowhere to go.
- **The worst cable is not the longest one.** Length adds inductance and resistance. With a constant capacitor the damping is lowest near `R_fixed / R_per_metre − 2 × L_fixed / L_per_metre`, here 0.5 m.
- **Lower voltages are not safe by themselves.** The same bare 10 µF with 0.5 m of cable peaks at 8.0 V from 5 V, 19.1 V from 9 V, 29.0 V from 12 V and 37.7 V from 15 V. A buck converter with 19 V absolute maximum is already at its limit on a 9 V supply.

## What helps

Peak voltage, 20 V supply. "Stable" means a damper capacitor that keeps its value under voltage, for example a polymer or electrolytic type.

| Input network | 0.1 m | 0.3 m | 0.5 m | 1 m | 2 m | 4 m |
|---|---|---|---|---|---|---|
| 10 µF X5R alone | 46.1 | 49.9 | 50.3 | 49.4 | 46.8 | 42.6 |
| 10 µF X5R + TVS (24.4 V breakdown, 0.5 Ω) | 40.3 | 40.1 | 38.7 | 36.1 | 33.1 | 30.2 |
| 1 µF X5R + 0.5 Ω / 10 µF **X5R** | 25.8 | 21.3 | 22.6 | 25.4 | 28.3 | 29.6 |
| 1 µF X5R + 0.5 Ω / 22 µF **X5R** | 25.6 | 20.1 | 20.4 | 21.3 | 22.3 | 22.9 |
| 1 µF X5R + 0.5 Ω / 10 µF **stable** | 25.8 | 19.8 | 19.9 | 19.9 | 20.0 | 20.0 |
| 1 µF X5R + 2 Ω / 10 µF stable | 45.0 | 39.4 | 35.8 | 30.3 | 24.6 | 19.4 |
| 10 µF X5R + 0.5 Ω / 10 µF stable | 32.6 | 29.8 | 27.2 | 23.1 | 20.0 | 20.0 |

(Values just below 20 V mean that there is no overshoot in the simulated time.)

1. **A TVS alone does not hold 28 V here.** It starts to conduct at 24 V, but tens of amperes through its resistance add 6 to 16 V. Keep it for surge and ESD.
2. **Move the capacitance behind a resistor.** A small capacitor directly at the pins and a larger one in series with about 0.5 Ω is the only kind of network in the table that gets near 20 V. The resistor carries only ripple current, not the load current.
3. **The size of the resistor matters.** With 2 Ω the damper is too weak for the small cable impedance: 39 V at 0.3 m.
4. **The damper capacitor also suffers from DC bias.** An X5R damper needs about twice the printed value, or use a stable type. A bulk electrolytic with a few hundred milliohms of ESR can be capacitor and resistor in one part. Check its ESR when cold.
5. **Do not leave a big ceramic next to the damper.** In the last row the undamped 10 µF still rings to 30 V.

In the 1 m case the 0.5 Ω resistor takes about 1.6 mJ in one plug-in, and the peak cable current is 27 A. Check the pulse rating of the resistor. For a USB port also check the total: the specification limits the capacitance that a sink may put on VBUS at attach (1 to 10 µF for USB-C). More has to sit behind a load switch, and 1 + 10 µF is already over the limit. A damper on the connector side has to be smaller, for example 0.5 Ω / 4.7 µF stable: 20.0 to 21.0 V from 0.3 to 4 m.

## Try your own numbers

```
python hotplug.py                                             # bare 10 uF X5R
python hotplug.py --cin 1u --damper 0.5,10u --damper-bias 0:1  # stable damper
python hotplug.py --vsrc 9 --limit 19 --bias 0:1,5:0.52,10:0.24,15:0.15,20:0.11,25:0.09
```

[`hotplug.py`](hotplug.py) needs only Python. Take `--bias` from the curve of your exact part. [`plot.py`](plot.py) draws the figure, [`test_hotplug.py`](test_hotplug.py) holds four tests.

## How far to trust it

**Solver:** [`check_ltspice.py`](check_ltspice.py) runs six networks at 0.3, 1 and 2 m in LTspice. In 15 of 18 cases both agree within 0.01 V, for example 49.36 V for the bare 10 µF at 1 m. The three cases with a stable damper differ by 0.02 to 0.21 V. With a constant capacitor both also match the textbook formula.

**Cable values are assumptions:** 0.11 Ω/m and 0.5 µH/m for the loop, 50 mΩ for contacts, fuse and source. Changing them moves the result like this (0.3 to 2 m):

| Cable | 10 µF X5R alone | 1 µF + 0.5 Ω / 10 µF stable |
|---|---|---|
| 0.07 Ω/m, 0.4 µH/m | 50.3 to 51.7 V | 19.9 to 21.0 V |
| 0.07 Ω/m, 0.75 µH/m | 54.3 to 55.4 V | 19.9 to 21.0 V |
| 0.2 Ω/m, 0.4 µH/m | 35.3 to 43.7 V | 19.6 to 19.7 V |
| 0.2 Ω/m, 0.75 µH/m | 41.5 to 48.8 V | 19.8 to 19.9 V |

**Not in the model:**

- Contact bounce, skin effect, distributed cable capacitance, and the output impedance or current limit of the source. It is an ideal 20 V. Most real ones are softer.
- The load current, and avalanche or clamping inside your IC. A real board may never reach 50 V because something breaks down first. That is the damage we want to avoid.
- The curve is a slow small-signal DC-bias curve, applied to a microsecond event. Above 25 V we keep the last value.
- At 0.1 m the damped networks still reach 26 V. Very short leads need their own look.

**Before you rely on it:** plug the real cable into the real board with a scope probe on a short ground spring, at 5 V first, then higher.

## References

- Murata data sheet, 10 µF 25 V X5R 0805, DC-bias chart: <https://datasheet.octopart.com/GRM21BR61E106KA73L-Murata-datasheet-10030887.pdf>
- Texas Instruments SLUAAL8, on input spikes from adapter hot-plug, RC snubber and TVS: <https://www.ti.com/lit/pdf/sluaal8>
- [Ceramic capacitors lose most of their value under DC voltage](../ceramic-cap-dc-bias/), our note on the DC-bias effect. Its table is only indicative; the part used here loses more.

*Found while designing a 20 V input, December 2026. We will add a measurement when we have one.*
