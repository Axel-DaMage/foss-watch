# Android companion workspace

Planned direction: native Android, Kotlin-first, Jetpack Compose, local-only by default.

The implementation skeleton will be created after the first device fingerprint and the
initial product decisions are locked. The intended architecture is:

- `app/` — Compose UI, settings, device onboarding
- `core/ble/` — BLE transport, service discovery, packet codec boundaries
- `core/protocol/` — generated/handwritten packet models and validators
- `core/media/` — Media Session integration, metadata, volume and playback actions
- `core/notifications/` — user-controlled notification forwarding
- `core/automation/` — shortcuts, programmable actions, QR/text/animation jobs

Design constraints:

- No cloud account requirement
- No root requirement for core features
- Explicit permission explanations
- Android 16+ foreground-service and Bluetooth permission compatibility
- Safe read-first onboarding
