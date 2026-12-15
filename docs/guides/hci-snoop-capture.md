# Guide: capturing stock-app traffic with Android HCI snoop (Moto G86, no root)

This capture is the single most valuable missing dataset: it settles how the
stock app really drives notifications, music control, and every feature we
have not yet reverse-engineered. Zero risk — it uses an official Android
developer feature.

## One-time setup

1. On the phone: **Settings → About phone → tap "Build number" 7 times** to
   enable Developer options.
2. **Settings → Developer options → enable "Bluetooth HCI snoop log"**.
3. Toggle Bluetooth off/on once so the log starts fresh.
4. Install **Doufit Wear** from the Play Store (or the APK you already have).

## Capture procedure (do in one session, note the times)

Write down the time you do each step — it makes correlating the log trivial:

1. Open Doufit Wear and let it bind/connect to the watch. Note the time.
2. Send yourself a test notification (e.g. a WhatsApp/Telegram message from
   another device, or use a test-notification app) and let it hit the watch.
   Note the time.
3. Play music in Tidal, then press **play/pause, next, prev** on the watch's
   music screen with a few seconds between presses. Note what each press did.
4. Change the watchface from the app once (small one is fine).
5. Optional: trigger find-watch, weather sync, heart rate measurement from
   the watch.
6. Disable the HCI snoop log in Developer options (stops and flushes).

## Extracting the log

The file is usually at one of:

- `/sdcard/btsnoop_hci.log`
- `/sdcard/Android/data/btsnoop_hci.log`
- `/data/misc/bluetooth/logs/btsnoop_hci.log` (needs root — ignore, use the
  first two; on modern Android the log lands in internal storage and is
  exported through the bug-report or the path above)

Easiest pull without root:

```sh
adb shell ls /sdcard/ | grep -i snoop
adb pull /sdcard/btsnoop_hci.log artifacts/captures/
```

If adb is not set up on the phone: Developer options → enable USB debugging,
connect, accept the prompt. Alternatively copy the file to a drive/computer
via the file manager if visible.

**Privacy**: the log contains device addresses and any notification text
captured during the session. It stays in `artifacts/` (gitignored). Do not
share it publicly — I will extract only anonymized protocol frames.

## What I will extract

- Exact connect/bind/enable sequence on `6e400002` writes
- Real notification payload bytes (settles the display-gating problem)
- Whether music keys arrive as BLE `0x1C` frames or never (confirming AVRCP)
- The dial/watchface transfer for algorithm 2
- MTU negotiation and write-with-response vs no-response usage
