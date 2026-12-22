# ESP32-S3 internal SRAM: where it goes with Wi-Fi and a wake word, and what can move to PSRAM

**TL;DR:** 8 MB of PSRAM does not help when the 512 KB inside the chip run out. In our firmware the wake-word engine took 109 KB of internal RAM, Wi-Fi 49 KB and the audio output 26 KB. Measure each init step with one line of code, and read stack and heap minimums **after** the heaviest thing the firmware does, not at idle. Large buffers and some task stacks can move to PSRAM. A task with its stack in PSRAM must never write to flash.

## Context

ESP32-S3 with 16 MB flash and 8 MB octal PSRAM, Arduino-ESP32 3.3.11 (ESP-IDF 5.5). It runs Wi-Fi, an ESP-SR wake word, I2S in and out, and an HTTP client. All numbers are from our own serial logs unless a source is linked.

## 1. Find out who takes it

Print the free internal heap after every init step. The difference between two lines is the cost of that step.

```cpp
#include <esp_heap_caps.h>
#define MEMSTAGE(name) Serial.printf("MEMSTAGE|%s|%u\n", name, \
    (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL))
```

`ESP.getFreeHeap()` also counts internal RAM only. A plain `heap_caps_get_free_size(MALLOC_CAP_8BIT)` includes PSRAM and looks healthy while the internal part is nearly empty.

| Step | Free after it | Cost |
|---|---|---|
| start of `setup()` | 280,660 B | |
| board init, large buffers in PSRAM | 279,772 B | 0.9 KB |
| microphone I2S + ESP-SR (audio front end, wake word, command model) | 170,748 B | **109.0 KB** |
| I2S output + compressor + equaliser | 145,024 B | 25.7 KB |
| 6 KB audio task, stack in PSRAM | 144,992 B | 32 B |
| Wi-Fi started, saved network | 96,040 B | **49.0 KB** |

(KB = 1000 bytes in this table. The Wi-Fi line is a snapshot right after the start call.)

The same log from older builds shows what two changes to the speech part were worth: feed buffers in PSRAM saved 19.6 KB, one audio channel instead of three another 8.4 KB. Starting Wi-Fi as an open access point cost 58.4 KB instead of 49 KB.

## 2. Measure after the heavy path

Three heap numbers matter, and "free now" is the least useful one:

- **Minimum free since boot:** `heap_caps_get_minimum_free_size()`. Espressif notes that it is tracked per region, so it is a worst-case indication and not an exact value.
- **Largest free block:** `heap_caps_get_largest_free_block()`. We had 92,540 B free, but the largest block was 49,140 B.
- **Minimum of one section:** put `heap_caps_monitor_local_minimum_free_size_start()` and `_stop()` around one request.

For the stacks, `uxTaskGetStackHighWaterMark()` returns the smallest amount that was ever left. It only knows the paths that have run. Our audio task had a 4096 B stack. After a full playback stress test **60 B** were left. With 6144 B, 2108 B were left.

```cpp
void memReport() {
  const uint32_t in = MALLOC_CAP_INTERNAL;
  Serial.printf("internal free=%u min=%u largest=%u\n", (unsigned)heap_caps_get_free_size(in),
    (unsigned)heap_caps_get_minimum_free_size(in), (unsigned)heap_caps_get_largest_free_block(in));
  UBaseType_t n = uxTaskGetNumberOfTasks() + 4;
  auto *t = (TaskStatus_t *)heap_caps_malloc(n * sizeof(TaskStatus_t), MALLOC_CAP_SPIRAM);
  if (!t) return;                       // the list itself stays out of internal RAM
  n = uxTaskGetSystemState(t, n, nullptr);
  for (UBaseType_t i = 0; i < n; i++)
    Serial.printf("%-16s unused stack %u B\n", t[i].pcTaskName, (unsigned)t[i].usStackHighWaterMark);
  heap_caps_free(t);
}
```

On ESP-IDF the stack numbers are bytes, not words as in the original FreeRTOS.

Call it once at idle and once after the worst case: longest request, playback running, Wi-Fi reconnect, OTA check. Reduce a stack only from the second report.

## 3. What can move to PSRAM

- **Buffers for audio, images, JSON and files.** With the Arduino libraries we use, `malloc()` tries internal RAM first up to 4096 B (`CONFIG_SPIRAM_MALLOC_ALWAYSINTERNAL=4096`). Many 1-4 KB buffers therefore stay inside unless you ask with `ps_malloc()` or `heap_caps_malloc(..., MALLOC_CAP_SPIRAM)`.
- **`static` arrays inside functions.** They are easy to miss, because they never show up as a heap allocation. Two of them (1536 B and 1320 B) moved, and free memory rose by about the same amount.
- **Stacks of slow tasks.** `xTaskCreatePinnedToCore()` always takes internal RAM. Use the static version with your own stack buffer:

```cpp
static StaticTask_t tcb;                               // stays internal
auto *stack = (StackType_t *)ps_malloc(6144);
if (stack) xTaskCreateStaticPinnedToCore(worker, "worker", 6144, nullptr, 1, stack, &tcb, 1);
```

Moving two 6 KB stacks raised free internal heap from 57.4 to 69.8 KB. ESP-IDF also has `xTaskCreatePinnedToCoreWithCaps()`. Tasks made with it must be deleted with `vTaskDeleteWithCaps()`.

## 4. What must stay internal

**Any task that writes to flash.** During a flash write the cache is off, and PSRAM is reached through the same cache. A task whose stack is in PSRAM then loses its own stack. ESP-IDF 5.5 checks this with an `assert` before it disables the cache, so the result is a reboot. The dangerous calls do not look like flash code:

- `Preferences.putInt()` and every other NVS write
- LittleFS, SPIFFS or FAT on the internal flash, reads included
- OTA writes

We had this bug: a network task with a PSRAM stack saved a setting with `Preferences`. It was found by reading the code, before that path ever ran on the board. The fix is a hand-over: the task sets a variable, and the main loop, whose stack is internal, writes it.

The exception is `CONFIG_SPIRAM_XIP_FROM_PSRAM`, which keeps the cache on during flash operations. It is off in the Arduino libraries we use.

**Also internal:** DMA descriptors, data used by interrupts that must run during flash writes, and task control blocks. The S3 can use DMA on PSRAM buffers, but Espressif calls the bandwidth very limited.

## 5. Things that did not work, or changed without notice

- **A smaller serial receive buffer** (16384 to 4096 B) saved nothing: 69.89 against 69.76 KB. We did not find the reason. Measure each change alone, or you will credit the wrong one.
- **A core update changed the policy.** `CONFIG_SPIRAM_TRY_ALLOCATE_WIFI_LWIP` is on in the ESP32-S3 libraries of Arduino-ESP32 3.3.8 and not set in 3.3.11. That option allows Wi-Fi and network buffers in PSRAM. We have no before/after RAM measurement of this update. Compare the two `sdkconfig` files before updating.

## Checklist

- [ ] Free **internal** heap printed after every init step
- [ ] Report taken after the heaviest path: minimum free, largest block, every stack
- [ ] No stack reduced on an idle reading
- [ ] Buffers of 1 KB and more requested from PSRAM explicitly, with the failure case handled
- [ ] `static` arrays inside functions checked
- [ ] For every task with a PSRAM stack: no NVS, file system or OTA call, also not in the functions it calls
- [ ] `sdkconfig` compared after each core update

## Limits

- One firmware on one type of module. Your ESP-SR models, channels and Wi-Fi settings change the numbers.
- The stage table is one boot of one build. The heap report in section 2 is from a later build, 185 seconds after boot and with voice requests sent, but without a completed reply. It is not a soak test.
- The code blocks here are shortened from our firmware. They compile on Arduino-ESP32 3.3.11, but were not run on a board in this short form.
- We did not trigger the flash-write crash on purpose. The `assert` is from the ESP-IDF source.

## References

- Espressif, [Support for External RAM (ESP32-S3)](https://docs.espressif.com/projects/esp-idf/en/v5.5/esp32s3/api-guides/external-ram.html): restrictions, stacks, DMA, XIP
- Espressif, [Minimizing RAM Usage](https://docs.espressif.com/projects/esp-idf/en/v5.5/esp32s3/api-guides/performance/ram-usage.html): stack sizes, high-water marks
- Espressif, [Heap Memory Allocation](https://docs.espressif.com/projects/esp-idf/en/v5.5/esp32s3/api-reference/system/mem_alloc.html): capability flags, minimum free, largest block
- Espressif, [FreeRTOS additional features](https://docs.espressif.com/projects/esp-idf/en/v5.5/esp32s3/api-reference/system/freertos_additions.html): `...WithCaps` functions
- Espressif, [SPI1 flash concurrency](https://docs.espressif.com/projects/esp-idf/en/v5.5/esp32s3/api-reference/peripherals/spi_flash/spi_flash_concurrency.html) and [`cache_utils.c`, v5.5](https://github.com/espressif/esp-idf/blob/v5.5/components/spi_flash/cache_utils.c): the stack check
- Related note: [esp-sr-wakeword-model-overwrite](../esp-sr-wakeword-model-overwrite/)

*Written from our own boot logs and serial reports. Corrections welcome.*
