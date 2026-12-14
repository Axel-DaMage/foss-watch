# Threat model and privacy posture

## Assets

- Pairing/bonding material and BLE link keys
- Private notifications, contacts, call metadata, health and activity data
- Device identifiers that can track the owner over time
- Firmware integrity and availability of the watch
- Android phone integrity and permissions

## Primary risks

1. **Accidental public leakage** through captures, logs, screenshots, APK analysis output,
   or documentation containing addresses and personal data.
2. **Malicious or accidental firmware corruption** through OTA/DFU writes.
3. **Third-party cloud exposure** from vendor apps with broad permissions.
4. **Over-privileged companion app** becoming a local surveillance surface.
5. **Supply-chain risk** from reverse-engineering tools, APK mirrors, firmware downloads,
   and dependencies.

## Mitigations

- Artifacts, captures, `.env`, local notes, and vendor blobs are gitignored.
- Published examples use placeholders; packet excerpts are minimized and redacted.
- Tooling is read-first; write and DFU operations require explicit intent.
- Reference APKs are hash-verified when a publisher hash is available.
- The companion app is designed cloudless and permission-minimized.
- Health measurements are treated as non-medical estimates.

## Capture redaction baseline

Before a capture can be shared publicly, remove or replace:

- full MAC addresses and resolvable private addresses
- phone/watch names containing owner identity
- notification text, contact names, call numbers, message bodies
- location coordinates, Wi-Fi identifiers, account IDs
- pairing/bonding exchanges, keys, nonces that can authenticate future sessions

Prefer publishing small decoded tables with timestamps relativized and identifiers replaced
by roles such as `phone`, `watch`, `peer-a`.
