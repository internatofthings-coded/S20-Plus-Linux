#!/usr/bin/env bash
# User-side helper: repack naomi-linux-sm-g985f-boot.img with the user's OWN stock SM-G985F outer DTB/ramdisk stub
# if their device's S-Boot/LK3rd firmware requires stock outer boot-v2 fields.
# Naomi Linux never distributes proprietary Samsung stock blobs.
set -euo pipefail

if [ "$#" -ne 3 ]; then
    echo "Usage: $0 <uniLoader-y2s> <user-stock-boot.img> <output-boot.img>" >&2
    exit 2
fi

UNILOADER="$1"
STOCK_BOOT="$2"
OUT_BOOT="$3"

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

unpack_bootimg --boot_img "$STOCK_BOOT" --out "$WORK/stock" >/dev/null
[ -f "$WORK/stock/ramdisk" ] && [ -f "$WORK/stock/dtb" ] || {
    echo "ERROR: Could not extract ramdisk and dtb from $STOCK_BOOT" >&2
    exit 1
}

mkbootimg \
    --header_version 2 \
    --os_version 17.0.0 \
    --os_patch_level 2026-12 \
    --kernel "$UNILOADER" \
    --ramdisk "$WORK/stock/ramdisk" \
    --dtb "$WORK/stock/dtb" \
    --pagesize 0x00000800 \
    --base 0x00000000 \
    --kernel_offset 0x87000000 \
    --ramdisk_offset 0x11000000 \
    --second_offset 0x00000000 \
    --tags_offset 0x10000100 \
    --dtb_offset 0x0000000010000000 \
    --board '' \
    --cmdline '' \
    -o "$OUT_BOOT"

avbtool add_hash_footer \
    --image "$OUT_BOOT" \
    --partition_name boot \
    --partition_size 59768832 \
    --hash_algorithm sha256 \
    --algorithm NONE \
    --salt 6e616f6d692d6c696e75782d7075626c69632d76312d73616c74303030303031

echo "Repacked $OUT_BOOT ($(stat -c '%s' "$OUT_BOOT") bytes) using your local stock outer stubs."
