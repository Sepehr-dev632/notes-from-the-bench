# A flat Li-ion pack, "safe" deep sleep and a stuck ESP32-S3

**TL;DR:** Our low-battery policy was "below 3.33 V, deep sleep and wake every 30 min to check". It drained a cell from **3.33 V to 2.62 V in about 16 h**. That is deep over-discharge. When USB power came back, the ESP32-S3 latched **ROM download mode** and looked dead. Three lessons:
- **Measure the sleep path:** a firmware cut-off is only as good as the board's measured sleep current plus the cost of every wake.
- **Recover with a chip reset:** `esptool --after watchdog-reset` re-samples the strapping pins.
- **Don't park a watchdog on a guess:** the task watchdog we had disabled months earlier for a "serial goes silent" symptom was innocent.

## Context

A battery-powered ESP32-S3 voice device (Li-ion pack, on-board fuel gauge and charger). The firmware had run 73 h without a reboot when the pack ran down.

## What happened (from the on-board log)

| Time (relative) | Event |
|---|---|
| T0 | Pack reaches 3.33 V; firmware enters deep sleep with a 30 min timer wake |
| T0 … T0 + ~16 h | Each wake boots the chip, reads the gauge, goes back to sleep. The cell keeps falling: 3.33 V → **2.62 V** |
| Later | USB power applied at that low cell voltage; the board shows no output and no Wi-Fi |
| Recovery | `esptool` still connects without resetting the chip (it shows "Uploading stub"): the chip is in ROM download mode |

## Lesson 1: deep sleep is not "off"

- **Timer wakes cost charge:** each wake is a full boot, with flash read, peripheral init and maybe radio calibration. That can cost more charge than the sleep in between.
- **Board leakage:** regulators, dividers, LEDs and the gauge keep drawing current in deep sleep. The datasheet's chip sleep current is not your board's sleep current. *Measure the board.*
- **Know the cell's limit:** check the datasheet discharge cut-off (commonly 2.5–3.0 V per cell; *check yours*). Below it, capacity loss and safety risk on recharge rise.
- **Real fix is hardware:** a protector or fuel gauge that **disconnects** the load (protection FETs, ship mode, or a load switch the MCU cannot keep on). Firmware can't stop current it doesn't control.
- **Firmware mitigation we added:**
  - no charger and V_cell < 3.00 V → deep sleep for **12 h** instead of 30 min;
  - stop all non-essential wake sources below the cut-off.

## Lesson 2: strapping pins latch at chip reset, not at port reset

- **The state we found:**
  - GPIO_STRAP_REG (0x60004038) read 0x0 (download-boot strap), while the live GPIO0 level was 1;
  - a power-up at a sagging supply had latched GPIO0 low;
  - the RTS / USB-JTAG resets that followed did not re-sample the straps.
- **Fix:** do a full chip reset, which re-latches the straps:

```bash
esptool --port COMx --after watchdog-reset chip-id
```

- **Result:** the board booted normally right after. We still restored the known-good build to the app partition and confirmed it boots.

## Lesson 3: re-enable the task watchdog (it was innocent)

- **The old decision:** months earlier, the Task Watchdog Timer (TWDT) was "parked" because the serial console went silent right after the WDT init.
- **The real cause:** that symptom was the Windows native-USB CDC re-enumeration race after a reset ([see the serial-port note](../esp32-s3-serial-port-gotchas/README.md)), not the watchdog.
- **Hidden cost:** the device ran for months without a hang detector.

Arduino-ESP32 3.x already starts a TWDT, so reconfigure it rather than init a second one:

```cpp
#include "esp_task_wdt.h"

esp_task_wdt_config_t cfg = { .timeout_ms = 45000, .idle_core_mask = 0, .trigger_panic = true };
esp_err_t e = esp_task_wdt_reconfigure(&cfg);
if (e == ESP_ERR_INVALID_STATE) e = esp_task_wdt_init(&cfg);   // not started yet
Serial.printf("WDT_INIT err=%d\n", (int)e);

esp_task_wdt_add(NULL);          // subscribe loopTask (call at the end of setup)
// in loop():           esp_task_wdt_reset();
// in the audio task:   esp_task_wdt_add(NULL) once, esp_task_wdt_reset() every cycle
ArduinoOTA.onProgress([](unsigned, unsigned) { esp_task_wdt_reset(); });  // OTA blocks loop()
```

- **Timeout:** pick it longer than your longest legitimate blocking call (network requests, flash writes). We used 45 s.
- **Idle tasks:** don't monitor them (`idle_core_mask = 0`) if long blocking work runs at high priority.
- **OTA:** feed the watchdog from the OTA progress callback. The upload blocks `loop()` for its whole length.
- **Unsubscribed tasks:** leave out tasks that legitimately block for minutes, such as a long HTTP upload, or feed them explicitly.
- **Verified on hardware:** `WDT_INIT err=0`; a 15-minute soak with no reset; serial alive; an OTA update completed with the watchdog armed.

## Checklist

- [ ] Measure the board's deep-sleep current and the charge per timer wake.
- [ ] Compute the time from the cut-off to the cell's minimum voltage.
- [ ] Add a hardware disconnect below the cell's minimum, not just a firmware threshold.
- [ ] Make the low-battery wake interval longer as voltage falls.
- [ ] Know the `--after watchdog-reset` recovery for a latched download mode.
- [ ] Keep the TWDT on in production. Before disabling any safety feature, reproduce the bug with it off *and* on.

## References

- ESP-IDF Task Watchdog Timer: <https://docs.espressif.com/projects/esp-idf/en/latest/esp32s3/api-reference/system/wdts.html>
- ESP32-S3 strapping pins (datasheet, "Strapping Pins"): <https://www.espressif.com/sites/default/files/documentation/esp32-s3_datasheet_en.pdf>
- esptool reset modes (`--before` / `--after`): <https://docs.espressif.com/projects/esptool/en/latest/esp32s3/advanced-topics/boot-mode-selection.html>
- ESP-IDF deep sleep: <https://docs.espressif.com/projects/esp-idf/en/latest/esp32s3/api-reference/system/sleep_modes.html>

*Found when a prototype's battery ran flat during a multi-day soak test, December 2026.*
