# Live protocol validation — LJ737(D) (2026-12-14, evening session)

Evidence label: **live**. All byte sequences below were captured from real
watch traffic (writes from our tooling + notify responses) unless marked
otherwise. No risky writes performed: only pair/bind/settings/time/queries.

## Confirmed device facts

| Fact | Value | Source |
|---|---|---|
| Screen resolution | **240×296** | dial-info response, live |
| Dial algorithm | **2** | dial-info response, live |
| LCD code | `P36` | dial-info + fw-code responses |
| Board string | `LJ736` | dial-info response |
| Firmware project code | **`YZL3252`** | fw-code response (group 0x1A key 0x14) |
| Firmware revision | `V26281` | DIS 0x2A26 |
| Hardware revision | `LJ736_MB_V2.3` | DIS 0x2A27 |
| SoC | JieLi AC695N, fw `V300` built 2020-11-16 | BLE adv string |
| Watch MAC == BLE MAC | yes, same address echoed by key 0x0A query | live |

## Frame formats confirmed live

### Requests (phone→watch): `CD len16BE cmd 01 key plen16BE payload`
len counts bytes after the len field (`5 + plen`). Multi-packet writes split
at 20 bytes with no re-framing.

### ACKs (watch→phone): `DC len16BE cmd key 00 echo_len status`
8 bytes total; `echo_len` == total byte length of the request frame being
ACKed (validated across 10+ captures: pair plen1→09, time plen4→0c,
enable-push plen11→13, notification plen21→1d/25→21, 0x1A queries plen0→08).
`status` 0x01 accompanies accepted commands. **No version byte in ACKs.**

### Data responses (watch→phone): `CD`-framed like requests
They arrive on the notify channel split into 20-byte BLE chunks and must be
reassembled. Examples captured live:

- dial-info (cmd 0x20 key 0x02):
  payload `0000 | 00f0(240) | 0128(296) | 03 "P36" | 05 "LJ736" | 00 | 02(algo) | fffe | 01 | 00000000`
- MAC (0x1A key 0x0A): payload = 6 raw MAC bytes, same as BLE address
- fw-code (0x1A key 0x14): `07 "YZL3252" | 03 "P36" | 62f2 | 0001 | zeros`
- key 0x01 response payload `99 55 08 21` — unknown encoding (epoch-ish?), open

Observed ordering: the 0xDC ACK arrives first, then the CD data response.

## Commands validated live

| Command | Result |
|---|---|
| pair (0x12/0x0A val 0x02) | ACK, required opener |
| bind (short frame `CD 00 02 13 01`) | ACK `dc...1301...` — accepted |
| time-sync (0x12/0x01) | ACK; watch showed correct time after |
| phone-type android (0x12/0xFF) | ACK |
| find-watch (0x12/0x0B) | **watch vibrates** — user confirmed |
| enable-all-push (0x12/0x07, 11×01) | ACK |
| notification push (0x12/0x12) | ACK but **never displays** — open problem |
| dial-info query (0x20/0x02) | full data response |
| info queries (0x1A keys 01/02/0A/14) | data responses as above |

## Open problem: notifications ACK but don't display

Everything matches the reference implementation (openwatch-LY736D), so the
gate is firmware-side. Hypotheses, ranked:

1. **Classic-BT link required.** JieLi firmware is documented to gate BLE
   features until the BR/EDR link is up ("先连 BLE 再连 EDR" pattern; some
   firmwares even hide the ae00 service). The music menu similarly produced
   zero BLE traffic — both features are probably phone-link-gated.
   Test: pair classic from the phone, then push a notification.
2. Notifications only pop when the screen is asleep (wake-on-notification).
   Test: push with screen off.
3. An additional per-app enable toggle exists upstream (the stock app writes
   switches when you toggle UI options). Needs HCI snoop capture of the
   stock app for ground truth.

## Open problem: music control silent on BLE

Zero notify traffic when pressing music keys in the watch's music menu.
Strong evidence points to **AVRCP over classic BT** as the real transport
(the AC695N is a BT-audio chip with full A2DP/AVRCP/HFP; implementing media
control twice would be redundant). Implication for the companion: music
control may need zero custom code on Android — it falls out of the standard
media session once the watch is classically paired. The 0x1C key events from
static analysis may belong to non-audio FitPro variants. Verify via HCI
capture and/or classic pairing.

## RCSP (ae00) is auth-gated

`FE DC BA 02 00 00 03 EF` (GET_TARGET_INFO, dialect of openwearota) gets no
response. Public research says unauthenticated devices silently ignore RCSP.
Irrelevant for companion-first goals (RCSP is OTA-only here). If ever needed:
extract link key from the OEM app (`setLinkKey`) — note VES-JL-2026-001 says
it is class-static.

## Recovery-path update (lowers long-term risk)

Public JieLi docs confirm AC695N supports **USB forced-download recovery**
(exposes as `Bxxx UBOOT1.00 USB Device`) — requires access to USB test pads
inside the case (Quarkslab found DP/DM pads on a sibling watch). Firmware
replacement is less suicidal than assumed, but remains a long-term horizon.

## BlueZ operational playbook (for anyone reproducing this)

1. Dual-mode confuses BlueZ: `sudo btmgmt -i hci0 power off && sudo btmgmt
   -i hci0 bredr off && sudo btmgmt -i hci0 power on` makes LE deterministic.
   Re-enable after with `bredr on` the same way.
2. With BR/EDR on, force the LE bearer via ConnectProfile (handled
   automatically by `tools/ble_probe.py connect_le`).
3. The watch stops advertising when the screen sleeps — keep it awake.
4. After factory reset the watch accepts LE connections immediately; a stale
   bond makes it ignore unknown centrals.

## Evening addendum — Gadgetbridge source cross-validation

Fetched `FitProDeviceSupport.java` + `FitProConstants.java` (AGPL — facts
extracted, no code copied). Key outcomes:

1. **Our notification format is correct.** GB sends `[icon,0,0]+utf8` with
   optional sender/subject/body concatenation. Display failure is firmware
   gating, not format — upstream GB issue #2688 documents the same
   "ACK-but-no-display" on some FitPro variants with no client-side fix.
   Classic-link gate remains the prime suspect.
2. Full stock init order extracted — includes many `0x1A` queries we now know
   (0x0A MAC, 0x0C, 0x01, 0x0F, 0x10 HW info) plus mandatory **200ms+ write
   spacing** (band crashes/drains otherwise). Our tooling already paces
   slower than this.
3. Weather format confirmed: key `0x20` payload `[minC, maxC, condition, unit]`.
4. Complete constant table merged into `protocol/xfkj-cd.yaml` under
   `gadgetbridge_crossref`.
5. Music keys group `0x1C` reconfirmed: back=0x0A play/pause=0x0B fwd=0x0C —
   but still expected to be AVRCP-only on this audio-capable board.
6. `CMD_GROUP_BIND` in GB is `0x14` (unbind=0x00) — distinct from the `0x13`
   short-bind we validated; both exist in the protocol.
