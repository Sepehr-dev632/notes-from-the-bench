# How much current does a 16-LED WS2813B ring really draw? (measured)

**TL;DR:** Full white at 100 % brightness drew **1.07 A** for 16 LEDs, about **67 mA per LED**, measured at a 4.7 V battery-side input before a 5 V boost. One pure colour drew about **18.6 mA per LED**. With gamma 2.2, brightness up to about 30 % costs almost nothing, and current climbs steeply above 80 %. Real UI colours and animations used a fraction of the worst case. Size the rail for full white, and cap brightness in firmware.

## Setup

- **LEDs:** 16 × WS2813B-V5 on a ring, fed by a boost converter (battery side → 5 V LED rail).
- **Supply:** bench supply set to 4.7 V at the battery input, standing in for the cell.
- **Meter:** the board's own fuel gauge (BQ27220) average-current reading. Error is about ±10 mA.
- **Ring-only current:** total minus 71 mA. The 71 mA is the board with the LED rail enabled and all LEDs set to black.
- **Firmware:** gamma 2.2 applied, plus a white-balance tint (FFB0F0) for the "real" colour cases.

**Important:** all numbers are **input-side** current at 4.7 V, so they include boost losses. The current on the 5 V rail itself is lower.

## Results: pure colours, brightness 100 %

| Colour | Ring (mA) | Per LED (mA) |
|---|---|---|
| White FFFFFF | 1,070 | 66.9 |
| Cyan / magenta / yellow (2 channels) | 632–652 | 39.5–40.8 |
| Red / green / blue (1 channel) | 296–301 | 18.5–18.8 |
| All black, rail on | 13 | 0.8 |

- **Channels add up:** red, green and blue are practically equal, and two channels draw about twice one channel.
- **Black is not free:** "off" LEDs still cost about 0.8 mA each through the boost. To get near zero, switch the rail off with a load switch.

## Results: white vs brightness (gamma 2.2)

| Brightness | 10 % | 30 % | 50 % | 70 % | 85 % | 100 % |
|---|---|---|---|---|---|---|
| Ring (mA) | 0 | 31 | 157 | 396 | 668 | 1,070 |

- **Gamma:** the curve follows gamma 2.2, not the slider. Dropping the cap from 100 % to 85 % saves about 38 %.

## Results: what the product actually shows

| Case (brightness 85 %, white-balance tint) | Ring (mA) |
|---|---|
| Tinted "white", all LEDs on | 483 |
| Solid UI colours (idle, thinking, error…) | 171–278 |
| Volume bar at 100 % | 482 |
| Animations, 12 s average ("speaking", "thinking", "listening") | 16–98 |

## Design rules we took from it

- **Rail sizing:** size the LED rail and its regulator for **full white at full brightness**. A firmware bug or a test mode will hit it.
  - For our next 20-LED ring: 1.07 A × 20/16 ≈ **1.34 A** at the 4.7 V input, about 6.3 W. On the 5 V rail that is about 1.15–1.3 A (*estimate*, assuming 90–100 % boost efficiency).
- **Wiring:** use rail and ground copper for that current. The far end of a long ring drops voltage and shifts colour.
- **Brightness cap:** cap brightness in firmware, and lower it further when the speaker is loud, so peak loads don't add up on a battery.
- **Power gate:** add a load switch for the ring, because "black" still costs current.
- **Measure, don't use the rule of thumb:** the usual "60 mA per LED at full white" was close here (67 mA at the input). But per-colour and real-UI numbers differ by 4–10×, and they decide battery life.

## References

- Worldsemi WS2813B-V5 datasheet (manufacturer site): <http://www.world-semi.com/>
- TI BQ27220 fuel gauge (current measurement): <https://www.ti.com/product/BQ27220>
- Adafruit NeoPixel Überguide, powering section: <https://learn.adafruit.com/adafruit-neopixel-uberguide/powering-neopixels>

*Measured on the first PCB of a battery-powered voice device, November 2026.*
