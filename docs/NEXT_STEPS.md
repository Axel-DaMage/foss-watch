# Next steps — verification checklist for the next live session

Ordered by value. Everything here is safe: read-only or benign writes already
validated. BLE tooling runs from the PC; phone steps use stock features only.

## A. Quick visual verifications (2 min, watch awake)

1. **Check the messages/notification menu on the watch** — test notifications
   "hola Axel - test 2", "test 3 whatsapp", "foss-watch ligado!", "init test"
   were all ACKed during the sessions; if any got stored silently, they are
   there. This single check may close issue #1.
2. Note whether the music menu shows any playback state or looks "inactive".

## B. The decisive notification test (5 min)

1. On the phone: pair the watch in **system Bluetooth settings** (watch awake,
   QR pairing screen if needed). Classic audio pairing is legitimate here —
   it is how the watch is meant to be used for calls/audio.
2. Once paired: from the PC run
   `uv run python tools/ble_probe.py listen` in one terminal, then push a
   notification (script in /tmp/notif_test.py or ask me).
3. If the notification pops with both links up → issue #1 confirmed as
   classic-gate; the companion design already accounts for it.

## C. Music validation (5 min, after B)

1. Play music on the phone (Tidal/Musicolet).
2. Open the watch music menu — does it show playback state? Do the buttons
   control the phone? If yes: AVRCP confirmed, music control needs zero
   custom code (huge simplification, see issue #2).
3. Press buttons while the PC `listen` runs — if 0x1C frames ALSO arrive on
   BLE, we get redundant control paths (useful for metadata).

## D. HCI snoop capture (15 min, highest research value)

Follow `docs/guides/hci-snoop-capture.md` exactly. Solves every remaining
protocol unknown: notification gating, real init order, music transport,
weather format, health sync.

## E. PC-side operational note

For deterministic BLE on the PC, BR/EDR must be off (the dual-mode quirk):

```sh
sudo btmgmt -i hci0 power off && sudo btmgmt -i hci0 bredr off && sudo btmgmt -i hci0 power on
# ...work...
sudo btmgmt -i hci0 power off && sudo btmgmt -i hci0 bredr on && sudo btmgmt -i hci0 power on
```

(bredr is currently ON/normal.) For the dual-link tests in B/C the classic
link lives on the *phone*, so BLE work from the PC can keep bredr off.

## F. Open questions only you can answer

- Does the watch menus show anything about SIM/TF card/IMEI? (do not share IMEI)
- The tiny slot: any marking? A photo of the back + slot helps identify.
- What exact menu entries exist on the watch? A quick video scrolling through
  them would settle several capability questions (camera remote, weather,
  NFC-ish items, QR pairing, languages).
