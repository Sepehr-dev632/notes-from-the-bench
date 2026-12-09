# A board-to-board header pinout that survives a 180° misplug

**TL;DR:** On a symmetric 2×N header, plugging the mating board in rotated by 180° connects pin **n** to pin **2N+1−n**. For a 2×7 header that is **n ↔ 15−n**. If each such pair carries the same *kind* of net (power with power, ground with ground, low-voltage signal with a harmless low-voltage signal), a reversed plug cannot short the supply. Nothing burns; the worst case is swapped signals.

## Context

A small daughter board (USB-C receptacle and audio jack) plugs onto a main board through a 2×7, 1.27 mm SMD header. The header has no key, and in a tight enclosure it can go in the wrong way round during assembly or repair.

## The mapping

Typical footprint numbering: odd pins in one row, even pins in the other, pin 1 and 2 in the first column.

```
column:   1   2   3   4   5   6   7
row A:    1   3   5   7   9  11  13
row B:    2   4   6   8  10  12  14
```

A 180° rotation maps column c → 8−c and swaps the rows:

| Pin | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|
| lands on | 14 | 13 | 12 | 11 | 10 | 9 | 8 |

- **General rule:** 2×N header → **n ↔ 2N+1−n**. Single-row 1×N → n ↔ N+1−n.
- **Opposite rows:** each pair (n, 2N+1−n) always sits in **opposite rows**. So a plan like "all power in one row, all signals in the other" cannot be made rotation-safe.
- **Check the footprint numbering first.** Some library parts number row A as 1…7 and row B as 8…14, which gives a different mapping. Open the footprint and read which pad is opposite which before you assign nets.

## Example pinout (rotation-safe)

| Pair | Pins | Nets | If reversed |
|---|---|---|---|
| Outer ends | 1↔14, 2↔13 | VBUS, VBUS | VBUS stays on VBUS |
| Next in | 3↔12, 4↔11 | GND, GND | GND stays on GND |
| | 5↔10 | GND, GND | GND stays on GND |
| | 6↔9 | AUDIO_L, AUDIO_R | Left and right swap: harmless |
| Centre | 7↔8 | AUDIO_GND, JACK_DETECT | Low-voltage swap: jack detect misreads, no damage |

- **Power at the ends:** VBUS sits on both end pairs, and the GND pairs shield it from the signals. Four VBUS pins also share the current.
- **Signals in the middle:** the audio pins sit between ground pins.
- **What to avoid:** never pair VBUS with GND, and never pair VBUS with a pin that only tolerates 3.3 V or 5 V (CC lines, GPIOs). If a signal can't take a swap, move it to a pair where its partner is the same net, or off the header.

## Also check

- **Mating mirror:** when one board faces the other (male on top, female on the bottom, or a right-angle socket), J1-n must actually reach J2-n. Print both footprints 1:1 on paper, fold, and check before ordering.
- **Keying still matters:** a shrouded or keyed connector, an off-centre screw or a silkscreen arrow prevents the misplug in the first place. The symmetric pinout is the second line of defence.
- **Current rating:** check the header's per-contact current rating against VBUS current ÷ number of VBUS pins.
- **Netlist:** after editing, compare the netlists of both boards pin by pin, so J1 and J2 really carry the same pin map.

## References

- KiCad Library Conventions (connector footprint pin numbering): <https://klc.kicad.org/>
- Your header's own datasheet: per-contact current rating and the mating part's pin-1 position. Check the exact part you buy.

*Found while splitting a USB-C/audio input module off a portable speaker's main board, December 2026.*
