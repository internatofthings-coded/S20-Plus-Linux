#!/usr/bin/env bash
# Build 100% open-source Android boot v2 image for Samsung Galaxy S20+ (SM-G985F / Exynos 990)
# Embeds: ARM64 kernel Image + exynos990-y2s.dtb + clean Debian 13 initramfs inside GPL-2.0 uniLoader.
# Contains ZERO proprietary Samsung blobs and ZERO personal keys.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

KERNEL_IMAGE="${NAOMI_KERNEL_IMAGE:?Set NAOMI_KERNEL_IMAGE}"
DTB_PATH="${NAOMI_DTB_PATH:?Set NAOMI_DTB_PATH}"
DEBIAN_POOL="${NAOMI_DEBIAN_POOL:?Set NAOMI_DEBIAN_POOL}"
UNILOADER_SRC="${NAOMI_UNILOADER_SRC:?Set NAOMI_UNILOADER_SRC to clean SoMainline/uniLoader source directory}"
OUT_DIR="${NAOMI_BOOT_OUT:-$REPO_ROOT/build/boot}"
BOOT_FILENAME="${NAOMI_BOOT_FILENAME:-naomi-linux-sm-g985f-boot.img}"
INITRAMFS_OVERRIDE="${NAOMI_INITRAMFS_OVERRIDE:-}"
CROSS_COMPILE="${CROSS_COMPILE:-aarch64-linux-gnu-}"

mkdir -p "$OUT_DIR"
WORK="$(mktemp -d "${OUT_DIR}/.naomi-bootimg.XXXXXXXXXX")"
trap 'rm -rf "$WORK"' EXIT

if [ -n "$INITRAMFS_OVERRIDE" ] && [ -f "$INITRAMFS_OVERRIDE" ]; then
    echo "[bootimg] [1/4] Using supplied clean ARM64 initramfs: $INITRAMFS_OVERRIDE"
    cp -f "$INITRAMFS_OVERRIDE" "$OUT_DIR/naomi-linux-initramfs.cpio"
else
    echo "[bootimg] [1/4] Building clean public ARM64 initramfs from verified Debian 13 .deb pool..."
    python3 "$REPO_ROOT/device/sm-g985f/initramfs/build-initramfs.py" \
        --debian-pool "$DEBIAN_POOL" \
        --init-script "$REPO_ROOT/device/sm-g985f/initramfs/init" \
        --output "$OUT_DIR/naomi-linux-initramfs.cpio"
fi

echo "[bootimg] [2/4] Preparing clean uniLoader build tree with y2s board support..."
LOADER_WORK="$WORK/uniLoader"
mkdir -p "$LOADER_WORK"
# Copy tracked source files cleanly (never copying dirty build logs or binaries)
if [ -d "$UNILOADER_SRC/.git" ]; then
    git -c safe.directory='*' -C "$UNILOADER_SRC" archive HEAD | tar -x -C "$LOADER_WORK"
    if command -v git >/dev/null 2>&1; then
        (cd "$LOADER_WORK" && GIT_DIR=/dev/null git apply --whitespace=nowarn "$REPO_ROOT/device/sm-g985f/uniloader/0001-y2s-exynos990-reloc-and-board.patch")
    else
        patch -d "$LOADER_WORK" -p1 -s < "$REPO_ROOT/device/sm-g985f/uniloader/0001-y2s-exynos990-reloc-and-board.patch"
    fi
    grep -q 'CONFIG_SAMSUNG_Y2S' "$LOADER_WORK/board/Makefile" || {
        echo "ERROR: uniLoader y2s board patch did not apply cleanly" >&2
        exit 1
    }
else
    cp -a "$UNILOADER_SRC/." "$LOADER_WORK/"
fi
mkdir -p "$LOADER_WORK/board/samsung" "$LOADER_WORK/configs" "$LOADER_WORK/blob"
cp -f "$REPO_ROOT/device/sm-g985f/uniloader/board-y2s.c" "$LOADER_WORK/board/samsung/board-y2s.c"
cp -f "$REPO_ROOT/device/sm-g985f/uniloader/y2s_defconfig" "$LOADER_WORK/configs/y2s_defconfig"
cp -f "$REPO_ROOT/device/sm-g985f/uniloader/y2s_defconfig" "$LOADER_WORK/.config"

cp -f "$KERNEL_IMAGE" "$LOADER_WORK/blob/Image"
cp -f "$DTB_PATH" "$LOADER_WORK/blob/dtb"
cp -f "$OUT_DIR/naomi-linux-initramfs.cpio" "$LOADER_WORK/blob/ramdisk"

echo "[bootimg] [3/4] Compiling uniLoader for ARM64..."
make -C "$LOADER_WORK" CROSS_COMPILE="$CROSS_COMPILE" y2s_defconfig >/dev/null
make -C "$LOADER_WORK" \
    CROSS_COMPILE="$CROSS_COMPILE" \
    KERNEL_PATH="blob/Image" \
    DT_PATH="blob/dtb" \
    RAMDISK_PATH="blob/ramdisk" \
    uniLoader >/dev/null

cp -f "$LOADER_WORK/uniLoader" "$OUT_DIR/uniLoader-y2s"

echo "[bootimg] [4/4] Packing Android boot v2 image + AVB SHA-256 hash footer (59768832 bytes)..."
OUT_BOOT="$OUT_DIR/$BOOT_FILENAME"
mkbootimg \
    --header_version 2 \
    --os_version 17.0.0 \
    --os_patch_level 2026-12 \
    --kernel "$OUT_DIR/uniLoader-y2s" \
    --dtb "$DTB_PATH" \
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

BOOT_SIZE="$(stat -c '%s' "$OUT_BOOT")"
[ "$BOOT_SIZE" -eq 59768832 ] || { echo "ERROR: boot.img size $BOOT_SIZE != 59768832" >&2; exit 1; }

ln -sf "$OUT_BOOT" "$WORK/boot.img"
avbtool verify_image --image "$WORK/boot.img"
avbtool info_image --image "$OUT_BOOT"
echo "BOOTIMG_BUILD_OK: $OUT_BOOT ($BOOT_SIZE bytes)"
