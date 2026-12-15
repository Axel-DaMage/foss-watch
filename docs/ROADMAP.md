# foss-watch roadmap

## Phase 0 — Reconnaissance and safety foundation

- [x] Public repository skeleton with privacy guardrails
- [x] Local reverse-engineering toolchain: REA, jadx, apktool, Android platform tools
- [x] Hash-verified Doufit Wear 1.0.5 reference artifact
- [x] Baseline BLE advertisement/service enumeration of the target watch — done 2026-12-14, see docs/research/2026-12-14-live-fingerprint.md
- [ ] Android HCI snoop capture of normal Doufit Wear operations
- [~] Hardware identity confirmation: SoC JieLi AC695N confirmed, screen 240×296 algo 2 confirmed, board LJ736_MB_V2.3, fw YZL3252/V26281 — flash/sensors/buttons/NFC still open

## Phase 1 — Protocol map and passive interoperability

- [x] GATT service/characteristic inventory — 7 services captured live
- [x] Compared: XFKJ/FitPro UART + JieLi RCSP ae00 + Tencent fee7 + unknown 3802 — see live-protocol-validation
- [~] Decoded live: time sync, battery (0x180F), find-watch (vibrates), dial/info queries, push-switch map, day-summary fetch, vendor init choreography + classic-bond flow — notification display still gated (issue #1), music keys confirmed BLE 0x1C vendor-side (issue #2), health sync parsers implemented
- [x] tools/xfkj_cd.py encoder/decoder + XfkjDcAck + Reassembler + phone-side ack builder + sport/sleep/hr-history parsers, 64 tests passing
- [x] tools/ble_probe.py scan/services/listen/fingerprint/write with connect_le dual-mode workaround — validated live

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
