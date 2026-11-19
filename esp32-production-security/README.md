# ESP32 production security: the checklist we run before shipping

**TL;DR:** Before an ESP32 product leaves the bench, do five steps in this order: back up, Secure Boot v2, flash encryption, lock debug, verify. Do them **on a sacrificial board first**. Every eFuse burn is permanent.

## Why

Without these steps, anyone with a USB cable and `esptool` can do two things:
- **Copy your firmware.** They dump the flash and clone the product.
- **Steal device secrets.** Wi-Fi credentials and API keys sit in NVS in plain text.
- **Run their own code.** They can flash anything they want onto your hardware.

## The checklist

### 1. Full backup (before touching any fuse)

```bash
esptool --port COMx read-flash 0 ALL backup_YYYY-MM-DD.bin
espefuse --port COMx summary > efuse_YYYY-MM-DD.txt
```

- This dump contains secrets. Keep it offline, never in a public repo or a cloud drive.

### 2. Secure Boot v2

```bash
espsecure generate-signing-key --version 2 --scheme rsa3072 secure_boot_signing_key.pem
```

- **Keep the key safe.** Store it in at least **two offline places**. If you lose it, those boards can never take a new firmware again.
- **Sign both images:** the bootloader and the app.
- **Sign OTA images too:** the device will refuse unsigned OTA updates once Secure Boot is on, so make signing part of the release build.

### 3. Flash encryption (release mode) + NVS encryption

- **Release mode, not development mode.** Development mode can be turned back off; release mode cannot.
- **Turn on NVS encryption.** Without it, the Wi-Fi password and device keys are still readable from a dump.
- **Plan the first boot.** The chip encrypts the flash in place on its first boot. It takes a while, and you must not cut power during it.

### 4. Lock debug and download paths

- **JTAG:** disable both pad JTAG and USB-Serial-JTAG.
- **Download mode:** disable ROM download mode, or switch it to **Secure Download Mode** if you still need to flash at the factory.
- **Write-protect:** protect the security eFuses as Espressif recommends for your exact chip (ESP32, S2, S3 and C3 all differ).

### 5. Verify on the sacrificial board

| Test | Expected |
|---|---|
| Normal boot | Boots and runs |
| OTA with a signed image | Accepted |
| OTA with an unsigned or tampered image | **Rejected** |
| `read-flash` dump | Unreadable ciphertext |
| JTAG / download mode | Not available |

Only after all five pass do you roll it out to the batch.

## Rules we never break

- **Test first:** never burn fuses on your only working board.
- **Write it down:** before every `espefuse burn-*`, list exactly which fuses will be burned.
- **Not during development:** these steps only make sense on final firmware.
- **Factory flashing:** use Espressif's Flash Download Tool in factory mode, which programs up to 20 boards in parallel.

## References

- ESP-IDF Security overview: <https://docs.espressif.com/projects/esp-idf/en/latest/esp32s3/security/security.html>
- Secure Boot v2: <https://docs.espressif.com/projects/esp-idf/en/latest/esp32s3/security/secure-boot-v2.html>
- Flash encryption: <https://docs.espressif.com/projects/esp-idf/en/latest/esp32s3/security/flash-encryption.html>
- NVS encryption: <https://docs.espressif.com/projects/esp-idf/en/latest/esp32s3/api-reference/storage/nvs_encryption.html>

*Written November 2026 as our standard release procedure for ESP32 products.*
