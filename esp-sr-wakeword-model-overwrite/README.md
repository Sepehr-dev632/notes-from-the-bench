# ESP-SR custom wake word: arduino-cli silently flashes the stock model back

**TL;DR:** With an ESP-SR partition scheme, every Arduino-ESP32 upload also writes the core's **stock** `srmodels.bin` to the model partition. If you built your own model pack with a different WakeNet wake word, a routine upload replaces it, with no error. Wake detection keeps "working", but only on the stock phrase. Re-flash your model pack after each full upload, and print the loaded model names at boot.

## Context

An ESP32-S3 voice device (Arduino-ESP32 3.3.x core, ESP-SR library, 16 MB flash, `esp_sr_16` partition scheme). We had rebuilt the model pack with ESP-IDF to use a non-default official WakeNet9 model. One day wake "stopped working": the firmware told the user to say one phrase, but the chip only reacted to the stock one.

## Where the overwrite comes from

Arduino-ESP32 3.3.11, `platform.txt` (post-objcopy hook):

```
## Copy ESP_SR Model
recipe.hooks.objcopy.postobjcopy.2.pattern.windows=cmd /c if exist "{build.path}\libraries\ESP_SR"
  if exist "{compiler.sdk.path}\esp_sr\srmodels.bin"
  COPY /y "{compiler.sdk.path}\esp_sr\srmodels.bin" "{build.path}\srmodels.bin"
```

`boards.txt`, ESP32-S3 with the SR partition scheme:

```
esp32s3.menu.PartitionScheme.esp_sr_16.upload.extra_flags=0xC10000 {build.path}/srmodels.bin
```

- **Build:** any sketch that links the `ESP_SR` library gets the core's prebuilt `srmodels.bin` copied into the build folder.
- **Upload:** the upload command writes that file at `0xC10000`, the `model` partition, together with the app.
- **Result:** your custom pack is gone after every full upload. Nothing warns you.

## Why it is easy to miss

- **No name check:** the Arduino `ESP_SR` library builds its AFE config from whatever model list is in the partition and loads the WakeNet it finds there (it logs `load wakenet '<name>'` at debug level). The sketch never states which wake word it expects.
- **Still "works":** wake fires on the stock phrase. A quick test with the wrong phrase looks like "wake is dead". A test with the stock phrase looks like "all fine".
- **Different files:** the custom `srmodels.bin` and the core's one differ in size and hash. Compare them with `md5sum` before trusting either.

## Fix

1. **Build your pack once** with ESP-IDF + ESP-SR: select the wake word in `menuconfig` (ESP Speech Recognition), `idf.py build`, then take `build/srmodels/srmodels.bin`.
2. **Re-flash only the model partition** after every full Arduino upload:

   ```bash
   esptool --chip esp32s3 --port COMx --baud 921600 write-flash 0xC10000 path/to/custom/srmodels.bin
   ```

3. **Better: fix the pipeline.** Point your build script at the custom file (for example, copy it over `{build.path}/srmodels.bin` after compile and before upload). Patching the core's copy also works, but a core update undoes it.
4. **OTA is not affected:** an OTA image carries only the app, so the model partition keeps whatever was flashed last over serial.

## Verify on every boot

Print what is actually in the partition, not what the code expects:

```cpp
srmodel_list_t *models = esp_srmodel_init("model");
for (int i = 0; models && i < models->num; i++)
  Serial.printf("SR model %d: %s\n", i, models->model_name[i]);
char *wn = esp_srmodel_filter(models, ESP_WN_PREFIX, NULL);
Serial.printf("WakeNet in use: %s\n", wn ? wn : "NONE");
```

- **Exact match:** compare `wn` against the exact model name you shipped, and log an error if it differs.
- **Read back:** `esptool read-flash 0xC10000 <size> dump.bin`, then hash the first `<size>` bytes against your file.

## References

- ESP-SR model loading (partition, `esp_srmodel_init`): <https://docs.espressif.com/projects/esp-sr/en/latest/esp32s3/model_loading/README.html>
- ESP-SR WakeNet (model list): <https://docs.espressif.com/projects/esp-sr/en/latest/esp32s3/wake_word_engine/README.html>
- Arduino-ESP32 `platform.txt` / `boards.txt`: <https://github.com/espressif/arduino-esp32>
- esptool `write-flash` / `read-flash`: <https://docs.espressif.com/projects/esptool/en/latest/esp32s3/esptool/basic-commands.html>

*Found while debugging a "dead" wake word on a voice-assistant prototype, August 2026.*
