# Ceramic capacitors lose most of their value under DC voltage

**TL;DR:** A "10 µF" X5R/X7R MLCC can drop to **2–4 µF** at its working voltage. Datasheet minimums for decoupling and bulk are *effective* values. Choose parts by voltage rating, package size and the maker's DC-bias curve, not by the printed value alone.

## Why it happens

Class 2 dielectrics (X5R, X7R, Y5V) are built on barium titanate. A DC field locks part of the dielectric's polarisation, so the permittivity falls as voltage rises. The smaller the case and the thinner the layers, the stronger the effect.

- **Temperature code:** X5R, X7R and X6S describe **temperature** stability only. They tell you **nothing** about DC bias.
- **Y5V / Z5U:** avoid them for anything that matters. They lose capacitance with both temperature and voltage.
- **C0G / NP0:** no DC-bias loss, but only small values exist (pF to tens of nF). Use them for timing, filters and USB-C CC lines.

## Rough numbers (typical, check the real curve)

| Part | At 5 V | At 12 V | At 20 V |
|---|---|---|---|
| 10 µF 0805 X5R 25 V | ~60–70 % | ~40 % | ~25–30 % |
| 10 µF 1206 X7R 25 V | ~80 % | ~60 % | ~45 % |
| 10 µF 0805 X5R 10 V | ~50 % | do not use | do not use |

*Indicative values from manufacturer DC-bias curves; they differ between vendors and series.*

## Practical rules

1. **Look up the curve.** Murata SimSurfing, TDK SEAT and Samsung's tool all plot capacitance against DC bias. Use the exact part number.
2. **Pick the rating with margin.** For 12–20 V rails we use 25 V parts at minimum, and 50 V for anything that can spike, such as bootstrap caps or the input of a 20 V USB PD path.
3. **Go up a case size** when the effective value is short (0805 → 1206). It often beats adding parts.
4. **Count the effective value against the datasheet minimum.** If a regulator wants "≥ 20 µF output", 3 × 10 µF 0805 at 5 V gives about 18–21 µF. That is borderline.
5. **Check upper limits as well.** Some specs, like USB-C VBUS at 1–10 µF and PD bulk at ≤ 100 µF, cap the total. Here the *nominal* sum matters for inrush, so check both numbers.
6. **Order by value + rating + dielectric**, never by value alone. A "10 µF" swapped for a 6.3 V part at purchase time is a classic failure.

## BOM tip

Merge values on purpose. One "10 µF 25 V X5R 0805" line can serve decoupling, LDO and VBUS jobs across the whole board. Fewer lines mean less cost and fewer assembly mistakes, especially when each reel line costs extra.

## References

- Murata, "DC bias characteristics of ceramic capacitors": <https://www.murata.com/en-global/support/faqs/capacitor/ceramiccapacitor/char/0005>
- TDK product center (SEAT DC-bias curves): <https://product.tdk.com/en/search/capacitor/ceramic/mlcc/>
- Maxim/ADI, "Temp and voltage variation of ceramic caps" (Tutorial 5527): <https://www.analog.com/en/resources/technical-articles/temperature-and-voltage-variation-of-ceramic-capacitors.html>

*Written while choosing capacitors for a 20 V USB-C PD input, December 2026.*
