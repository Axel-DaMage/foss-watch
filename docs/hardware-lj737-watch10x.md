# Hardware notes: LJ737(D) / Watch 10(X) family

Status: initial reconnaissance. Labels: **community** unless marked otherwise.

## Confirmed target metadata supplied by the owner

- Model/family shown by device: Watch 10(X), LJ737(D)
- Firmware/build identifier: V26281
- Firmware date: 2024-12-05
- Stock companion app: Doufit Wear
- Owner reports four physical inputs; exact electrical implementation is unverified

The owner's Bluetooth address is intentionally not recorded here.

## Public hardware signals

| Claim | Evidence label | Notes |
|---|---|---|
| LJ737/JQ7011 watches are sold as S9 Pro/RB01/Ultra variants | community | Supplier listings describe CPU as “LJ737 JQ7011”, 2.01" 240×296 screen, two buttons plus encoder crown, wireless charging, FitPro app |
| LJ736(D) family works with FitPro/HiWatch/LAXASFIT-type apps | community | XDA threads report compatible apps and custom watchface interest |
| Doufit Wear identifies itself as companion for LP747 bracelets | static/store | Google Play/APKPure listing text |
| Some “DT Watch 10(X)” listings claim 2.06" AMOLED 410×502, BT 5.3, speaker/mic, NFC access control | community/vendor marketing | Conflicts with LJ737/JQ7011 reports; must not be assumed for this unit |

## Conflict that must be resolved first

“Watch 10(X)” is a marketing shell name, not a reliable hardware platform identifier.
The exact unit must be fingerprinted using:

1. BLE advertisement names and service UUIDs
2. GATT Device Information Service values, if exposed
3. Screen resolution inferred from watchface upload size or firmware resources
4. SoC/OTA SDK behavior inferred from Doufit Wear and active services
5. Physical inspection only if the owner accepts the risk of opening the case

## Feature hypotheses to verify

| Feature | Verification method |
|---|---|
| Bluetooth Classic audio/HFP/A2DP/AVRCP | `bluetoothctl`, paired device profiles, Android Bluetooth settings, HCI capture |
| BLE control channel | GATT service discovery and notification behavior |
| Music control | Media button events from watch; compare with stock app capture |
| Local music/file playback | Stock UI exploration, file transfer commands, storage sizing, USB/charger behavior |
| NFC | Android NFC read attempt, antenna presence, stock menus, teardown only if approved |
| Four-button input map | Observe scan/input events in stock UI and BLE packets while pressing each control |
| Always-on display/text | Stock settings, screen timeout commands, display brightness/timeout protocol |
| OTA route | Static SDK analysis first; do not write OTA commands without explicit approval |
