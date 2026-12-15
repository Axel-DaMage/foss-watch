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

## Late-evening live session (watch in timer mode, BR/EDR toggled)

### Config fingerprint — 0x1A query responses (all ACKed, decoded)

| Key | Meaning | Live payload | Decoded |
|-----|---------|--------------|---------|
| 0x01 | config word | `99550821` | 4-byte bitmap (const) |
| 0x03 | long-sit | `0000140004081600` | disabled; threshold-index 4? start 08:00 end 22:00 (0x16=22h) |
| 0x06 | vibrations | `0000000100000001` | 8 bytes, two categories ON |
| 0x07 | raise-to-wake | `0001e00528` | **disabled**; window 08:00-22:00 |
| 0x09 | DND | `00052801e0` | **disabled**; window 22:00-08:00 |
| 0x0D | contacts | `0008` | 8 slots |
| 0x14 | fw code | `07"YZL3252" 03"P36" + 10xu16` | TLV + version table |
| 0x02/0x08/0x0C/0x0F/0x10 | — | ACK only, no data | keys may need different query group |

Schedule responses use the same 5-byte `[enabled, start_min16, end_min16]`
layout as the write commands — `ScheduleState` decoder added to xfkj_cd.py.

### Group 0x17 (MSG_PUSH_SWITCH) confirmed live

All probed keys (0x00, 0x01, 0x02) returned `0xDC` ACKs — the group exists and
accepts writes. Its role in enabling notification display is still unknown;
sending it did not make a notification appear.

### Notification display — status

ACK'd reliably every time (echo_len matches request size). Never displayed.
New hypothesis from this session: **the watch was in timer/stopwatch mode the
whole time — notification popups may be suppressed during activity/timer
screens**. Must retest from watchface home screen. Classic-link gate remains
the alternative suspect (upstream GB issue documents identical symptom).

### 4a02 / 6e400004 probes

Three write patterns to `4a02` (0x00, 0x01, RCSP-target-info) and a write to
`6e400004`: zero responses, zero notifies. `4a02` emitted one empty notify
after pair in a previous session only. Both channels appear dormant until
some external trigger.

### BR/EDR state notes

- `pair` while LE-connected → LE SMP pairing attempt → `AuthenticationFailed`
  (watch rejects LE bonding outright — expected, no-pairing design).
- `ConnectProfile` with classic profile UUIDs → `br-connection-page-timeout`
  (A2DP sink) / `ProfileUnavailable` (HFP/AVRCP). The watch does not answer
  BR/EDR pages in this state — classic side is non-pageable when it already
  holds (or recently held) an LE link, or outside a pairing window.
- A transient `0000e7fe` UUID appeared in BlueZ's merged device object after
  the failed pair — artifact of SDP merging, NOT a real LE service.

## Watchface pipeline — implemented offline

Ported the capture-validated conversion from openwatch-LY736D into
`tools/watchface.py` (Python, 9 new tests). Key corrections vs. the static
analysis: dial chunks carry NO per-chunk checksum (only the final whole-file
sum32 in FINISH), START payload is `[source_type, 00, ff, ff, ff]` (0x04 custom
photo), and chunks carry 202 data bytes. The font binary is the only missing
asset — extraction guide in docs/guides/watchface-font-extraction.md.
openwatch-LY736D warns of an unresolved black-render edge case needing one
more live-capture comparison.

## Vendor source extraction (jadx-doufit, xfkj.fitpro.*) — MAJOR findings

### Classic-link bonding choreography (resolves architecture question)

`BaseReceiveData.SetInfoByKey()` — when the watch answers query key `0x1A/0x0A`
with its MAC, the stock app saves it as `classicMac` and 3 SECONDS LATER calls
`BRConnectUtils.startBondBR()`, which bonds the BR/EDR side of the same MAC
via `BleUtils.checkAndBondDeviceBR()`. So the stock flow is:

1. BLE connect + service discovery
2. App-init handshake (pair, time sync, etc.)
3. Query `0x1A/0x0A` → watch replies with its own MAC
4. App bonds BR/EDR to that same MAC (system pairing dialog may appear once)
5. From then on, watch considers the phone "fully connected" — BLE for data,
   BR/EDR for audio/calls/AVRCP

This explains why notifications don't display for us: we never completed the
classic bond. The watch very likely gates message display (and music control)
on the classic link state. PC-side bonding failed because the watch only
accepts BR/EDR pairing in a window — possibly triggered by having an active
BLE link plus having recently answered the MAC query, or the bond must be
initiated while the BLE link is up (the watch may use the BLE link presence
as the authorization signal for the classic bond).

### 0x1A query-response key map (from vendor BaseReceiveData)

| key | meaning |
|-----|---------|
| 0x01 | user info |
| 0x02 | steps target |
| 0x03 | long-sit settings |
| 0x04 | **push switch states** (per-app notification toggles, up to 20 bytes) |
| 0x05 | sleep switch |
| 0x06 | switch set |
| 0x07 | bright screen (raise-to-wake) |
| 0x08 | heart-rate auto |
| 0x09 | DND |
| 0x0A | MAC (triggers classic bonding in stock app) |
| 0x0C | classic name code |
| 0x0D | contract number info |
| 0x0E | broadcast (what=14) |
| 0x0F | temperature unit |
| 0x10 | hardware info (parseHardInfo: led name etc.) |
| 0x11 | target sport time |
| 0x12 | target stand |
| 0x13 | **classic bluetooth NAME** — the name the watch advertises on BR/EDR |
| 0x14 | product pic info |

CRITICAL: we never queried 0x04 (push switches) live! If the per-app switches
are off by default after factory reset, notifications ACK but don't display.
Next session must query 0x1A/0x04 and 0x1A/0x13 (classic name).

### Notification push — vendor format identical to ours

`SendData.getSendPushRemindValue(1, payload)` → group 0x12 key 0x12,
payload `[icon, 0, 0] + utf8(text)`. Byte-identical to what we sent.
Display failure is therefore NOT a payload-format issue. The gate is the
classic bond and/or per-app push switches.

### SPP channel is voice-chat only

`SPPMannager` uses classic SPP for the voice-chat feature (sync user info on
connect), not for notifications. Not needed for the companion MVP.

### Other SendData constants of note

- group 0x12 key 0x0B = find-me (z ? 1 : 0) — matches our find_watch
- group 0x12 key 0x0C/0x0D/0x0E = camera-related toggles
- group 0x15 key 0x01/0x06/0x0D = sport data requests
- getSynContractValue: group 0x12 key 0x13 = sync contacts!
- getDeleteContractValue: key 0x17 = delete contacts
- getSOSContractValue: key 0x25 (37) = SOS contact
- getWeatherInfoValue: key 0x20 weather; key for weather2 =
  PBSmartBandCommandIdSettingKeyWeather2 (need to resolve value)

## Vendor init sequence (BaseLeService.onServicesDiscovered + deviceVersion read)

After BLE connect + service discovery + reading the firmware-revision char, the
stock app fires this exact command order:

1. `syncTime` — sent TWICE (SDKCmdMannager.synchronTime() twice in a row)
2. `0x1A/0x0C` — query classic BT name code
3. `setLanguage(locale)` — group 0x12 key 0x15
4. `phoneType` — group 0x12 key 0xFF
5. `0x1A/0x0F` — query temperature unit
6. `0x1A/0x10` — query hardware info
7. `0x1A/0x11` — query target sport time
8. `0x1A/0x14` — query product info
9. `setUinfoValue` — write user profile (group 0x12 key 0x04)
10. `setStepValue` — write step goal (group 0x12 key 0x03)
11. `getSportKeyDayGet(true)` — request day-summary realtime data
12. `0x1A/0x0A` — query classic MAC → **3s later bonds BR/EDR**

Then, if feature bit 14 (show_clock_dial) is set: read dial-clock info.

Also on connect: battery read + battery-notify enable + real-time-step enable
(`getTurnOnRealTimeStep`) are fired when the battery char is first read.

`pair()` is written as the very first command during service setup with the
Chinese comment "android bluetooth no-pairing" — confirming no LE bonding.

## Software revision = feature bitmap (27 chars, one per feature)

From BaseLeService parsing of deviceFunctionUUID — positions are decimal digit
characters, each feature 0/1 (or small int):

| pos | feature |
|-----|---------|
| 0 | show_ota |
| 1 | show_battery |
| 2 | show_heart |
| 3 | show_blood |
| 4 | show_spo |
| 5 | show_sleep |
| 7 | show_distance |
| 8 | show_wxsport |
| 9 | show_voice |
| 10 | default_open_call |
| 11 | show_syncontract (contacts sync) |
| 12 | show_temp |
| 13 | show_weather |
| 14 | show_clock_dial (custom watchfaces!) |
| 15 | show_more_notifi |
| 16 | show_adv |

Positions 6 and 17-26 are used by newer firmware for additional features.

## getReturnAck — the phone also ACKs the watch

`SendData.getReturnAck(group, key2bytes)` builds `DC 00 05 <group> 01 <k0> <k1> 01`
— matching the observed 0xDC frame shape. ACKs are bidirectional: the watch
ACKs phone commands AND the phone must ACK certain watch-initiated frames
(e.g. sports data chunks, per Gadgetbridge sendAck usage). This explains the
`1` status byte and the echo fields.

## Complete vendor command table (SendData.java full extraction)

Short-form frames `CD 00 02 <group> <key>` (no version/payload-len):
- `CD 00 02 13 01` = bind (getIsBingding true); `CD 00 02 14 01` = unbind
- `CD 00 02 18 01` = dump ALL settings + reminders (getDeviceSetInfo 1)
- `CD 00 02 19 01` = read alarm data from device (getDeviceSetInfo 2)
- `CD 00 02 1D 01` = factory reset (getResetDevice) — DANGEROUS

Group 0x12 keys (getProtocol standard frames):
- 0x01 time-sync packed u32BE — matches ours exactly
- 0x02 alarms: 5-byte u40 entries = weekday_mask(0-6) | slot_num(11-13) |
  minute(14-19) | hour(20-24) | day(25-29) | month(30-33) | year-2000(34-39)
- 0x03 step goal u32BE
- 0x04 user info u32BE bitfield — matches ours
- 0x05 long-sit: [siesta,open,threshHi,threshLo,type,startH,endH,repeat7bit]
- 0x06 hand side (0=left 1=right)
- 0x07 push switches — adaptive 11..20 bytes
- 0x08 watch remind: [shock,bright,sleep,heart]
- 0x09 bright screen / 0x0F sleep switch / 0x14 DND — all [status,u16BE start
  minutes,u16BE end minutes] — matches our _schedule_payload
- 0x0B find-me, 0x0C camera toggle, 0x0D/0x0E hr/bp receive, 0x18/0x1A ECG toggles
- 0x11 call push [state,0]+utf8 — 0x12 msg push [icon,0,0]+utf8
- 0x13 sync contacts utf8("name_number"), 0x17 delete contacts, 0x25 SOS contact
- 0x15 language code
- 0x16 heart-auto [status,sleep_assist,freq u16BE,start u16BE,end u16BE]
- 0x19 enter OTA mode (no payload) — DANGEROUS
- 0x20 weather [min,max,cond,unit] / 0x28 weather2 multi-day
- 0x21 temp unit write
- 0x22 sport-time target u16BE / 0x23 stand target u8
- 0x24 measurement receive toggles [type(hr=0,bp=1,spo2=2),enable]
- 0xFE trigger HR measurement [0x01]
- 0xFF phone type [0x01]

Group 0x15 keys:
- 0x01 sport data request toggle
- 0x06 real-time step toggle
- 0x0D day summary request

Group 0x1C watch->phone keys (DeviceControlApp):
- 0x02 camera shutter, 0x03 enter camera, 0x04 exit camera
- 0x05/0x08 exit HR measure, 0x06 exit BP measure
- 0x07 hangup, 0x09 answer
- 0x0A prev track, 0x0B play/pause, 0x0C next track
- 0x0D exit SpO2, 0x0E stop find-phone
- 0x0F query recent sleep (phone replies sleep result)
- 0x10 request timestamp (phone replies 0x1C/0x10 with epoch+tz)

Phone-side ack for every received 0xCD frame:
`DC 00 05 <group> 01 <total_frame_len u16BE> 01` — REQUIRED for sync to proceed.
