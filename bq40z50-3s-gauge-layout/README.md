# BQ40Z50 3S gauge/protector on a 2-layer board: Kelvin sense and single-point ground

**TL;DR:** The BQ40Z50's accuracy depends almost entirely on two things:
- **Kelvin traces from the sense resistor.** Take them from the inner pad edges and run them as a tight pair to the filter.
- **One-point quiet ground.** The low-current ground (VSS) joins the pack's negative copper at one point, on the cell side of the sense resistor.

A copper pour in your EDA tool will quietly break both, because it joins every pad of the same net. Keep the high-current pack loop compact and on the far side from the IC.

Rules are from the datasheet (TI SLUSCS4C, BQ40Z50-R2, page numbers given) unless marked *ours*.

## Context

The case is a 3S Li-ion pack in a portable audio product: a 2 mΩ sense resistor, back-to-back high-side N-FETs, a 4 A fuse, and a pack current around 3 A with peaks to 4 A. TI's layout example is 4-layer; this is how we mapped it to 2 layers.

## 1. Two worlds: high-current path and low-level circuit

- **Separate areas.** Put the cells, fuse, protection FETs, sense resistor and pack terminals on one side or area of the board, and the IC with its filters on the other (Fig 11-1, p42).
- **Why:** surge and ESD currents in the pack path couple inductively into nearby signal traces (Fig 11-2, p42).
- **The loop:** PACK+ → FETs → fuse → BAT+ → cells → cell 1N → R_SENSE → PACK−. Make it one compact, wide loop, with the outgoing and return copper side by side (p31–32).
- **FETs:** side by side, with their common-drain pads merged into one solid copper island (Fig 11-5, p43).
- **Pack terminal caps:** on wide, short copper. A series pair of caps across PACK+/PACK− is TI's ESD mitigation (p33).

## 2. Kelvin sense on the shunt

- **Shunt choice:** TI supports 1–3 mΩ with TCR ≤ 50 ppm (p33). With 2 mΩ, a 4 A overcurrent threshold is 8 mV across SRP–SRN.
- **Routing:** take SRP/SRN from the **inner edges** of the shunt pads, and run them as a **tight parallel pair** to the filter (Fig 11-3, p43; text p42).
- **Filter:** 100 Ω in each line plus 0.1 µF across SRP–SRN (p33), right at the IC pins.
- **Shield:** a ground guard around the filter adds immunity (p42, Fig 11-4).

## 3. Single-point ground (the part people miss)

- **Where VSS goes:** the low-current ground (VSS pin + exposed pad) connects on the **SRP side** of the shunt, close to the bottom cell's 1N terminal (p33).
- **Why one point:** there is no separate sense input for the bottom of the stack. Any shared trace between VSS and 1N adds voltage error to the bottom cell reading (p32).
- **Top cell:** in 3S, sense the top cell with its own trace, taken directly at the cell terminal and not along the fuse copper (p32, Fig 9-4).
- **Cell filters:** each VC input gets 100 Ω + 0.1 µF (p3, p37), all as close to the IC as possible (p42).

## 4. The EDA pour trap (ours)

- **What breaks:** the SRN filter resistor sits on the system **GND** net and the SRP one on the cell-negative net. A pour on GND connects to that pad wherever it can, and so does a pour on the cell-negative net. The Kelvin pair is then just two more pour connections.
- **Fix:**
  - exclude those two pads from pours (no spokes) and draw dedicated traces from the shunt pad inner edges;
  - or use net-tie parts at the shunt, so the tool understands the Kelvin connection.
- **Quiet island:** make the VSS area under the IC and its filters an island joined to the high-current negative copper at **one point**, the inner edge of the shunt pad at the 1N side. The shunt is the only link between the system GND and the cell negative.

## 5. Mapping TI's 4-layer example to 2 layers (ours)

- **TI's version:** an inner layer carries a low-current ground plane **only under the low-level circuit**, never under the charge/discharge path (Figs 11-7 to 11-10, p44–45).
- **Our version:**
  - bottom layer under the IC and its filters = the quiet VSS island;
  - top layer = a VSS guard ring around the SRP/SRN filter;
  - no system GND and no PACK+ copper under that island on either layer.
- **Pack path:** copper doubled on top and bottom, with via stitching at each layer change (*ours*: ≥ 6 × 0.3 mm vias per 5 A transition).
- **Exposed pad** (1.4 × 1.4 mm): must be soldered (p52). Dissipation is tiny, so one tented via to the bottom VSS island is enough (*ours*).
- **SMBus:** a spark gap is only needed where SMBus leaves through a connector (p43–44). On-board SMBus to the MCU just needs to stay away from the pack path. The ground offset between the MCU and VSS is I × R_SENSE, at most 8 mV here.

## Checklist

- [ ] The high-current loop is compact, wide, and on the far side from the IC.
- [ ] SRP/SRN leave the shunt pads' inner edges as a parallel pair.
- [ ] VSS meets cell 1N at one point, on the SRP side.
- [ ] No pour connects the Kelvin pads.
- [ ] All filter parts sit at the IC pins.
- [ ] The top-cell sense is tapped at the cell terminal.
- [ ] The exposed pad is soldered and goes to the quiet island.

## References

- TI BQ40Z50-R2 datasheet (SLUSCS4C), §11 Layout: <https://www.ti.com/product/BQ40Z50-R2>
- TI BQ40Z50-R2 product folder (EVM user guide, technical reference): <https://www.ti.com/product/BQ40Z50-R2#tech-docs>

*Written while reviewing the battery section of a 3S portable speaker, December 2026.*
