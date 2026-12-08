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
export KBUILD_BUILD_USER="${KBUILD_BUILD_USER:-builder}"
export KBUILD_BUILD_HOST="${KBUILD_BUILD_HOST:-naomi-linux}"
export KBUILD_BUILD_TIMESTAMP="${KBUILD_BUILD_TIMESTAMP:-2026-12-08 00:00:00 UTC}"
export KBUILD_BUILD_VERSION="${KBUILD_BUILD_VERSION:-1}"

mkdir -p "$OUT_DIR"
WORK_BASE="${NAOMI_WORK_BASE:-$OUT_DIR}"
WORK="$(mktemp -d "${WORK_BASE}/.naomi-kernel-build.XXXXXXXXXX")"
trap 'rm -rf "$WORK"' EXIT

apply_patch() {
    local target_dir="$1" patch_file="$2"
    if command -v git >/dev/null 2>&1; then
        (cd "$target_dir" && GIT_DIR=/dev/null git apply --whitespace=nowarn "$patch_file")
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

# Fail closed if patches did not physically land in SRC_DIR
for marker in \
    "drivers/net/wireless/broadcom/brcm80211/brcmfmac/s2mpu.c:BRCMF_S2MPU_TARGET_SLABS" \
    "drivers/firmware/samsung/exynos-acpm.c:acpm_validate_chan_meta" \
    "drivers/power/supply/max77705_charger.c:max77705_charger_force_disable_locked" \
    "drivers/input/misc/uinput.c:uinput_unprivileged_key_allowed" \
    "drivers/ufs/core/ufshcd.c:UFS OCS diag"; do
    rel="${marker%%:*}"
    pat="${marker#*:}"
    grep -q "$pat" "$SRC_DIR/$rel" || {
        echo "ERROR: Expected Boot-056 patch marker '$pat' missing in $SRC_DIR/$rel" >&2
        exit 1
    }
done
echo "[kernel] Verified all Boot-056 N-001..N-006 source markers applied cleanly."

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

echo "[kernel] Verifying Boot-056 hardening symbols in compiled Image & System.map..."
for sym in brcmf_s2mpu_init_dev acpm_probe max77705_charger_force_disable_locked; do
    grep -q "$sym" "$OBJ_DIR/System.map" || {
        echo "ERROR: Boot-056 symbol '$sym' missing from System.map" >&2
        exit 1
    }
done
grep -a -F -q 'S2MPU preallocated' "$OBJ_DIR/arch/arm64/boot/Image" || {
    echo "ERROR: Boot-056 'S2MPU preallocated' string missing from Image" >&2
    exit 1
}
grep -a -F -q '(builder@naomi-linux)' "$OBJ_DIR/arch/arm64/boot/Image" || {
    echo "ERROR: Clean reproducible build banner '(builder@naomi-linux)' missing from Image" >&2
    exit 1
}
grep -a -F -q 'TER16x32' "$OBJ_DIR/arch/arm64/boot/Image" || {
    echo "ERROR: Console font 'TER16x32' missing from Image" >&2
    exit 1
}
if grep -a -E -q 'ucdl_dma=|utrdl_dma=|prdt0_addr=|B050 OCS diag' "$OBJ_DIR/arch/arm64/boot/Image"; then
    echo "ERROR: N-006 leaked UFS address strings detected in Image" >&2
    exit 1
fi

tar --sort=name --owner=0 --group=0 --numeric-owner -czf "$OUT_DIR/naomi-linux-modules-${KREL}.tar.gz" -C "$MOD_ROOT" .
cp -f "$OBJ_DIR/arch/arm64/boot/Image" "$OUT_DIR/Image"
cp -f "$OBJ_DIR/System.map" "$OUT_DIR/System.map"
cp -f "$OBJ_DIR/.config" "$OUT_DIR/kernel.config"
printf '%s\n' "$KREL" > "$OUT_DIR/kernel.release"

echo "KERNEL_BUILD_OK: $KREL"
