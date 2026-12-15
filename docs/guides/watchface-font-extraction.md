# Extracting the watchface font binary (prerequisite for custom dials)

The custom-watchface pipeline (`tools/watchface.py`) is implemented and tested,
but it needs one proprietary asset: the **font/glyph binary** the watch uses
for digits and icons. It is a fixed per-model file (~3 KB) that the stock app
downloads once and caches on the phone. It cannot be redistributed, so every
user must pull it from their own phone. No root required.

## Steps (about 5 minutes)

1. Install/open the stock app (Doufit Wear) and apply **any** watchface —
   including a preset one. This forces the app to download the font asset.
2. Enable USB debugging on the phone (already done — HCI snoop work) and plug
   it into this PC.
3. Pull the font:

   ```bash
   adb pull /sdcard/Android/data/com.yue.smartwear.complex.android/other/WatchTheme/ /tmp/watchtheme/
   ls -la /tmp/watchtheme/
   ```

   Look for `FONT_*.bin` files. If the directory is missing or empty, search
   more broadly:

   ```bash
   adb shell ls -R /sdcard/Android/data/com.yue.smartwear.complex.android/ | grep -i -A2 -B2 font
   ```

4. Copy the font into the repo workspace:

   ```bash
   cp /tmp/watchtheme/FONT_*.bin artifacts/captures/watch-font.bin   # gitignored
   ```

## Notes

- Package name on this phone is `com.yue.smartwear.complex.android` (Doufit
  Wear). The sister project openwatch-LY736D documents the same flow for
  LaxaFit Pro (`com.legend.LaxasfiPro.app`) — the directory layout is identical.
- openwatch-LY736D reports a remaining bug: even with a byte-perfect transfer,
  the custom dial can render as a black screen — a pixel byte-order edge case
  they had not pinned down. Expect one compare-against-real-capture iteration
  before this feature is fully working.
- Everything else in the transfer is validated: START/FILE/FINISH sequence,
  file format, checksum, chunking (202-byte chunks), and the rotatDerection
  pixel transform.
