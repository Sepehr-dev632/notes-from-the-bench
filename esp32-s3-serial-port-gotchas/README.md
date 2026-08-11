# ESP32-S3: which USB port carries `Serial`, and the "silent port" after a reset

**TL;DR:** On a board with two USB connectors (a USB-UART bridge and the S3's native USB), which one carries your `Serial` output depends on a build option, not the silkscreen. Native-USB CDC ports on Windows can also stay silent for a while after an RTS reset. To fix it, open the port, close it, then open it again.

## Context

Many ESP32-S3 dev boards have two connectors:

| Connector (typical label) | What it is | Windows name |
|---|---|---|
| "UART" / "COM" | USB-UART bridge (CP210x, CH34x) wired to UART0 | e.g. "USB-Enhanced-SERIAL CH343" |
| "USB" | The S3's own USB peripheral (USB-Serial-JTAG / CDC) | "USB Serial Device" |

Board vendors don't agree on these labels. Some boards print "USB" on the bridge and "UART" on the native port, which is the opposite of what you would expect.

## Gotcha 1: `Serial` follows the build flags, not the label

In Arduino-ESP32, the **USB CDC On Boot** option (`CDCOnBoot` in the FQBN) decides where `Serial` goes:

- With `CDCOnBoot=cdc` (and `USBMode=hwcdc`), `Serial` goes to the **native USB** port. UART0 still carries ROM boot messages only.
- With `CDCOnBoot` off (the default in many FQBNs), `Serial` goes to **UART0**, which means the bridge chip. The native port then only shows ROM/IDF console output and is used for flashing.

If you change the FQBN, the port with your logs **moves to the other connector**. Commands you send to the wrong port vanish silently, with no error.

**How to check:** print a heartbeat line (for example `ALIVE|<uptime>` every few seconds) and look for it on each candidate port before you trust one. COM numbers also change between replugs.

## Gotcha 2: a native-USB port reads zero bytes after flashing

**Symptom:** you flash with `esptool` (which ends with "Hard resetting via RTS pin") and open the port right away. You read **nothing** for 10 s or more, even though the board is clearly running (its web server answers and uptime counts up).

**What it is not:** the cable, the USB port, the baud rate, or your firmware. It happens the same way with pyserial and with .NET `SerialPort`. It looks like a re-enumeration race in the Windows CDC driver after the reset.

**Fix, the "kick":** open, wait briefly, close, then do the real open:

```python
import serial, time

def open_kicked(port, baud=921600, tries=3):
    for _ in range(tries):
        try:
            s = serial.Serial(port, baud, timeout=0.5)
            time.sleep(0.2)
            s.close()
        except serial.SerialException:
            pass
        time.sleep(0.3)
    s = serial.Serial()
    s.port, s.baudrate, s.timeout = port, baud, 1
    s.dtr = False   # set BEFORE open(): otherwise the auto-reset
    s.rts = False   # circuit can hold the chip in reset
    s.open()
    return s
```

## Gotcha 3: DTR/RTS can hold the board in reset

On boards with the classic two-transistor auto-reset circuit, DTR and RTS drive EN and IO0. Some drivers and libraries assert them when the port opens, and the board then stays in reset or boots into download mode. Set `dtr`/`rts` to `False` on an **unopened** `Serial()` object, as in the code above. Setting them after `open()` is too late.

## Checklist

- [ ] Write down the FQBN you build with, including `USBMode` and `CDCOnBoot`.
- [ ] Find the log port with a heartbeat line, never by the label.
- [ ] Use the open/close/open "kick" after every flash or reset.
- [ ] Force DTR/RTS low before `open()`.

## References

- Arduino-ESP32 docs, USB CDC options: <https://docs.espressif.com/projects/arduino-esp32/en/latest/>
- ESP-IDF, USB-Serial-JTAG console: <https://docs.espressif.com/projects/esp-idf/en/latest/esp32s3/api-guides/usb-serial-jtag-console.html>
- pyserial API: <https://pyserial.readthedocs.io/>

*Found while debugging a voice-assistant prototype, August 2026.*
