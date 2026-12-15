# Live fingerprint #1 — LJ737(D) "WATCH 10(X)" (2026-12-14)

Evidence label: **live** (read-only BLE session from Linux PC + BlueZ).
No writes were performed except standard GATT reads. The watch address is
redacted; it lives only in local `.env`.

## Confirmed hardware identity

| Fact | Value | Evidence |
|---|---|---|
| SoC | **JieLi (Zhuhai Jieli) AC695N** | ASCII string `AC695N_V300-@20201116` in BLE advertising data type `0xFE` |
| Firmware | `V300`, build date **2020-11-16** | same advertisement string |
| Bluetooth | **dual-mode** BR/EDR + BLE, same public address on both transports | bluetoothctl `[NEW] BREDR` + LE scan |
| Classic profiles | A2DP sink (`0x110B`), AVRCP (`0x110E`), HFP (`0x111E`), PnP (`0x1200`) | SDP resolution after classic connect |
| PnP modalias | `bluetooth:v05D6p000Ad0240` — vendor `0x05D6` is JieLi's real SIG ID | BlueZ device properties |
| Audio | watch works as a Bluetooth speaker — audio from the PC played through the watch speaker unprompted after auto-pair | live observation |

Consequences:

- **Music/audio requires zero custom protocol work** — the watch is a standard
  A2DP sink + AVRCP + HFP device. Playback control can ride standard AVRCP
  and/or the FitPro `0xCD` music keys over BLE; audio itself is classic BT.
- The manufacturer ID `0x050B` in BLE adv (officially "Vibrissa Inc.") is
  squatted/fake; the real vendor is JieLi (`0x05D6`). Manufacturer data under
  `0x050B` is just the watch MAC; `0x7262` carries uncustomized factory
  placeholder bytes (`22xx` + `11 22 33 44 55 66 aa bb`).
- `0000fee7` is the Tencent WeChat hardware platform service (WeChat sports
  ecosystem), present in most FitPro-family firmware.

## Confirmed GATT table (LE, live discovery)

| Service | Role |
|---|---|
| `00001800` | Generic Access |
| `0000180a` | Device Information (9 characteristics) |
| `0000180f` | Battery Service |
| `6e401301-b5a3-f393-e0a9-e50e24dcca9d` | **XFKJ/FitPro main UART service — present, matches static analysis** |
| `0000fee7` | Tencent WeChat |
| `00003802` | unidentified vendor service (investigate) |
| `0000ae00` | **JieLi RCSP — OTA channel**, matches JieLi SDK docs |

## Critical BlueZ dual-mode quirk (cost hours — documented so it costs nobody again)

Plain `BleakClient.connect()` on Linux/BlueZ **never establishes the LE bearer**
for this device: BlueZ merges the LE and BR/EDR device entries (same public
address), connects the classic transport, performs SSP auto-pairing, and
reports `Connected` — while GATT service discovery silently yields **zero
services**. `bluetoothctl connect` shows the same: `BREDR Connected: yes`,
only classic SDP UUIDs resolve.

**Workaround that works**: force the LE bearer with a GATT-service-targeted
profile connect before/while connecting:

```sh
gdbus call --system --dest org.bluez \
  --object-path /org/bluez/hci0/dev_<ADDR_UNDERSCORES> \
  --method org.bluez.Device1.ConnectProfile \
  "0000180a-0000-1000-8000-00805f9b34fb"
```

After that, the full ATT table appears in the D-Bus tree and bleak can
enumerate services normally. The LE link idles out fast (seconds) when nothing
subscribes — connect immediately after forcing the bearer.

Alternative unverified paths: `btmgmt bredr off` (needs root), or connecting
from Android where dual-mode handling is per-profile and LE is unaffected.

## Open items

- Characteristic-level reads (device info strings, battery) — capture pending,
  watch died of low battery mid-session; resumes after charge.
- `0x3802` service identification.
- Whether FitPro `0xCD` traffic needs the app-level bind command first
  (group `0x12` key `0x0A`) before the watch answers anything.
- RCSP auth handshake on `ae00` — documented publicly (E1 with class-static
  key, see Quarkslab Dec-2025 writeup); not needed for companion-first goals.

## References gathered during research

- openwearota (PyPI, Python/bleak): multi-vendor OTA with a verified AC695N
  RCSP implementation — reference for framing, opcodes and offsets.
- JieLi official docs wiki (doc.zh-jieli.com): RCSP packet format
  `[FE DC BA][len16][sn,opcode,payload][EF]`, MTU negotiation cmd `0xD1`,
  OTA opcodes `0xE1-0xE8`, reboot `0xE7`.
- Quarkslab "A modern tale of blinkenlights" (Dec 2025): full teardown of a
  sibling AC6958 watch, RCSP auth analysis, hidden DP/DM USB test pads —
  relevant if we ever open the case.
- VES-JL-2026-001: static class-shared RCSP auth key + CRC-only firmware
  validation — explains why OTA is both possible and dangerous. **Policy
  unchanged: no OTA writes until a backup/recovery path exists.**
