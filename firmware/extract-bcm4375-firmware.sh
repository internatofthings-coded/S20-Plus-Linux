#!/usr/bin/env bash
# Lawful user-side extraction helper for Broadcom BCM4375 Wi-Fi firmware from user's own stock SM-G985F vendor tree.
set -euo pipefail

if [ "$#" -ne 2 ]; then
    echo "Usage: $0 <mounted-stock-vendor-dir> <output-dir>" >&2
    exit 2
fi

VENDOR_DIR="$1"
OUT_DIR="$2"

[ -d "$VENDOR_DIR" ] || { echo "ERROR: Vendor directory not found: $VENDOR_DIR" >&2; exit 1; }
mkdir -p "$OUT_DIR"

FW_BIN="$(find "$VENDOR_DIR" -type f \( -name 'bcmdhd_sta.bin*' -o -name 'brcmfmac4375*.bin' \) 2>/dev/null | head -n 1 || true)"
FW_NVRAM="$(find "$VENDOR_DIR" -type f \( -name 'nvram_net.txt*' -o -name 'brcmfmac4375*.txt' \) 2>/dev/null | head -n 1 || true)"
FW_CLM="$(find "$VENDOR_DIR" -type f \( -name '*.clm_blob' \) 2>/dev/null | head -n 1 || true)"

[ -n "$FW_BIN" ] || { echo "ERROR: Could not locate BCM4375 firmware binary in $VENDOR_DIR" >&2; exit 1; }
[ -n "$FW_NVRAM" ] || { echo "ERROR: Could not locate BCM4375 NVRAM text file in $VENDOR_DIR" >&2; exit 1; }

install -m 0644 "$FW_BIN" "$OUT_DIR/brcmfmac4375-pcie.bin"
install -m 0644 "$FW_NVRAM" "$OUT_DIR/brcmfmac4375-pcie.txt"
if [ -n "$FW_CLM" ]; then
    install -m 0644 "$FW_CLM" "$OUT_DIR/brcmfmac4375-pcie.clm_blob"
fi

echo "Extracted BCM4375 firmware to $OUT_DIR:"
(cd "$OUT_DIR" && sha256sum brcmfmac4375-pcie.*)
echo "Install these files to /lib/firmware/brcm/ (root:root, 0644) on your SM-G985F."
