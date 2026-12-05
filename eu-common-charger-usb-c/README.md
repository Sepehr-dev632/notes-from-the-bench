# EU common charger rules for a battery-powered speaker (status: December 2026)

**TL;DR:** A product with an internal rechargeable battery, charged by wire, whose main output is a loudspeaker is very likely an EU **"portable speaker"** under the Common Charger Directive. Since 28 Dec 2024 it then needs:
- **USB-C:** a receptacle that works at all times.
- **USB PD:** required if it charges above 5 V, 3 A or 15 W.
- **Unbundling:** it must also be sold without a charger, with a pictogram.

From **14 Dec 2028**, EU ecodesign rules also make most new external adapters USB-C/PD-only. So a barrel-jack-only design loses its adapters as well.

*Engineering notes, not legal advice. Sources are the EUR-Lex texts listed below, read in December 2026.*

## 1. What the law requires

Source: Directive (EU) 2022/2380, which amends the Radio Equipment Directive with Art. 3(4) and Annex Ia.

| Rule | Where | Meaning for the design |
|---|---|---|
| 13 product categories; **1.7 = portable speakers** | Annex Ia Part I pt 1 | Covered if it has a removable or embedded rechargeable battery (recital 14) |
| Applies from **28 Dec 2024** (laptops: 28 Apr 2026) | Art. 2 | Already in force |
| USB Type-C receptacle, "accessible and operational at all times" | Annex Ia pt 2.1 | Not behind a battery door; works with a dead or removed battery |
| Charges with any compliant C-to-C cable | Annex Ia pt 2.2 | Request ≤ 3 A, so no e-marked 5 A cable is needed |
| Above **5 V, 3 A or 15 W**: USB PD (EN IEC 62680-1-2) | Annex Ia pt 3.1 | A 3S pack charging at ~25 W needs PD |
| Other protocols must not limit PD | Annex Ia pt 3.2 | No proprietary fast-charge lock, no charger whitelisting |
| Sell with **and without** a charger, with a pictogram | Art. 3a, Annex Ia Part III | Plan two SKUs from day one |
| Charging-power label (min–max W, "USB PD") | Art. 10(8), Annex Ia Part IV | Set the numbers from measurements |

## 2. "Portable speaker" or not?

The Commission guidance C/2024/2997 answers most scope questions:

- **Portable (Q9):** devices that "can be carried before, during or after operation" are covered. Battery capacity is irrelevant, "even if it is for 1 hour only" (Q7).
- **Mains-powered (Q10):** equipment powered directly from AC mains is out. A no-battery smart speaker on a wall adapter is out for the same reason (Q4).
- **Category (Q11):** the *primary intended use* decides. A battery smart speaker or voice assistant is a grey zone, but its only output is a speaker. The safe reading is "in scope" (*our judgement*).
- **No exemptions:** B2B-only products get no exemption (Q13).
- **Battery charged outside:** a removable battery charged only in a separate charger is out (Q6). That changes the product, though.
- **No new category:** the Commission's 2026 scope report, COM(2026) 329, does not add a "voice assistant" category, so nothing clarifies this.

## 3. Things that are *not* required

- **Data over USB (Q30):** the directive "does not introduce any rules on the transfer of data". You may wire D+/D− or not.
- **Pin count (Q21):** the receptacle must be a full 12-, 16- or 24-pin Type-C. 6-pin power-only receptacles are not allowed, even without data.
- **Extra jacks (Q20):** a proprietary jack next to USB-C is allowed. But a charger shipped for it falls under the unbundling and pictogram rules (Q33), and a USB-C adapter dongle for a proprietary-only jack is not allowed (Q22).
- **Notified body:** none is needed for these points. The evidence goes in the technical file (Q49, Q50).

## 4. The 2028 adapter cliff (Regulation (EU) 2025/2052)

- **From 14 Dec 2028:** every AC-DC external power supply placed on the EU market must be an **"interoperable EPS"** (Annex II pt 3):
  - at least one USB-C/PD port;
  - full nameplate power at that port;
  - no hard-wired cable.
- **Audio exemption:** it exists, but only for audio equipment "which has no internal battery charging circuit" (Annex II 3(c)(9)(vii)). A battery speaker with its own charger IC does not qualify.
- **Spare-part adapters** for products placed on the market before that date can be sold until 14 Dec 2033 (Art. 9).
- **Consequence:** a 12 V barrel adapter for a new battery speaker will not be legal to place new on the EU market. The device has to accept USB PD anyway.

## 5. Hardware pattern that satisfies all of it

```
USB-C 16-pin ─ CC/D+/D− OVP+ESD ─ standalone PD sink (resistor-strapped, no firmware)
             ─ VBUS TVS + fuse ─ buck-boost charger (input-current limit follows the PD contract)
```

- **Dead battery:** a standalone sink with dead-battery Rd negotiates PD even when the MCU is dead or the pack is flat. That covers "operational at all times".
- **Current:** ask for ≤ 3 A (for example 5/9/15 V fixed PDOs). Standard Power Range fixed PDOs cover this; no EPR (> 100 W) is needed.
- **No other protocols:** keep any other fast-charge protocol in the charger off, for example HVDCP detection.
- **Testing:** pre-test the PD/Type-C behaviour at a lab and keep the report in the technical file.
- See also: [usb-c-pd-sink-checklist](../usb-c-pd-sink-checklist/README.md) for the sink circuit itself.

## 6. Watch list

- **Art. 47(3):** the Commission must report by **28 Dec 2026** on unbundling, possibly proposing *mandatory* unbundling.
- **COM(2026) 329** (30 Jun 2026): it names seven possible new categories (AR/VR headsets, drones, game controllers, smartwatches, fitness trackers, smart glasses, wristbands). None of them is a speaker or a voice assistant.

## References

- Directive (EU) 2022/2380 (Annex Ia): <https://eur-lex.europa.eu/eli/dir/2022/2380/oj>
- Commission Notice C/2024/2997, Q&A guidance: <https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=OJ:C_202402997>
- Delegated Regulation (EU) 2023/1717 (EN IEC 62680-1-2/-1-3:2022): <https://eur-lex.europa.eu/eli/reg_del/2023/1717/oj>
- Regulation (EU) 2025/2052, ecodesign for external power supplies: <https://eur-lex.europa.eu/eli/reg/2025/2052/oj>
- COM(2026) 329, report on wired-charging scope: <https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:52026DC0329>
- European Commission, common charger page: <https://single-market-economy.ec.europa.eu/sectors/electrical-and-electronic-engineering-industries-eei/radio-equipment-directive-red/one-common-charging-solution-all_en>

*Researched while choosing the charging input of a 3S battery-powered speaker, December 2026.*
