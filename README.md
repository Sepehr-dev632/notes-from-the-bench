# Notes from the bench

Practical notes from building real hardware: ESP32 firmware, PCB design, power electronics and tooling.
Each folder is one topic, written after we actually hit the problem on the bench, with the fix and the sources.

| Topic | What you'll find |
|---|---|
| [esp32-s3-serial-port-gotchas](esp32-s3-serial-port-gotchas/) | Which USB port carries `Serial`, the silent-port-after-reset fix, DTR/RTS traps |
| [esp32-s3-internal-sram-budget](esp32-s3-internal-sram-budget/) | Measured: a wake-word engine takes 109 KB of internal RAM, Wi-Fi 49 KB. How to measure it, what moves to PSRAM, and why a PSRAM stack must never write flash |
| [esp32-production-security](esp32-production-security/) | The release checklist: backup, Secure Boot v2, flash encryption, debug lock, verification |
| [ceramic-cap-dc-bias](ceramic-cap-dc-bias/) | Why a "10 µF" MLCC can be 1 µF at 20 V, and how to choose parts |
| [usb-c-pd-sink-checklist](usb-c-pd-sink-checklist/) | Replacing a barrel jack with a TPS25730 USB-C PD sink: config, caps, protection, layout |
| [klipper-macro-gotchas](klipper-macro-gotchas/) | Why `MODE_3DPRINT` never runs, and why `SET_KINEMATIC_POSITION Z=0` homes X and Y too |
| [usb-c-hot-plug-overshoot](usb-c-hot-plug-overshoot/) | Why 20 V into a 10 µF X5R can ring to 50 V instead of 40 V, and what a 0.5 Ω damper does. Simulated, model checked against LTspice |
| [parallel-ai-agents-on-hardware](parallel-ai-agents-on-hardware/) | Several AI agents and one human on one PCB: invented clock times, a lock that was not a lock, "fixed" but never written. With two tested scripts |
| [klipper-silently-skips-cam-gcode](klipper-silently-skips-cam-gcode/) | FlatCAM output on Klipper: 0 of 429 moves run and the job is "complete". Checker, converter and replay through the real parser |
| [esp-sr-wakeword-model-overwrite](esp-sr-wakeword-model-overwrite/) | Every Arduino upload flashes the stock ESP-SR model pack over your custom wake word |
| [solidworks-python-com](solidworks-python-com/) | Scripting a running SOLIDWORKS with pywin32: metres, VARIANTs, active docs, failing cuts and undo |
| [tas5805m-class-d-layout](tas5805m-class-d-layout/) | PVDD caps at the pins, inductor vs switching frequency, PowerPAD vias, EMC footprints on 2 layers |
| [ws2813-led-ring-current](ws2813-led-ring-current/) | Measured: 67 mA per LED at full white, gamma vs current, what real UI colours cost |
| [bq40z50-3s-gauge-layout](bq40z50-3s-gauge-layout/) | Kelvin traces off the shunt, one-point VSS ground, and the copper-pour trap |
| [eu-common-charger-usb-c](eu-common-charger-usb-c/) | Why a battery speaker needs USB-C + PD in the EU, what is optional, and the 2028 adapter cliff |
| [li-ion-over-discharge-deep-sleep](li-ion-over-discharge-deep-sleep/) | How a "safe" deep-sleep cut-off over-discharged a cell, the strap-latch recovery, and the watchdog we wrongly parked |
| [drc-clean-check-the-bodies](drc-clean-check-the-bodies/) | DRC clean, but small parts sat under the plastic of a pin header. Four checks for after a rework, with a tested script |
| [gerber-checks-drc-misses](gerber-checks-drc-misses/) | Two measurements on the order files: slits inside one net that are too narrow to etch, and copper the fab pulls back round unplated holes. With a tested script |
| [easyeda-pro-scripting](easyeda-pro-scripting/) | Running JS in EasyEDA Pro from the CLI: undo groups, pours, FreeRouting loop, and the footprint trap that breaks saving |
| [b2b-header-180-rotation](b2b-header-180-rotation/) | The n ↔ 2N+1−n rule: a 2×N header pinout where a reversed plug can't short the supply |
| [kipi-dc-drop-easyeda](kipi-dc-drop-easyeda/) | EasyEDA Pro → ODB++ → KiPI: DC drop, current density and copper heat, the Windows setup traps, and the pour neck DRC missed |
| [cnc-paste-dispenser-reference-holes](cnc-paste-dispenser-reference-holes/) | Reference marks for a camera-less CNC paste dispenser: asymmetric holes, why not silk, and the X' = W − X flip |
| [localhost-is-not-private](localhost-is-not-private/) | A refused request can still get a command into your local web tool: the unread body becomes the next request. Repair and a tested raw-socket check |

## How these notes are written
- **Facts are cited.** Every number comes from a datasheet or a measurement. Anything estimated is marked as an estimate.
- **Shared knowledge only.** Product-specific or confidential details are left out.
- **Corrections welcome.** Please open an Issue or a Discussion.

## Related
- [bench-skills](https://github.com/Sepehr-dev632/bench-skills): scripts from these notes, packaged as skills for coding agents.
- [pcb-agent-playbook](https://github.com/Sepehr-dev632/pcb-agent-playbook): rules and scoring for agents that edit PCBs.

## License
- **Text:** [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- **Code snippets:** [MIT](LICENSE).

Author: Sepehr Ramezani · [LinkedIn](https://www.linkedin.com/in/sepehr-ramezanidev632) · [Hackaday.io](https://hackaday.io/Sepehr-dev632)

Also on YouTube and GitHub as **Still Solder** ([@stillsolder](https://github.com/stillsolder)): tiny machines, real engineering.
