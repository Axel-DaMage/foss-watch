# foss-watch

Open research, reverse-engineering notes, protocol documentation, and companion
tooling for hackable budget smartwatches — starting with the LJ737(D) / LP747-family
watch commonly sold under names such as **Watch 10(X)** and paired with apps such
as **Doufit Wear**, **FitPro**, **HiWatch**, or **LAXASFIT**.

The project is local-first and privacy-preserving: your watch, your data, your rules.

> **Status: reconnaissance / R&D.** This repository does not yet flash firmware.
> The first milestone is a safe, read-oriented protocol map and an Android companion
> app foundation. Firmware modification is a later, high-risk milestone and will
> always be opt-in.

## Why this exists

Cheap smartwatches often ship with capable hardware but locked-down, cloud-heavy,
abandoned companion software. `foss-watch` documents what these devices already
speak over Bluetooth, builds safe open tooling around them, and only then explores
deeper customization such as resource injection or firmware replacement.

## Initial target

The first documented target is a family of watches identified in the field as:

- PCB/model family: `LJ737(D)`; related community reports mention `LJ736(D)` and `LP747`
- Marketing names: Watch 10(X), Ultra variants, S9 Pro, RB01, and similar clones
- Reported stock app: Doufit Wear (`com.yue.smartwear.complex.android`)
- Related apps: FitPro / HiWatch / LAXASFIT family
- Community-reported display for LJ737/JQ7011 devices: 2.01", 240×296
- Community-reported input: two physical buttons plus an encoder crown; exact input
  count varies by shell and must be verified per unit

There is conflicting marketing information for “Watch 10(X)” devices: some listings
describe a 2.06" AMOLED 410×502 model using WearPro. Treat those as separate until
the physical device is probed. The repository records evidence and uncertainty instead
of guessing.

## Goals

1. **Protocol documentation** — BLE GATT services, packet formats, pairing behavior,
   notification types, media control, watchface transfer, weather, time sync, and OTA paths.
2. **Research tooling** — local BLE scanner/prober, capture workflow, APK analysis notes,
   packet decoders, reproducible evidence bundles.
3. **Open Android companion** — Kotlin Android app targeting modern Android, with local
   control, media-session integration, notification forwarding, quick actions, QR/image
   transfer, watchface tooling, automation hooks, and no cloud dependency.
4. **Resource customization** — custom watchfaces, text/animations, QR screens, always-on
   style experiences within hardware and firmware constraints.
5. **Firmware research** — only after safe read-only reconnaissance, backup strategy, and
   a recovery plan. Full OS replacement is a long-term stretch goal, not a promise.

## Non-goals

- Medical-grade heart rate, blood pressure, SpO₂, or sleep measurement.
- Attacking devices you do not own or are not authorized to test.
- Committing private device addresses, pairing keys, personal health data, notifications,
  contacts, phone identifiers, or cloud credentials.
- Publishing proprietary firmware or copyrighted vendor resources unless redistribution
  rights are clear.

## Repository layout

```text
companion/          Android companion app workspace (design first, implementation next)
docs/               Research notes, hardware notes, roadmap, threat model
firmware/           Firmware research notes and future patches; no proprietary blobs
protocol/           Machine-readable and human-readable protocol notes
scripts/            Local development/research helper scripts
tests/              Python tool tests
tools/              Python BLE and reverse-engineering utilities
artifacts/          Local-only APKs, firmware dumps, evidence bundles (gitignored)
```

## Quick start: research tooling

Requirements: Linux with Bluetooth, Python 3.10+, and [`uv`](https://docs.astral.sh/uv/).

```bash
uv sync

# Scan without printing full addresses by default:
uv run python tools/ble_probe.py scan

# Show full addresses only when you need them locally:
uv run python tools/ble_probe.py scan --show-addresses

# After copying .env.example to .env or exporting the address in your shell:
export WATCH_ADDRESS='00:11:22:33:44:55'   # example only; use your own locally
uv run python tools/ble_probe.py services --address "$WATCH_ADDRESS"
```

The probe is read-oriented by default. Packet writing exists only behind the explicit
`write` command and requires `--yes`. Do not write OTA/DFU commands unless you have a
capture, a known-good image, a recovery plan, and explicit approval for that experiment.

```bash
# Print a known-protocol packet as hex (no radio traffic):
uv run python tools/ble_probe.py encode pair
uv run python tools/ble_probe.py encode time-sync
uv run python tools/ble_probe.py encode notification --app-id 1 --text "hello"
```

Protocol notes live in `protocol/`: `xfkj-cd.yaml` documents the 0xCD-frame
FitPro-family protocol recovered from static analysis of Doufit Wear (see
`docs/research/2026-12-14-doufit-static-analysis.md`); `dt78-nus.yaml` is the
open-source DT78 reference baseline.

## Reference artifacts

Doufit Wear 1.0.5 was downloaded as a reference XAPK and hash-verified against the
published SHA-256:

```text
195e18e7d3cc4f53d1e9e03e7a54da6a4b62ac2f0c595bb6a99d6bc0bf27c252
```

Vendor APKs, decompiled output, captures, and REA evidence bundles are kept under
`artifacts/` locally and are not committed.

## Safety and legal posture

Work only on hardware you own or are authorized to inspect. Prefer passive capture and
read-only enumeration before any write. Assume OTA/DFU operations can brick the device.
Keep backups, document every experiment, and never commit personal data.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Security-sensitive reports are covered in
[SECURITY.md](SECURITY.md). Agent and automation rules are in [AGENTS.md](AGENTS.md).

## License

MIT — see [LICENSE](LICENSE).
