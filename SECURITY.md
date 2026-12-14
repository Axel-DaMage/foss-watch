# Security Policy

## Scope

`foss-watch` is a research and open-tooling project for owner-controlled wearable
devices. It is not a vendor product and does not provide medical or safety-critical
functionality.

## Reporting

Please do not open public issues for vulnerabilities that expose private user data,
pairing keys, cloud credentials, or exploitable device details before maintainers have
had a chance to review them. Use GitHub private vulnerability reporting when available,
or contact the maintainer through the channel listed in the repository profile.

## Data handling

Never attach raw Bluetooth captures, notification contents, contact exports, health
history, exact personal device addresses, phone serials, authentication tokens, or
vendor account data to public issues. Provide redacted excerpts and hashes instead.

## Firmware operations

OTA/DFU and flash operations can permanently damage a device. Any documentation or
tooling in this repository must require explicit user confirmation before destructive
or potentially bricking actions.
