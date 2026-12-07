#!/usr/bin/env bash
# Standalone reproducible ARM64 kernel + DTB + modules + boros_oled.ko builder for Naomi Linux.
# Works independently using upstream linux-6.12.119.tar.xz + kernel/patches/*.patch.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

LINUX_TARBALL="${NAOMI_LINUX_TARBALL:?Set NAOMI_LINUX_TARBALL to linux-6.12.119.tar.xz}"
OUT_DIR="${NAOMI_KERNEL_OUT:-$REPO_ROOT/build/kernel}"
JOBS="${NAOMI_JOBS:-$(nproc)}"
CROSS_COMPILE="${CROSS_COMPILE:-aarch64-linux-gnu-}"

mkdir -p "$OUT_DIR"
WORK_BASE="${NAOMI_WORK_BASE:-$OUT_DIR}"
WORK="$(mktemp -d "${WORK_BASE}/.naomi-kernel-build.XXXXXXXXXX")"
trap 'rm -rf "$WORK"' EXIT

apply_patch() {
    local target_dir="$1" patch_file="$2"
    if command -v git >/dev/null 2>&1; then
        git -C "$target_dir" apply --whitespace=nowarn "$patch_file"
    elif command -v patch >/dev/null 2>&1; then
        patch -d "$target_dir" -p1 -s < "$patch_file"
    else
        echo "ERROR: Neither git nor patch is available to apply $patch_file" >&2
        exit 1
    fi
}

echo "[kernel] Extracting $LINUX_TARBALL..."
tar -xf "$LINUX_TARBALL" -C "$WORK"
SRC_DIR="$(find "$WORK" -maxdepth 1 -mindepth 1 -type d | head -n 1)"
OBJ_DIR="$WORK/obj"
mkdir -p "$OBJ_DIR"

echo "[kernel] Applying $(ls -1 "$REPO_ROOT/kernel/patches"/*.patch | wc -l) Naomi Linux patches..."
for p in "$REPO_ROOT/kernel/patches"/*.patch; do
    apply_patch "$SRC_DIR" "$p"
done

cp -f "$REPO_ROOT/kernel/config/exynos990-y2s_defconfig" "$OBJ_DIR/.config"
make -C "$SRC_DIR" O="$OBJ_DIR" ARCH=arm64 CROSS_COMPILE="$CROSS_COMPILE" olddefconfig

echo "[kernel] Compiling ARM64 Image and modules (-j$JOBS)..."
make -C "$SRC_DIR" O="$OBJ_DIR" ARCH=arm64 CROSS_COMPILE="$CROSS_COMPILE" -j"$JOBS" Image modules

KREL="$(cat "$OBJ_DIR/include/config/kernel.release")"
echo "[kernel] Built kernel release: $KREL"

echo "[kernel] Compiling DTB (exynos990-y2s.dtb)..."
dtc -I dts -O dtb -o "$OUT_DIR/exynos990-y2s.dtb" "$REPO_ROOT/kernel/dts/exynos990-y2s.dts" 2>/dev/null

echo "[kernel] Compiling out-of-tree OLED driver (boros_oled.ko)..."
OLED_WORK="$WORK/oled"
cp -a "$REPO_ROOT/kernel/drivers/oled" "$OLED_WORK"
make -C "$OLED_WORK" KDIR="$OBJ_DIR" ARCH=arm64 CROSS_COMPILE="$CROSS_COMPILE" all

echo "[kernel] Packaging complete module tree..."
MOD_STAGE="$WORK/modstage"
MOD_ROOT="$MOD_STAGE/lib/modules/$KREL"
mkdir -p "$MOD_ROOT/kernel" "$MOD_ROOT/extra"
make -C "$SRC_DIR" O="$OBJ_DIR" ARCH=arm64 CROSS_COMPILE="$CROSS_COMPILE" INSTALL_MOD_PATH="$MOD_STAGE" modules_install >/dev/null
cp -f "$OLED_WORK/boros_oled.ko" "$MOD_ROOT/extra/boros_oled.ko"
rm -f "$MOD_ROOT/build" "$MOD_ROOT/source"
depmod -b "$MOD_STAGE" -e -F "$OBJ_DIR/System.map" "$KREL"

tar --sort=name --owner=0 --group=0 --numeric-owner -czf "$OUT_DIR/naomi-linux-modules-${KREL}.tar.gz" -C "$MOD_ROOT" .
cp -f "$OBJ_DIR/arch/arm64/boot/Image" "$OUT_DIR/Image"
cp -f "$OBJ_DIR/System.map" "$OUT_DIR/System.map"
cp -f "$OBJ_DIR/.config" "$OUT_DIR/kernel.config"
printf '%s\n' "$KREL" > "$OUT_DIR/kernel.release"

echo "KERNEL_BUILD_OK: $KREL"
