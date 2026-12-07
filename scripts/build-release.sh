#!/usr/bin/env bash
# Naomi Linux Public Distribution Edition — End-to-End Release Pipeline
# Can reuse read-only prebuilt kernel Image+modules (to save time & disk) OR compile from scratch via build-kernel.sh.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

VERSION="${NAOMI_VERSION:-v0.1.0-public}"
OUT_DIR="${NAOMI_RELEASE_OUT:-$REPO_ROOT/release-out/$VERSION}"
KREL="${NAOMI_KERNEL_RELEASE:-6.12.119-naomi056-g713a068dcdc3}"

KERNEL_IMAGE="${NAOMI_KERNEL_IMAGE:?Set NAOMI_KERNEL_IMAGE}"
MODULES_TAR="${NAOMI_MODULES_TAR:?Set NAOMI_MODULES_TAR}"
DEBIAN_POOL="${NAOMI_DEBIAN_POOL:?Set NAOMI_DEBIAN_POOL}"
WIFI_POOL="${NAOMI_WIFI_POOL:-}"
BOOTSTRAP_TAR="${NAOMI_BOOTSTRAP_TAR:?Set NAOMI_BOOTSTRAP_TAR}"
UNILOADER_SRC="${NAOMI_UNILOADER_SRC:?Set NAOMI_UNILOADER_SRC}"

mkdir -p "$OUT_DIR"

echo "=== [1/6] Compiling DTB (exynos990-y2s.dtb) ==="
dtc -I dts -O dtb -o "$OUT_DIR/exynos990-y2s.dtb" "$REPO_ROOT/kernel/dts/exynos990-y2s.dts" 2>/dev/null

echo "=== [2/6] Building 100% open-source Android boot v2 image ==="
NAOMI_KERNEL_IMAGE="$KERNEL_IMAGE" \
NAOMI_DTB_PATH="$OUT_DIR/exynos990-y2s.dtb" \
NAOMI_DEBIAN_POOL="$DEBIAN_POOL" \
NAOMI_UNILOADER_SRC="$UNILOADER_SRC" \
NAOMI_BOOT_OUT="$OUT_DIR/boot-work" \
bash "$REPO_ROOT/scripts/build-bootimg.sh"

cp -f "$OUT_DIR/boot-work/naomi-linux-sm-g985f-boot.img" "$OUT_DIR/naomi-linux-sm-g985f-boot.img"
cp -f "$OUT_DIR/boot-work/uniLoader-y2s" "$OUT_DIR/naomi-linux-sm-g985f-uniLoader"
cp -f "$OUT_DIR/boot-work/naomi-linux-initramfs.cpio" "$OUT_DIR/naomi-linux-sm-g985f-initramfs.cpio"
rm -rf "$OUT_DIR/boot-work"

echo "=== [3/6] Building fresh Debian 13 ARM64 rootfs from scratch in QEMU ==="
NAOMI_KERNEL_IMAGE="$KERNEL_IMAGE" \
NAOMI_MODULES_TAR="$MODULES_TAR" \
NAOMI_KERNEL_RELEASE="$KREL" \
NAOMI_DEBIAN_POOL="$DEBIAN_POOL" \
NAOMI_WIFI_POOL="$WIFI_POOL" \
NAOMI_BOOTSTRAP_TAR="$BOOTSTRAP_TAR" \
NAOMI_OUT_DIR="$OUT_DIR/rootfs-work" \
bash "$REPO_ROOT/rootfs/build-rootfs.sh"

cp -f "$OUT_DIR/rootfs-work/naomi-linux-debian13-arm64-rootfs.tar.zst" "$OUT_DIR/naomi-linux-debian13-arm64-rootfs.tar.zst"
cp -f "$OUT_DIR/rootfs-work/installed-packages.tsv" "$OUT_DIR/naomi-linux-installed-packages.tsv"
# Keep ext4 outside release-out for offline/QEMU first-boot testing
mkdir -p "$REPO_ROOT/build/test-images"
mv -f "$OUT_DIR/rootfs-work/naomi-linux-debian13-arm64.ext4" "$REPO_ROOT/build/test-images/naomi-linux-debian13-arm64.ext4"
mv -f "$OUT_DIR/rootfs-work/rootfs-build-qemu.log" "$REPO_ROOT/build/test-images/rootfs-build-qemu.log"
rm -rf "$OUT_DIR/rootfs-work"

echo "=== [4/6] Packaging modules, installer, and GPL corresponding source archive ==="
cp -f "$MODULES_TAR" "$OUT_DIR/naomi-linux-modules-${KREL}.tar.gz"
cp -f "$REPO_ROOT/installer/install.sh" "$OUT_DIR/install.sh"
cp -f "$REPO_ROOT/installer/sign-release-manifest.py" "$OUT_DIR/sign-release-manifest.py"

tar --sort=name --owner=0 --group=0 --numeric-owner -cJf "$OUT_DIR/naomi-linux-gpl-source-${VERSION}.tar.xz" \
    -C "$REPO_ROOT" kernel device/sm-g985f/uniloader LICENSES LICENSE THIRD_PARTY_NOTICES.md

echo "=== [5/6] Generating CycloneDX 1.5 SBOM & SLSA Build Provenance ==="
python3 "$REPO_ROOT/scripts/generate-sbom.py" \
    --version "$VERSION" \
    --kernel-release "$KREL" \
    --installed-packages "$OUT_DIR/naomi-linux-installed-packages.tsv" \
    --release-dir "$OUT_DIR" \
    --output-sbom "$OUT_DIR/naomi-linux-sbom.cdx.json" \
    --output-provenance "$OUT_DIR/naomi-linux-provenance.intoto.json"

echo "=== [6/6] Computing SHA256SUMS.txt & verifying release ==="
(
    cd "$OUT_DIR"
    rm -f SHA256SUMS.txt
    find . -maxdepth 1 -type f ! -name SHA256SUMS.txt -printf '%f\n' | sort | xargs sha256sum > SHA256SUMS.txt
)

bash "$REPO_ROOT/scripts/verify-release.sh" "$OUT_DIR"
echo "=== NAOMI LINUX RELEASE BUILD COMPLETE: $OUT_DIR ==="
