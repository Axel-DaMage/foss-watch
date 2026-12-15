# Companion app architecture brief (2026-12-14)

Status: design locked at architecture level; implementation starts after the
first HCI capture lands. Target: Moto G86 Power 5G, stock Android 16, no root.

## Confirmed device facts the design assumes

- BLE data channel: service `6e401301-…-dcca9d`, write `6e400002` (with-response),
  notify `6e400003` (+ silent secondary `6e400004`), XFKJ `0xCD` framing,
  responses need 20-byte reassembly; ACKs are 8-byte `0xDC` frames.
- Classic BT audio is a first-class citizen: A2DP sink + AVRCP + HFP. Media
  keys and call audio are expected to ride AVRCP/HFP automatically once the
  phone is classically paired — Android routes AVRCP passthrough into the
  active MediaSession with zero app code.
- Dual-link architecture: BLE (app data) + BR/EDR (audio) coexist; production
  pairing flow must handle both.

## Stack decisions

- **BLE: Kable** (`com.juul.kable`, Apache-2.0) — coroutines-first, the 2026
  default for new Kotlin projects (Meshtastic migrated to it). Fallback: raw
  BluetoothGatt behind the same `WatchTransport` interface if write-quirks
  demand it (the watch needs paced writes, 20-byte chunking, response=True).
- **UI: Jetpack Compose + Material 3**; single-process app.
- **Build:** Kotlin 2.x, Gradle KTS + version catalog, `minSdk 26`,
  targetSdk latest; deps: lifecycle-service, compose-bom, work-runtime,
  datastore-preferences, kable-core, timber, kotlinx-serialization.
- **License hygiene:** MIT for our code. Gadgetbridge is AGPL — read for
  patterns, never copy. DT78-App-Android is MIT — adaptable with attribution.

## Connection reliability architecture

- Foreground service type `connectedDevice` (not in Android 15/16 boot ban
  list) — legal `BOOT_COMPLETED` restart.
- **CompanionDeviceManager as the primary association path**: grants
  background/data/FGS exemptions without the battery-optimization dialog,
  plus `onDeviceAppeared()` as the cleanest reconnect trigger.
- Reconnect state machine: Disconnected → Scanning → Connecting → Discovering
  → Ready → Reconnecting (1s→60s exponential backoff + jitter). Always
  `gatt.close()` before reconnect.
- On connect: MTU request (~200-517 range to probe), enable notify on
  `6e400003` + battery `0x2A19`, then handshake in stock order:
  pair → phone-type → time-sync → step-goal → enable-push(11 bytes) → language.
- No protocol keepalive needed (validated: stock app only re-syncs time
  periodically, ~6h).

## Feature layers

### Media (user priority #1)
- Outbound control: `MediaSessionManager.getActiveSessions(nlsComponent)` →
  first `MediaController` → `transportControls.play/pause/skipToNext/…` —
  works with Tidal, Musicolet, Spotify, YT Music.
- Metadata: `controller.metadata` + `playbackState` (+ callbacks) — available
  because the NotificationListenerService is enabled anyway (free permission).
- Inbound: AVRCP handles watch keys automatically. Dedupe rule: ignore any
  BLE 0x1C music frames when a classic AVRCP link is up.
- If the watch renders AVRCP-browsed metadata by itself, nothing to push;
  otherwise a metadata push format needs to be reverse-engineered (open).

### Notifications
- `NotificationListenerService` per DT78-App-Android pattern; per-app filters
  stored in DataStore; icon mapping table already in `xfkj_cd.NOTIFICATION_ICONS`.
- OPEN BLOCKER: display gating — see issue #1. Implementation proceeds with
  the pipeline; the gate resolution is a device-side experiment.
- Defensive: `requestRebind()` on reconnects.

### Calls
- Detection via NLS dialer notification or `READ_PHONE_STATE`.
- Answer/reject: `TelecomManager.acceptRingingCall()/endCall()` with
  `ANSWER_PHONE_CALLS` (deprecated-but-working; F-Droid-first avoids Play
  declaration issues). InCallService migration later.

### Health/sport data
- Unexplored protocol area (group 0x15/0x05). Needs HCI capture + live
  measurement sessions. Health Connect export is a later opt-in.

## Permissions (targetSdk 36)

`BLUETOOTH_SCAN`(neverForLocation), `BLUETOOTH_CONNECT`, `FOREGROUND_SERVICE`,
`FOREGROUND_SERVICE_CONNECTED_DEVICE`, `POST_NOTIFICATIONS`,
`RECEIVE_BOOT_COMPLETED`, `REQUEST_COMPANION_*` (×3), `ANSWER_PHONE_CALLS`,
`READ_PHONE_STATE`; legacy `BLUETOOTH`/`ADMIN`/`ACCESS_FINE_LOCATION` with
`maxSdkVersion=30`. No location, no cloud, no accounts.

## Phasing (maps to ROADMAP Phase 2)

1. Skeleton + transport: CDM association, Kable connect to `6e401301`, FGS,
   reconnect machine, packet codec ported from `tools/xfkj_cd.py` (Kotlin),
   time-sync + battery + find-watch as smoke tests.
2. Notifications + media: NLS pipeline, MediaController control+metadata,
   dedupe logic.
3. Calls + polish: Telecom integration, boot restore, onboarding screens,
   connection-health screen.
4. Personalization: watchface pipeline (format fully documented, algorithm 2,
   240×296), QR/image/text push experiments — depends on solving the display
   gating first.

## Reference implementations to mine

- openwatch-LY736D (MIT, same mainboard) — transport choreography, watchface format
- DT78-App-Android (MIT, local copy) — NLS/FGS/boot patterns
- Meshtastic-Android — production Kable+CDM+Compose
- BPM-Coach — clean-room LaxasFit frame parser (frame reassembly patterns)
