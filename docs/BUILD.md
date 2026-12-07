# Building Naomi Linux from Source

Naomi Linux is completely reproducible and builds without host `root`/`sudo` privileges.

## Host Build Dependencies

- Cross-compiler: `aarch64-linux-gnu-gcc`, `make`, `bc`, `bison`, `flex`, `dtc`
- Boot image tools: `mkbootimg`, `avbtool`, `cpio`, `git`, `patch`
- Rootfs tools: `qemu-system-aarch64`, `mke2fs` (`e2fsprogs`), `debugfs`, `e2fsck`, `zstd`, `tar`, `python3`, `ar` (`binutils`)

## 1. Build the Kernel, DTB, and All 480 Modules

Download upstream Linux `6.12.119` LTS (`linux-6.12.119.tar.xz` from `kernel.org`, verified against upstream PGP signature), then run:

```bash
NAOMI_LINUX_TARBALL=/path/to/linux-6.12.119.tar.xz \
bash scripts/build-kernel.sh
```

## 2. Build the Boot Image (`uniLoader` + Clean Initramfs + Android Boot v2)

Clone upstream `SoMainline/uniLoader` at commit `0bd1dd1`, provide your verified Debian 13 ARM64 `.deb` pool, and run:

```bash
NAOMI_KERNEL_IMAGE=build/kernel/Image \
NAOMI_DTB_PATH=build/kernel/exynos990-y2s.dtb \
NAOMI_DEBIAN_POOL=/path/to/debian-trixie-arm64-pool \
NAOMI_UNILOADER_SRC=/path/to/uniLoader \
bash scripts/build-bootimg.sh
```

## 3. Build the Fresh Debian 13 ARM64 Rootfs in Unprivileged QEMU

```bash
NAOMI_KERNEL_IMAGE=build/kernel/Image \
NAOMI_MODULES_TAR=build/kernel/naomi-linux-modules-*.tar.gz \
NAOMI_KERNEL_RELEASE="$(cat build/kernel/kernel.release)" \
NAOMI_DEBIAN_POOL=/path/to/debian-trixie-arm64-pool \
NAOMI_WIFI_POOL=/path/to/debian-trixie-wifi-pool \
NAOMI_BOOTSTRAP_TAR=/path/to/bootstrap-stage1.tar \
bash rootfs/build-rootfs.sh
```

## 4. Build Full Release Bundle + SBOM + Provenance

Use `scripts/build-release.sh` with the environment variables above, then validate with:

```bash
bash tests/test-static-config.sh
python3 security/audit-secret-scan.py .
python3 tests/test-installer-offline.py
bash tests/test-rootfs-offline.sh release-out/v0.1.0-public/naomi-linux-debian13-arm64-rootfs.tar.zst build/test-images/naomi-linux-debian13-arm64.ext4
bash tests/test-firstboot-qemu.sh /path/to/Image release-out/v0.1.0-public/naomi-linux-sm-g985f-initramfs.cpio build/test-images/naomi-linux-debian13-arm64.ext4
```
