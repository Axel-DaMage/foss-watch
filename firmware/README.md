# Firmware research

No proprietary firmware blobs belong in Git. This directory is for original notes,
format documentation, diff methodology, patch metadata, and recovery playbooks.

Current status: reconnaissance only. No OTA/DFU write is authorized by default.

Before any firmware experiment, document:

1. exact device fingerprint and active GATT services
2. source and hash of the candidate image
3. whether the image is signed/encrypted/authenticated
4. rollback/recovery mechanism
5. capture of stock update behavior, if available
6. explicit operator approval for the exact command sequence
