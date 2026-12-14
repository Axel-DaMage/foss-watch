# foss-watch roadmap

## Phase 0 — Reconnaissance and safety foundation

- [x] Public repository skeleton with privacy guardrails
- [x] Local reverse-engineering toolchain: REA, jadx, apktool, Android platform tools
- [x] Hash-verified Doufit Wear 1.0.5 reference artifact
- [ ] Baseline BLE advertisement/service enumeration of the target watch
- [ ] Android HCI snoop capture of normal Doufit Wear operations
- [ ] Hardware identity confirmation: screen resolution, SoC, flash, sensors, buttons, NFC

## Phase 1 — Protocol map and passive interoperability

- [ ] GATT service/characteristic inventory for the exact target unit
- [ ] Compare observed services with DT78/FitPro/Realtek/JieLi/Telink protocol families
- [ ] Decode time sync, battery, notification, find-watch, health sync, music control
- [ ] Packet encoder/decoder library with tests
- [ ] Safe CLI actions: scan, enumerate, time sync, find watch, battery read

## Phase 2 — Open Android companion MVP

- [ ] Kotlin/Compose app skeleton targeting modern Android
- [ ] BLE connection lifecycle with foreground service and reconnect logic
- [ ] Notification forwarding with per-app controls
- [ ] Media Session control and metadata forwarding
- [ ] Local settings/database, no cloud account
- [ ] Android 16 compatibility audit: permissions, foreground service types, background limits

## Phase 3 — Personalization layer

- [ ] Custom watchface transfer pipeline
- [ ] QR/image upload pipeline
- [ ] Text/animation display experiments
- [ ] Button/crown shortcut mapping and event detection
- [ ] Easter eggs and programmable automation hooks
- [ ] NFC capability verification and feature design if present

## Phase 4 — Firmware and OS research

- [ ] Determine exact SoC and memory map
- [ ] Identify OTA format, signing/authentication, rollback behavior
- [ ] Acquire a backup/firmware sample through lawful non-destructive means if possible
- [ ] Emulate or diff stock firmware resources
- [ ] Resource-level customization before any code patch
- [ ] Only then evaluate firmware patching or full replacement feasibility

## Explicitly unresolved

- Whether this exact unit is really an LJ737/JQ7011 device, an LP747 derivative, or a
  different “Watch 10(X)” shell using another platform
- Whether the claimed NFC is a real NFC radio, a passive card emulator, or marketing-only
- Whether music playback is control-only, audio-rendering through the watch speaker,
  local file playback, or a combination
- Whether the four inputs are independent GPIO buttons, crown encoder events, or a mixture
