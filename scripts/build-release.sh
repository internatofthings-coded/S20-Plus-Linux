#!/usr/bin/env bash
# Naomi Linux Public Distribution Edition — End-to-End Release Pipeline
# Builds 100% open-source Android boot v2 image, USB recovery image, fresh Debian 13
# ARM64 rootfs, components bundle, GPL source archive, SBOM, provenance, and checksums.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

VERSION="${NAOMI_VERSION:-v0.1.0-public}"
OUT_DIR="${NAOMI_RELEASE_OUT:-$REPO_ROOT/release-out/$VERSION}"
KREL="${NAOMI_KERNEL_RELEASE:-6.12.119-naomi056-public}"

KERNEL_IMAGE="${NAOMI_KERNEL_IMAGE:?Set NAOMI_KERNEL_IMAGE}"
MODULES_TAR="${NAOMI_MODULES_TAR:?Set NAOMI_MODULES_TAR}"
DEBIAN_POOL="${NAOMI_DEBIAN_POOL:?Set NAOMI_DEBIAN_POOL}"
WIFI_POOL="${NAOMI_WIFI_POOL:-$DEBIAN_POOL}"
BOOTSTRAP_TAR="${NAOMI_BOOTSTRAP_TAR:?Set NAOMI_BOOTSTRAP_TAR}"
UNILOADER_SRC="${NAOMI_UNILOADER_SRC:?Set NAOMI_UNILOADER_SRC}"
LINUX_TARBALL="${NAOMI_LINUX_TARBALL:-}"
DEBIAN_META="${NAOMI_DEBIAN_META:-}"
DEBIAN_SRC_POOL="${NAOMI_DEBIAN_SRC_POOL:-}"
UINPUT_FILTER_SO="${NAOMI_UINPUT_FILTER_SO:-}"

mkdir -p "$OUT_DIR"

echo "=== [1/7] Compiling DTB (exynos990-y2s.dtb) ==="
dtc -I dts -O dtb -o "$OUT_DIR/exynos990-y2s.dtb" "$REPO_ROOT/kernel/dts/exynos990-y2s.dts" 2>/dev/null

echo "=== [2/7] Building 100% open-source Android boot v2 image ==="
NAOMI_KERNEL_IMAGE="$KERNEL_IMAGE" \
NAOMI_DTB_PATH="$OUT_DIR/exynos990-y2s.dtb" \
NAOMI_DEBIAN_POOL="$DEBIAN_POOL" \
NAOMI_UNILOADER_SRC="$UNILOADER_SRC" \
NAOMI_BOOT_OUT="$OUT_DIR/boot-work" \
NAOMI_BOOT_FILENAME="naomi-linux-sm-g985f-boot.img" \
bash "$REPO_ROOT/scripts/build-bootimg.sh"

cp -f "$OUT_DIR/boot-work/naomi-linux-sm-g985f-boot.img" "$OUT_DIR/naomi-linux-sm-g985f-boot.img"
cp -f "$OUT_DIR/boot-work/uniLoader-y2s" "$OUT_DIR/naomi-linux-sm-g985f-uniLoader"
cp -f "$OUT_DIR/boot-work/naomi-linux-initramfs.cpio" "$OUT_DIR/naomi-linux-sm-g985f-initramfs.cpio"
rm -rf "$OUT_DIR/boot-work"

echo "=== [3/7] Building clean USB recovery boot image ==="
python3 "$REPO_ROOT/device/sm-g985f/recovery/build-recovery-initramfs.py" \
    --debian-pool "$DEBIAN_POOL" \
    --attest-script "$REPO_ROOT/device/sm-g985f/recovery/naomi-recovery-attest" \
    --usb-gadget-script "$REPO_ROOT/rootfs/overlay/usr/local/sbin/naomi-usb-gadget.sh" \
    --version "$VERSION" \
    --output "$OUT_DIR/naomi-linux-sm-g985f-recovery-initramfs.cpio"

NAOMI_KERNEL_IMAGE="$KERNEL_IMAGE" \
NAOMI_DTB_PATH="$OUT_DIR/exynos990-y2s.dtb" \
NAOMI_DEBIAN_POOL="$DEBIAN_POOL" \
NAOMI_UNILOADER_SRC="$UNILOADER_SRC" \
NAOMI_INITRAMFS_OVERRIDE="$OUT_DIR/naomi-linux-sm-g985f-recovery-initramfs.cpio" \
NAOMI_BOOT_OUT="$OUT_DIR/recovery-work" \
NAOMI_BOOT_FILENAME="naomi-linux-sm-g985f-recovery.img" \
bash "$REPO_ROOT/scripts/build-bootimg.sh"

cp -f "$OUT_DIR/recovery-work/naomi-linux-sm-g985f-recovery.img" "$OUT_DIR/naomi-linux-sm-g985f-recovery.img"
rm -rf "$OUT_DIR/recovery-work"

echo "=== [4/7] Building fresh Debian 13 ARM64 rootfs from scratch in QEMU ==="
NAOMI_KERNEL_IMAGE="$KERNEL_IMAGE" \
NAOMI_MODULES_TAR="$MODULES_TAR" \
NAOMI_KERNEL_RELEASE="$KREL" \
NAOMI_DEBIAN_POOL="$DEBIAN_POOL" \
NAOMI_WIFI_POOL="$WIFI_POOL" \
NAOMI_BOOTSTRAP_TAR="$BOOTSTRAP_TAR" \
NAOMI_UINPUT_FILTER_SO="$UINPUT_FILTER_SO" \
NAOMI_OUT_DIR="$OUT_DIR/rootfs-work" \
bash "$REPO_ROOT/rootfs/build-rootfs.sh"

cp -f "$OUT_DIR/rootfs-work/naomi-linux-debian13-arm64-rootfs.tar.zst" "$OUT_DIR/naomi-linux-debian13-arm64-rootfs.tar.zst"
cp -f "$OUT_DIR/rootfs-work/installed-packages.tsv" "$OUT_DIR/naomi-linux-installed-packages.tsv"
mkdir -p "$REPO_ROOT/build/test-images"
mv -f "$OUT_DIR/rootfs-work/naomi-linux-debian13-arm64.ext4" "$REPO_ROOT/build/test-images/naomi-linux-debian13-arm64.ext4"
mv -f "$OUT_DIR/rootfs-work/rootfs-build-qemu.log" "$REPO_ROOT/build/test-images/rootfs-build-qemu.log"
rm -rf "$OUT_DIR/rootfs-work"

echo "=== [5/7] Packaging modules, components archive, installer, and GPL corresponding source ==="
cp -f "$MODULES_TAR" "$OUT_DIR/naomi-linux-modules-${KREL}.tar.gz"
cp -f "$REPO_ROOT/installer/install.sh" "$OUT_DIR/install.sh"
cp -f "$REPO_ROOT/installer/fastboot-guard.sh" "$OUT_DIR/fastboot-guard.sh"
cp -f "$REPO_ROOT/installer/sign-release-manifest.py" "$OUT_DIR/sign-release-manifest.py"

COMP_STAGE="$(mktemp -d "${OUT_DIR}/.comp-stage.XXXXXXXXXX")"
mkdir -p "$COMP_STAGE/naomi-components/modules/$KREL" "$COMP_STAGE/naomi-components/lib"
tar -xzf "$MODULES_TAR" -C "$COMP_STAGE/naomi-components/modules/$KREL"
if [ -n "$UINPUT_FILTER_SO" ] && [ -f "$UINPUT_FILTER_SO" ]; then
    cp -f "$UINPUT_FILTER_SO" "$COMP_STAGE/naomi-components/lib/libnaomi_uinput_filter.so"
fi
tar --sort=name --owner=0 --group=0 --numeric-owner -C "$COMP_STAGE" -cf - naomi-components \
    | zstd -T0 -6 -o "$OUT_DIR/naomi-linux-components-${VERSION}.tar.zst"
rm -rf "$COMP_STAGE"

tar --sort=name --owner=0 --group=0 --numeric-owner --exclude='__pycache__' --exclude='*.pyc' \
    -cJf "$OUT_DIR/naomi-linux-gpl-source-${VERSION}.tar.xz" \
    -C "$REPO_ROOT" kernel device/sm-g985f/uniloader userspace scripts LICENSES LICENSE THIRD_PARTY_NOTICES.md

if [ -d "$UNILOADER_SRC/.git" ]; then
    UNILOADER_REV="$(git -c safe.directory='*' -C "$UNILOADER_SRC" rev-parse --short=7 HEAD)"
    git -c safe.directory='*' -C "$UNILOADER_SRC" archive --format=tar --prefix="uniLoader-${UNILOADER_REV}/" HEAD \
        | xz -c > "$OUT_DIR/uniLoader-${UNILOADER_REV}-source.tar.xz"
fi
if [ -n "$LINUX_TARBALL" ] && [ -f "$LINUX_TARBALL" ]; then
    cp -f "$LINUX_TARBALL" "$OUT_DIR/$(basename "$LINUX_TARBALL")"
fi
if [ -n "$DEBIAN_META" ] && [ -n "$DEBIAN_SRC_POOL" ] && [ -d "$DEBIAN_META" ]; then
    python3 "$REPO_ROOT/rootfs/fetch-debian-sources.py" \
        --meta-dir "$DEBIAN_META" \
        --pool-dir "$DEBIAN_POOL" \
        --src-pool-dir "$DEBIAN_SRC_POOL" \
        --base-sha256 "$REPO_ROOT/rootfs/packages/debian-trixie-base.sha256" \
        --wifi-sha256 "$REPO_ROOT/rootfs/packages/debian-trixie-wifi.sha256" \
        --sources-sha256-out "$REPO_ROOT/rootfs/packages/debian-trixie-sources.sha256" \
        --sources-tsv-out "$OUT_DIR/naomi-linux-debian13-sources.tsv" \
        --archive-out-dir "$OUT_DIR" \
        --version "$VERSION"
fi

echo "=== [6/7] Generating CycloneDX 1.5 SBOM & SLSA Build Provenance ==="
python3 "$REPO_ROOT/scripts/generate-sbom.py" \
    --version "$VERSION" \
    --kernel-release "$KREL" \
    --installed-packages "$OUT_DIR/naomi-linux-installed-packages.tsv" \
    --release-dir "$OUT_DIR" \
    --output-sbom "$OUT_DIR/naomi-linux-sbom.cdx.json" \
    --output-provenance "$OUT_DIR/naomi-linux-provenance.intoto.json"

echo "=== [7/7] Computing SHA256SUMS.txt & verifying release ==="
(
    cd "$OUT_DIR"
    rm -f SHA256SUMS.txt
    find . -maxdepth 1 -type f ! -name SHA256SUMS.txt -printf '%f\n' | sort | xargs sha256sum > SHA256SUMS.txt
)

bash "$REPO_ROOT/scripts/verify-release.sh" "$OUT_DIR"
echo "=== NAOMI LINUX RELEASE BUILD COMPLETE: $OUT_DIR ==="
