# foss-watch — Agent Instructions

Open, local-first smartwatch research project. Python research tooling now; Android
companion later. Public repository. MIT license.

## Critical privacy rule

This repository is public. Never commit or paste into public docs/issues/PRs:

- Real Bluetooth MAC addresses of the owner's watch, phone, earbuds, or accessories
- IP addresses, Wi-Fi SSIDs/BSSIDs, precise location, Android serials/IMEIs, account IDs
- BLE pairing keys, bonds, authentication material, cloud tokens, cookies, credentials
- Personal notifications, messages, contacts, call logs, calendar data, health history
- Raw HCI/BLE captures that may contain any of the above
- Local absolute paths outside the project when they reveal the owner's identity

Use placeholders in committed examples: `00:11:22:33:44:55`, `WATCH_ADDRESS`,
`PHONE_SERIAL`, `example.local`. Put real values only in `.env` or files under
`local-docs/` / `artifacts/`; those paths are gitignored. Before committing, run
`git diff --cached` and inspect for accidental identifiers.

## Branching and identity

- `main`: stable public branch.
- `development`: integration branch.
- Feature branches: `feat/...`, `fix/...`, `docs/...`, `research/...`.
- Public issues, PRs, commits, and docs are written in English.
- Commits use Conventional Commit subjects.
- Commit author identity must remain the human operator configured in the environment;
  do not replace it with an agent identity. AI disclosure trailers may be appended when
  required by the operator's global instructions.

## Current commands

```bash
uv sync                         # install Python research dependencies
make check                      # compile + lint + tests
make lint                       # Ruff check
uv run python tools/ble_probe.py scan
uv run python tools/ble_probe.py scan --show-addresses
uv run python tools/ble_probe.py services --address "$WATCH_ADDRESS"
./scripts/rea --help             # REA CLI wrapper with local jadx-headless-mcp config
```

Local vendor tools live in `tools/vendor/` and are gitignored through `artifacts` or
explicit binary ignores where applicable. Do not commit downloaded binaries.

## Evidence model

Protocol and hardware claims must be labeled:

- `verified`: observed on the target device in a reproducible experiment
- `static`: recovered from source code, decompilation, or vendor SDK artifacts
- `community`: public third-party report with link
- `hypothesis`: unproven inference

Never promote `static`, `community`, or `hypothesis` claims to `verified` without a
device experiment or capture. Keep the evidence source and date near the claim.

## Hardware safety workflow

1. Passive reconnaissance first: advertisements, service discovery, read-only standard
   characteristics, Android HCI snoop/logcat captures.
2. Before writing any command, identify service/characteristic direction and expected
   response. Prefer known benign commands such as find-watch or time sync.
3. Never send reset, firmware-update, OTA/DFU, flash-erase, or unknown write commands
   without an explicit experiment plan, backup/recovery path, and operator approval.
4. Capture before, during, and after each experiment. Record packet hex, direction,
   timestamps, watch reaction, and recovery steps.
5. If behavior becomes unstable, stop writes, disconnect, let the watch reboot/idle,
   and document state before further action.

## Android companion direction

The intended companion is native Android, Kotlin-first, Jetpack Compose, targeting
modern Android (Android 16/API 36 or newer when stable SDKs are available) while keeping
a practical minimum SDK for the owner's phone. Core integrations to design around:

- BLE foreground service and reconnect/backoff logic
- Notification Listener for user-selected app forwarding
- Media Session / MediaController for play/pause/next/previous/volume/metadata
- Health Connect where appropriate, with explicit user consent
- Quick Settings tiles, shortcuts, widgets, and automation intents
- Local database/export; no cloud dependency by default

Do not introduce root-only features as the primary path. Root-only experiments may be
documented separately, but the app must remain useful on unrooted Android.

## Reverse-engineering boundaries

- Static APK analysis is allowed for interoperability research on artifacts obtained
  by the operator.
- Do not commit vendor APKs, split APKs, decompiled proprietary source trees, firmware
  blobs, or paid resources.
- Commit only original notes, original diagrams, packet tables, small factual excerpts
  necessary for interoperability, and links to upstream open-source references.
- REA evidence bundles are local artifacts unless explicitly redacted and reviewed.

## Project style

- Prefer small, testable tools over monoliths.
- Python CLI code must be type-aware, Ruff-clean, and safe by default.
- Public documentation should be direct and concise; mark unknowns explicitly.
- Do not create a false impression that full OS replacement is already possible. It is
  a stretch goal requiring firmware access, SoC/display/touch/BLE driver knowledge,
  power management, and recovery mechanisms.
