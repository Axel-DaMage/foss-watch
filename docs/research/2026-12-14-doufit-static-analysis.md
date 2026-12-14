# Doufit Wear 1.0.5 — static analysis of the BLE protocol

Evidence label: **static** (JADX decompilation, 2026-12-14). Nothing here is verified on
the physical watch yet. See `protocol/xfkj-cd.yaml` for the machine-readable version and
`tools/xfkj_cd.py` for a clean-room encoder/decoder.

## What the app actually is

Doufit Wear is a re-skin of the XFkj **FitPro** companion app (`xfkj.fitpro`,
`com.legend.bluetooth.fitprolib`). This matters: the same protocol likely covers
FitPro, HiWatch Plus, LAXASFIT and related watch families.

## GATT fingerprint

| Role | UUID |
|---|---|
| Main UART service | `6e401301-b5a3-f393-e0a9-e50e24dcca9d` |
| Write (phone→watch) | `6e400002-b5a3-f393-e0a9-e50e24dcca9d` |
| Notify (watch→phone) | `6e400003-b5a3-f393-e0a9-e50e24dcca9d` |
| AliPay passthrough write | `6e400005-…-dcca9d` |
| Device Information `0x180A` | `2a26` fw rev, `2a27` hw rev, `2a28` feature flags, `2a2a` name |
| Battery `0x180F` | `2a19` level |
| In-band OTA | service `6e40ff01-…-e50e24dcca9e`, write `ff02`, notify `ff03` |

**Note the suffix `-dcca9d`, not `-dcca9e`.** The DT78 reference app uses the `…e`
suffix on `6e400001-…e`; this build uses a `1301` service and `…d` characteristics.
Similar framing family, different UUIDs — do not mix them up.

Discovery-time acceptance in the app: no scan filter; software check that the
advertisement's first manufacturer-specific-data company ID is `0x050B`
(registered to "Vibrissa Inc." — almost certainly a repurposed marker), plus a
non-empty local name. Post-connect it requires the `6e401301` service (or a
server-pushed external UUID; disabled in this build).

## 0xCD frame format

```
[0]    0xCD
[1..2] length u16 BE  = bytes after this field = 5 + payload_len
[3]    command group
[4]    0x01 (version/flag)
[5]    command key
[6..7] payload length u16 BE
[8..]  payload
```

- Min frame = 8 bytes. No checksum in the envelope.
- Notifications may arrive split; receiver reassembles via the length field.
- App ACKs each received `0xCD` frame with a `0xDC` frame; `0xDC` last byte
  1 = ok / 0 = fail.
- App writes are chopped into 20-byte GATT writes, ~100 ms pacing.
- Some hand-built commands use a shorter `{CD 00 02 group key 01}` form —
  semantics unconfirmed until a live capture.

## Commands worth caring about

Phone→watch (group 0x12 = Setting): pair = key `0x0A` val `02`; time sync =
key `0x01`, packed `sec|min<<6|hour<<12|day<<17|month<<22|(year-2000)<<26` in
4 bytes BE; language `0x15`; notification text `0x12`; call push `0x11`;
weather `0x20`/`0x28`; find-me `0x0B`; remote camera `0x0C`; enter-OTA `0x19`
(**dangerous**).

Watch→phone control events (group 0x1C): music prev/play-pause/next = keys
10/11/12; find phone 1 / stop 14; camera take/enter/exit = 2/3/4; call
hang-up 7 / answer 9; timestamp request 16 (phone replies with epoch+tz).

Query device info: group 0x1A `get_info_by_key(k)`; reply sub-keys include
classic BT MAC (0x0A), classic name (0x13), hardware info (0x10), product
info (0x14).

## Notifications, calls, music

- Notification push payload: `[appIconId, 0x00, 0x00]` + UTF-8
  `title: text`, ~300-char cap. Icon IDs: 1 SMS, 3 WeChat, 8 WhatsApp,
  18 Telegram, 11 TikTok… full map in `protocol/xfkj-cd.yaml`.
- Call push payload: `[state(0 idle/1 ring/2 offhook), 0x00]` + name/number.
- Music is **watch→phone only**: the watch sends key 10/11/12 and the app runs
  MediaSession keyevents. **There is no phone→watch "now playing" push in the
  stock protocol** — metadata display on the watch would be a custom feature
  we'd invent (e.g. push it as a notification, or a custom key).
- Classic Bluetooth: `SetInfoByKey` reply sub-key `0x0A` returns the watch's
  BR/EDR MAC; the app then bonds it for **HFP/A2DP audio**. Watch-side audio
  depends on the unit having a dual-mode radio (capability-gated).

## Watchface / file transfer (groups 0x1F-0x23)

- Dial data frame payload: `seq(u16 BE, from 1) | chunk | sum16(seq‖chunk)`;
  chunks 200 B (120 B if dial-info config bit1 set).
- Dial start payload: `fontPos | isCustom | RGB(FFFFFF) [| replacePicPos]`.
- Finish payload: `fileLen(u32) | sum32(file)`.
- Status reply (group 0x20 key1): first 4 bytes BE int — `≥1000` ⇒ last-acked
  seq = code−1000; 2 = success; 1 = checksum fail; 3/4/5 = battery/charging/OOM.
- Dial info reply (group 0x20 key2) gives screen width/height, algorithm id,
  config bits, thumbnail support — **this is how we'll learn the real screen
  resolution of the unit** (resolves the 240×296 vs 410×502 conflict).
- Pixel format is 16 bpp RGB565 for algorithms 1/2; 8-bit palette for 3/4;
  algorithm 5 = opaque server-side "LH" conversion.
- Generic file send (group 0x22) uses the same machinery at 120-byte chunks —
  our likely path for pushing QR images / custom screens if the firmware
  accepts arbitrary files.

## OTA / platform detection

The app picks an OTA backend from discovered services + DIS name (plarmType):

| Type | Vendor | Trigger |
|---|---|---|
| 1 | Telink | service `00010203-…-1912` |
| 2 | Realtek | device name contains `RTKBEEIEEEDATALIST` |
| 3 | Beken | `2a2a` hex contains `89ABCDEF` |
| 4/8 | OnMicro | name contains `ONMICRO` / `ONMICRO2` |
| 5 | Yichip | service `0000ffff` |
| 6 | PHY | service `5833ff01-…` |
| 7 | Jieli | service `0000ae00` |

Service discovery alone identifies 5 of 8 — zero writes needed.

## Open questions for live testing

1. Does the LJ737(D) advertise MSD company `0x050B` and the `6e401301` service?
2. What does dial-info report for width/height → real screen resolution?
3. Does it report a classic MAC (dual-mode → calls/audio possible)?
4. Does the watch accept a `0xCD` pair + time-sync from a plain BLE client?
5. Does notification push need the enable-bitmask (key 0x07) written first?
