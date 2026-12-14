# Contributing to foss-watch

Thanks for helping make budget wearables more open.

## Ground rules

- Work only on devices you own or are authorized to inspect.
- Do not submit personal device addresses, pairing keys, health data, notifications,
  contacts, phone identifiers, credentials, or cloud tokens.
- Redact or synthesize captures before publishing. Prefer small annotated hex excerpts
  over full HCI logs when the full log may contain personal data.
- Do not submit proprietary firmware blobs, paid watchface packs, or copyrighted vendor
  resources unless redistribution rights are explicit.
- Write issues, pull requests, commits, and public documentation in English.

## Development workflow

- `main` is the stable public branch.
- `development` is the integration branch.
- Feature work happens in focused branches such as `feat/ble-protocol-decoder` or
  `docs/lj737-hardware-notes`.
- Use Conventional Commit subjects, for example `docs: add initial LJ737 recon` or
  `feat(tools): add BLE service probe`.

## Verification

```bash
uv sync
make check
```

For documentation-only changes, run at minimum:

```bash
make lint
```

## Evidence quality

Every protocol claim should carry one of these labels:

- **Verified** — observed on the target device or in a capture tied to an experiment.
- **Static** — recovered from source/decompilation but not yet observed on-device.
- **Community** — reported by a third-party source; link it.
- **Hypothesis** — plausible but unproven; keep it out of stable protocol tables.

