# Ceramic capacitors lose most of their value under DC voltage

**TL;DR:** A "10 µF" X5R/X7R MLCC can drop to about **5 µF at 5 V and 1 µF at 20 V**. Datasheet minimums for decoupling and bulk are *effective* values. Choose parts by voltage rating, package size and the maker's DC-bias curve, not by the printed value alone.

## Why it happens

Class 2 dielectrics (X5R, X7R, Y5V) are built on barium titanate. A DC field locks part of the dielectric's polarisation, so the permittivity falls as voltage rises. The smaller the case and the thinner the layers, the stronger the effect.

- **Temperature code:** X5R, X7R and X6S describe **temperature** stability only. They tell you **nothing** about DC bias.
- **Y5V / Z5U:** avoid them for anything that matters. They lose capacitance with both temperature and voltage.
- **C0G / NP0:** no DC-bias loss, but only small values exist (pF to tens of nF). Use them for timing, filters and USB-C CC lines.

## One real curve

Murata GRM21BR61E106KA73: 10 µF, 25 V, X5R, 0805. Read by eye from the DC-bias chart in the maker's data sheet ([PDF](https://datasheet.octopart.com/GRM21BR61E106KA73L-Murata-datasheet-10030887.pdf), April 2010), so take each value as a few percent points wide:

| DC voltage | 0 V | 5 V | 10 V | 15 V | 20 V | 25 V |
|---|---|---|---|---|---|---|
| Change | 0 % | −48 % | −76 % | −85 % | −89 % | −91 % |
| Capacitance left | 10 µF | 5.2 µF | 2.4 µF | 1.5 µF | 1.1 µF | 0.9 µF |

- **Half is gone at 5 V,** one fifth of the rated voltage.
- **This is one part, not a rule.** Other series, case sizes and makers differ, in both directions. We have no curve that we checked for a 1206 or a 10 V part, so we give no numbers for them.

> **Corrected on 22 December 2026.** The first version had a table without a source for each value. It gave 60 to 70 % at 5 V and 25 to 30 % at 20 V for this kind of part, which is too optimistic compared with the curve above.

## Practical rules

1. **Look up the curve.** Murata SimSurfing, TDK SEAT and Samsung's tool all plot capacitance against DC bias. Use the exact part number.
2. **Pick the rating with margin.** For 12–20 V rails we use 25 V parts at minimum, and 50 V for anything that can spike, such as bootstrap caps or the input of a 20 V USB PD path.
3. **Go up a case size** when the effective value is short (0805 → 1206). It often beats adding parts.
4. **Count the effective value against the datasheet minimum.** If a regulator wants "≥ 20 µF output", 3 × 10 µF of the part above give about 15.6 µF at 5 V. That is too little, although the label says 30 µF.
5. **Check upper limits as well.** Some specs, like USB-C VBUS at 1–10 µF and PD bulk at ≤ 100 µF, cap the total. Here the *nominal* sum matters for inrush, so check both numbers.
6. **Order by value + rating + dielectric**, never by value alone. A "10 µF" swapped for a 6.3 V part at purchase time is a classic failure.

## BOM tip

Merge values on purpose. One "10 µF 25 V X5R 0805" line can serve decoupling, LDO and VBUS jobs across the whole board. Fewer lines mean less cost and fewer assembly mistakes, especially when each reel line costs extra.

## References

- Murata, "DC bias characteristics of ceramic capacitors": <https://www.murata.com/en-global/support/faqs/capacitor/ceramiccapacitor/char/0005>
- TDK product center (SEAT DC-bias curves): <https://product.tdk.com/en/search/capacitor/ceramic/mlcc/>
- Maxim/ADI, "Temp and voltage variation of ceramic caps" (Tutorial 5527): <https://www.analog.com/en/resources/technical-articles/temperature-and-voltage-variation-of-ceramic-capacitors.html>

*Written while choosing capacitors for a 20 V USB-C PD input, December 2026.*
