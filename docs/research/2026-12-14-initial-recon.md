# Initial reconnaissance — 2026-12-14

## Scope

Local static analysis and public-source research. No device write operation has been
performed. No personal Bluetooth address is recorded in this file.

## Reference artifacts

| Artifact | Version | SHA-256 | Status |
|---|---:|---|---|
| Doufit Wear XAPK (`com.yue.smartwear.complex.android`) | 1.0.5 | `195e18e7d3cc4f53d1e9e03e7a54da6a4b62ac2f0c595bb6a99d6bc0bf27c252` | hash matches publisher page |
| Base APK inside XAPK | 1.0.5 | `d4f70c916b0dd0ed6f5f9d9a6711edf86253a4a4b24684e81dc9dc3c838d3933` | local extraction hash |

## APK facts from REA/JADX static analysis

Evidence label: **static** unless noted.

- Package: `com.yue.smartwear.complex.android`
- Version: `1.0.5` / versionCode `5`
- minSdk: 26
- targetSdk: 35
- Classes indexed by REA/JADX: 28,926
- Manifest components indexed: 270 total; 215 activities, 28 services, 14 receivers, 13 providers
- Relevant permissions include Bluetooth scan/connect/advertise, location, camera,
  contacts, phone state/calls, notifications, foreground service, media images,
  USB accessory, Bluetooth privileged, privileged phone state, and logs. Several are
  broad or privileged and should not be copied into the open companion unless necessary.
- The base APK contains multiple DEX files and no bundled `.so` files; architecture-specific
  native libraries are in the arm64 split.
- Native libraries in the arm64 split include `libRtkAesJni.so` (Realtek crypto/DFU),
  `libjl_ota_auth.so` (Jieli OTA authentication), `libzbar.so`, GIF/image libraries,
  analytics/ad/crash libraries, and vendor SDK support libraries.
- DEX strings/reference packages show multiple OTA families: Realtek `com.realsil.sdk.dfu`,
  Telink OTA, PHY OTA, Jieli OTA, and `xfkj.fitpro` code. This means the app is multi-platform;
  the presence of an SDK does **not** prove this exact watch uses that chipset.

## High-value static leads

1. `xfkj.fitpro` code strongly overlaps the FitPro/HiWatch/LAXASFIT ecosystem reported
   for LJ736/LJ737 devices.
2. Realtek DFU support may matter if the device exposes Realtek services such as
   `0000d0ff-3c17-d293-8e48-14fe2e4da212` or `00006287-3c17-d293-8e48-14fe2e4da212`.
3. Jieli OTA support may matter if the watch exposes Jieli OTA characteristics; the known
   Jieli flow has a mutual authentication handshake and must not be probed blindly.
4. `0000fee7-0000-1000-8000-00805f9b34fb` appears in strings. This UUID is a Bluetooth SIG
   member-assigned service associated with Tencent and is also seen on multiple fitness
   wearables. Its role here is unresolved until service discovery.
5. QR/zxing support is present, probably for scanning/pairing or sharing; it does not yet
   prove the watch can receive arbitrary QR images.

## DT78 open-source reference

Evidence label: **static/upstream open source**.

The DT78 app uses Nordic UART Service:

| Item | UUID |
|---|---|
| Service | `6e400001-b5a3-f393-e0a9-e50e24dcca9e` |
| Write from phone to watch (“RX” in Nordic naming) | `6e400002-b5a3-f393-e0a9-e50e24dcca9e` |
| Notifications from watch to phone (“TX” in Nordic naming) | `6e400003-b5a3-f393-e0a9-e50e24dcca9e` |

Packets commonly start with `0xAB`. Examples statically recovered from the MIT-licensed
DT78 source:

| Function | Hex/example |
|---|---|
| Find watch | `AB 00 03 FF 71 80` |
| Battery request | `AB 00 04 FF 91 80 01` |
| Time sync | `AB 00 0B FF 93 80 00 YYhi YYlo MM DD hh mm ss` |
| Steps request | `AB 00 09 FF 51 80 00 yy mm dd hh 00` |
| Sleep request | `AB 00 09 FF 52 80 00 yy mm dd hh 00` |
| End call | `AB 00 05 FF 72 80 02 02` |
| Camera remote enable/disable | `AB 00 04 FF 79 80 01/00` |
| Reset/watch display control family | `AB 00 04 FF 23 80 xx` — dangerous/unclear, do not probe casually |
| 12h format toggle | `AB 00 04 FF 7C 80 01/00` |
| Raise-to-wake toggle | `AB 00 04 FF 77 80 01/00` |
| Screen timeout/language-like selector | `AB 00 04 FF 7B 80 value` |

Music-control events in the reverse direction appear as a 7-byte packet with byte 4 = `0x99`;
byte 6 maps to play/pause/previous/next in the DT78 app. The app implements the action by root
keyevents, but the open companion should use Android Media Session APIs instead.

## Interpretation

The evidence points to a family of multi-protocol, multi-chip budget wearables. The most
important next step is not firmware flashing; it is fingerprinting the exact watch over BLE
and capturing stock-app behavior. Replacing the OS is a long-term stretch goal because it
requires bootloader/flash access and hardware drivers. A more realistic path is:

1. Open companion app controlling the stock firmware
2. Custom resources/watchfaces/images through discovered transfer protocols
3. Firmware patching only if a backup/recovery path exists
4. Full replacement only if the SoC and display/touch/BLE/power drivers become tractable

## Immediate next experiments

1. BLE scan: record advertised names, service UUIDs, manufacturer data shape, address type.
2. GATT enumeration: services, characteristics, properties, standard Device Information.
3. Android HCI snoop while performing one stock-app operation at a time: connect, time sync,
   battery read, notification, music control, watchface selection, weather.
4. Static extraction of active Doufit classes around scan filters and BLE command constructors.
5. Compare services against Gadgetbridge, DT78, OpenWear, RyzeWaveWatch, and FitPro research.
