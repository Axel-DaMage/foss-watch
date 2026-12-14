#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT_DIR="$ROOT/artifacts/apks"
OUT="$OUT_DIR/doufit-wear-1.0.5-arm64.xapk"
EXPECTED="195e18e7d3cc4f53d1e9e03e7a54da6a4b62ac2f0c595bb6a99d6bc0bf27c252"
mkdir -p "$OUT_DIR"
if [[ ! -f "$OUT" ]]; then
  curl -fL --retry 3 -o "$OUT" 'https://d.apkpure.net/b/XAPK/com.yue.smartwear.complex.android?version=latest'
fi
ACTUAL="$(sha256sum "$OUT" | awk '{print $1}')"
if [[ "$ACTUAL" != "$EXPECTED" ]]; then
  echo "SHA-256 mismatch: got $ACTUAL expected $EXPECTED" >&2
  exit 1
fi
echo "Verified $OUT"
