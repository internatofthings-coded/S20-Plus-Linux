# Building Naomi Linux from Source

Naomi Linux is independently reproducible and builds without host `root`/`sudo` privileges.

## Host Build Dependencies

- Cross-compiler & kernel tools: `aarch64-linux-gnu-gcc`, `make`, `bc`, `bison`, `flex`, `perl`, `dtc`, `git`
- Boot image tools: `mkbootimg`, `unpack_bootimg`, `avbtool`, `cpio`
- Rootfs & packaging tools: `qemu-system-aarch64`, `mke2fs` (`e2fsprogs`), `debugfs`, `e2fsck`, `zstd`, `tar`, `xz`, `python3`, `ar` (`binutils`), `dpkg`, `openssl`, `curl`

## 1. Download Verified Upstream Sources

1. Download upstream Linux `6.12.119` LTS (`linux-6.12.119.tar.xz` + `sha256sums.asc`) from `https://cdn.kernel.org/pub/linux/kernel/v6.x/` and verify the SHA-256 checksum.
2. Clone upstream `uniLoader` at commit `0bd1dd1`:
   ```bash
   git clone https://github.com/ivoszbg/uniLoader.git build/sources/uniLoader
   git -C build/sources/uniLoader checkout 0bd1dd1
   ```
3. Download official Debian 13 (`trixie`, `trixie-updates`, `trixie-security`) `Release` + `Packages.xz` metadata into `build/sources/debian-meta/` and run the verified pool resolver:
   ```bash
   python3 rootfs/fetch-debian-pool.py \
     --meta-dir build/sources/debian-meta \
     --pool-dir build/sources/debian-pool \
     --base-sha256 rootfs/packages/debian-trixie-base.sha256 \
     --wifi-sha256 rootfs/packages/debian-trixie-wifi.sha256 \
     --bootstrap-tar build/sources/bootstrap-stage1.tar \
     --sysroot-dir build/sources/arm64-sysroot
   ```

## 2. Build the Kernel, DTB, Modules & N-005 Compatibility Shim

```bash
NAOMI_LINUX_TARBALL=build/sources/linux-6.12.119.tar.xz \
NAOMI_KERNEL_OUT=build/kernel \
bash scripts/build-kernel.sh

make -C userspace/uinput-filter SYSROOT="$(pwd)/build/sources/arm64-sysroot" all
cp userspace/uinput-filter/libnaomi_uinput_filter.so build/libnaomi_uinput_filter.so
```

## 3. Build the Complete Release Bundle (Boot, Recovery, Rootfs, SBOM, Provenance)

```bash
NAOMI_VERSION=v0.1.0-public \
NAOMI_LINUX_TARBALL=build/sources/linux-6.12.119.tar.xz \
NAOMI_KERNEL_IMAGE=build/kernel/Image \
NAOMI_MODULES_TAR="build/kernel/naomi-linux-modules-$(cat build/kernel/kernel.release).tar.gz" \
NAOMI_KERNEL_RELEASE="$(cat build/kernel/kernel.release)" \
NAOMI_DEBIAN_POOL=build/sources/debian-pool \
NAOMI_WIFI_POOL=build/sources/debian-pool \
NAOMI_DEBIAN_META=build/sources/debian-meta \
NAOMI_DEBIAN_SRC_POOL=build/sources/debian-src-pool \
NAOMI_BOOTSTRAP_TAR=build/sources/bootstrap-stage1.tar \
NAOMI_UNILOADER_SRC=build/sources/uniLoader \
NAOMI_UINPUT_FILTER_SO=build/libnaomi_uinput_filter.so \
bash scripts/build-release.sh
```

## 4. Run Full Verification & Qualification Suites

```bash
bash tests/test-static-config.sh
python3 security/audit-secret-scan.py .
python3 tests/test-display-and-motd.py
python3 tests/test-usb-ttygs0.py
python3 tests/test-offline-qualification.py
bash tests/test-rootfs-offline.sh \
  release-out/v0.1.0-public/naomi-linux-debian13-arm64-rootfs.tar.zst \
  build/test-images/naomi-linux-debian13-arm64.ext4
bash tests/test-firstboot-qemu.sh \
  build/kernel/Image \
  release-out/v0.1.0-public/naomi-linux-sm-g985f-initramfs.cpio \
  build/test-images/naomi-linux-debian13-arm64.ext4
```
