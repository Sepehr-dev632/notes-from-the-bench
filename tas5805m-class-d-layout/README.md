# TAS5805M class-D amp on a 2-layer board: layout and EMC checklist

**TL;DR:** The TAS5805M layout comes down to three things:
- **PVDD caps right at the pins.** TI treats a distant cap as a *reliability* issue: output ringing above the absolute-max can destroy the chip.
- **Inductor sized for your switching frequency.** Table 8-2 is given at 384 kHz; scale the inductance by 384 kHz / Fsw.
- **Heat through the PowerPAD land.** Use the datasheet's via grid with no thermal relief, into an unbroken bottom ground.

Everything below is from the datasheet (TI SLASEH5D, page numbers given) unless marked *ours* or *estimate*.

## Context

The case here is a mono PBTL amp fed straight from a 3S Li-ion pack (PVDD 9–12.6 V), driving a 4–8 Ω speaker, on a 2-layer board. We picked Hybrid modulation at Fsw = 576 kHz with a 10 µH + 0.68 µF LC filter per output.

## 1. Placement order (closest first)

1. **PVDD caps on each PVDD pin pair** (27/28 and 15/16): 0.1 µF 0402 nearest, then 22 µF (TI reference, Table 8-5, p85).
   - TI warns that caps placed farther than in the layout example cause output ringing above the absolute-max rating (§9.1.2, p89).
   - In TI's example (Fig 9-1, p91) the 0402 sits about **1 mm** from the pins (*our measurement of the figure*). Same layer, no via between the cap and the pin.
2. **Bootstrap caps**, 0.22 µF, BST to OUT on adjacent pins (Table 8-5): right at the pin toes, no vias.
3. **Small-signal decoupling:**
   - DVDD: 4.7 µF + 0.1 µF.
   - VR_DIG: 1 µF.
   - AVDD: 1 µF.
   - Nothing else may load AVDD or VR_DIG (p5).
4. **Output inductors** right after the PBTL merge points, then the 0.68 µF filter caps, then the speaker connector.
5. **Bulk cap** (> 22 µF, low ESR/ESL) on the PVDD feed near the chip (§8.1.3, p78).
6. **DC bias:** a 22 µF ceramic at 12.6 V keeps far less than its label. Size by effective value ([DC-bias note](../ceramic-cap-dc-bias/README.md)).

## 2. Inductor vs switching frequency

Table 8-2 (p78) gives the minimum L at **384 kHz**. For a higher Fsw, scale it: `L_min(Fsw) = L_min(384k) × 384 kHz / Fsw`.

| PVDD > 12 V | at 384 kHz | at 576 kHz | at 768 kHz |
|---|---|---|---|
| BD modulation | ≥ 10 µH | ≥ 6.7 µH | ≥ 5 µH |
| Hybrid / 1SPW | ≥ 15 µH | ≥ 10 µH | ≥ 7.5 µH |

- **Our choice:** 10 µH + 576 kHz meets every modulation mode at 12.6 V. Fsw is set in register 0x02 (p50).
- **Ripple** (10 µH, 12.6 V, D = 0.5, *estimate* with the simple buck formula): 0.82 App at 384 kHz, 0.55 at 576 kHz, 0.41 at 768 kHz.
- **Inductor peak** ≈ 2.8–3.0 A signal peak (4 Ω, full sine) + half the ripple, so about 3.3 A (*estimate*). Pick Isat with margin, and use a **shielded** part, as TI does (Tables 8-4/8-5).
- **Ferrite-only filter:** TI specifies it only for BTL at 6/8 Ω, PVDD < 14 V, BD at 384 kHz with spread spectrum (p81). For PBTL at 4 Ω, keep the LC filter.

## 3. PowerPAD thermal (HTSSOP-28)

- **Land (p101):** copper 3.4 × 9.7 mm; **24 vias Ø 0.2 mm, 3 columns × 8 rows on a 1.2 mm grid**.
- **Vias (p90, p101):**
  - solid connection, **no thermal relief**;
  - plugged, filled or tented if they sit under paste.
- **Stencil:** an aperture array covering 70–80 % of the pad (p91).
- **Ground pins:** tie PGND, AGND and DGND inward to the pad copper with short stubs. Ground pins are the best heat path (p90).
- **2-layer RθJA:** the datasheet gives none ("N/A", p7; 29.1 °C/W JEDEC 4-layer). *Our estimate:* 35–45 °C/W with ≥ 25 cm² of mostly unbroken bottom ground.
  - At 40 °C/W, full-sine 4 Ω at 12.6 V (~1.5–1.8 W in the IC, *estimate*) gives T_J ≈ 105–117 °C in a 45 °C box.
  - Music (~0.5 W) runs far cooler.
  - OTW is 135 °C (p9), and thermal foldback acts before shutdown.
- **Neighbours:** keep the IC away from the board edge, with copper on all four sides and no other heat sources next to it (p89).

## 4. Ground and routing (2-layer)

- **One ground:** PGND, AGND, DGND and the pad all go to the same GND (Fig 8-9, p84). No split under the amp.
- **Bottom layer:** solid GND under the IC, PVDD caps, output nodes and inductors. No traces under the amp block.
- **Pre-filter nodes** (the PBTL merges): the strongest emitters. Keep them small, short and on the top layer only.
- **Post-filter:** route OUT+ and OUT− as a tight parallel pair to the connector, and twist the speaker leads.
- **Separation:** keep I2S, mic clock/data, I2C and line-out away from the class-D nets. *Ours:* ≥ 5 mm from digital, ≥ 10 mm from analog/mic lines, and cross only at 90°.
- **Supply return:** route the PVDD return straight to the battery ground, not under the mics or the antenna.

## 5. EMC provisions

- **LC filter result:** TI measured ≥ 15 dB margin on conducted and radiated emissions with an LC filter (p83).
- **PVDD input filter:** TI's reference has a 4 A ferrite + 2.2 nF between PVDD and the amp (Fig 8-1, p79). TI notes that DC-supplied systems tested for conducted emissions need one (p81).
  - *Ours:* add a footprint for a ≥ 5 A ferrite (or a 0 Ω link) and 2.2 nF.
- **Speaker output:** add DNP footprints per output for a ferrite (≥ 3 A) and 1–2.2 nF to GND. 2.2 nF clearly improves 5–100 MHz (p81) but adds idle current.
- **Spread spectrum** (registers 0x6B/0x6C, p36): Table 7-4 defines ranges only for 384 kHz. Settings at 576 kHz are *unverified*; with an LC filter they are optional.

## References

- TI TAS5805M datasheet (SLASEH5D): <https://www.ti.com/product/TAS5805M>
- TI "AN-2162: Simple success with conducted EMI from DC-DC converters": <https://www.ti.com/lit/an/snva489c/snva489c.pdf>
- TI class-D LC filter design (SLOA119): <https://www.ti.com/lit/an/sloa119b/sloa119b.pdf>

*Written while laying out the amplifier block of a 3S battery-powered speaker, November 2026.*
