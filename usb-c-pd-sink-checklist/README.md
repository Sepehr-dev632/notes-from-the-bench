# Replacing a barrel jack with USB-C PD: a sink-controller design checklist

**TL;DR:** A standalone PD sink like TI's TPS25730 makes "USB-C instead of a DC jack" almost firmware-free. Most mistakes happen *around* the chip, not in it:
- the bulk capacitance on the output is missing or too large
- the TVS doesn't fit the absolute-maximum rating
- the ESD part on the CC lines is rated 5 V
- the thermal pads are wrong

Everything here was checked line by line against the datasheet (TI SLVSGP9) for a 5–20 V, 3 A sink feeding a buck-boost charger.

## The parts of the chain

```
USB-C receptacle ─ TVS ─ fuse ─ [VBUS_IN] TPS25730D [PPHV] ─ charger (e.g. BQ25792)
        CC1/CC2 ─ ESD ──────────────── CC1/CC2 (+330 pF each)
```

## Configuration by resistors (no firmware)

| Pin | What it sets | Example |
|---|---|---|
| ADCIN1 | Minimum voltage | GND = 5 V (accept any charger) |
| ADCIN2 | Maximum voltage, I²C address, dead-battery mode | tie to LDO_3V3 = 20 V, 0x20, AlwaysEnableSink |
| ADCIN3 + ADCIN4 | Operating and maximum current | ADCIN3 = GND, ADCIN4 = 100k/4.7k divider = 0 A / 3 A |

- **Divider reference:** reference the dividers to the chip's own **LDO_3V3**, not the system 3.3 V. With a dead battery, LDO_3V3 is the only rail that exists.
- **FAULT_IN pull-up:** same reason, pull it up to LDO_3V3.

## Capacitors: the numbers that matter

| Node | Datasheet range | Note |
|---|---|---|
| CC1, CC2 | 200–480 pF **total** | 330 pF C0G 50 V, plus the ESD part's own capacitance |
| VBUS | 1–10 µF | USB limit before a contract; 25 V rating |
| PPHV (output) | 47–100 µF | Count everything downstream (charger input caps too); stay ≤ 100 µF (USB PD cSnkBulkPd) |
| LDO_3V3 / LDO_1V5 / VIN_3V3 | 5–25 / 4.5–12 / 5–10 µF | Use 10 µF X5R parts with K tolerance |

**Common mistake 1:** leaving PPHV with no capacitor of its own. Add 2 × 10 µF + 100 nF right at the pins.
**Common mistake 2:** adding a "safe" 47 µF on top of the charger's input caps. That can push the total past 100 µF.

**DC bias:** a 10 µF 0805 rated 25 V keeps only about 25–40 % of its value at 20 V. Size the caps for the *effective* value, and buy them by voltage rating, not by value alone. ([See the DC-bias note.](../ceramic-cap-dc-bias/README.md))

## Protection

- **VBUS TVS:** the datasheet asks for a breakdown between the recommended max (22 V) and the absolute max (28 V). TI's **TVS2200** clamps flat at 28.4 V even at 40 A. A generic SMBJ22A has a breakdown of 24.4–26.9 V, which is fine for ESD and hot-plug spikes, but under a heavy surge it clamps around 35 V.
- **Schottky to GND on VBUS_IN:** recommended by the datasheet (§8.5) against negative transients during hot-plug.
- **CC ESD:** must survive a CC-to-VBUS short at 20 V. Use a **≥ 22–24 V** part (for example a 24 V CAN-bus ESD diode, about 3–30 pF). **Never a 5 V ESD diode.**
- **No external Rd.** The 5.1 kΩ pull-downs are inside the chip, so do not add your own.

## Layout essentials (2-layer)

- **Two thermal pads under the chip:** pad 39 = GND, pad 40 = DRAIN. Check that your footprint really has **two separate pads**. If it merges them, DRAIN is shorted to GND.
- **DRAIN pad:** goes to a **floating copper island** (≥ 2 × 3 mm) for heat only. Never connect it to GND or anything else.
- **CC caps:** within 1 mm of the pins, with no via between pin and cap.
- **Power copper:** VBUS_IN and PPHV as solid pours (no thermal spokes), at least 1.4 mm wide for 3 A.
- **Neighbour:** put the chip next to the charger, so the PPHV path is about 10 mm or less.

## Bring-up tests

1. **Dead-battery boot:** no battery, MCU held in reset, 60 W PD charger. PPHV should come up at 5 V, then 20 V after the contract.
2. **Charger matrix:** 20 W, 45 W, 65 W and multi-port chargers. Watch which voltage each one negotiates.
3. **Thermal:** chip temperature at 20 V / 3 A with the rest of the system loaded.

## References

- TI TPS25730 datasheet (SLVSGP9): <https://www.ti.com/product/TPS25730>
- TI TVS2200: <https://www.ti.com/product/TVS2200>
- USB Power Delivery specification (cSnkBulkPd): <https://www.usb.org/document-library/usb-power-delivery>

*From a datasheet review done in December 2026 for a battery-powered speaker.*
