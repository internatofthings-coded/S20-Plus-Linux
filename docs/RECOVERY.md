# Recovery & Rollback Guide — Naomi Linux (SM-G985F)

## Boot-Only Repair (Preserves Debian Rootfs & User Data)

If the kernel/boot image fails to boot after an update, boot the phone into **LK3rd fastboot mode** and reflash only the `boot` partition:

```bash
bash installer/install.sh --repair-boot --release-dir /path/to/verified-release
```

Or flash a previously known-good `boot.img` directly after verifying its SHA-256 checksum:

```bash
sha256sum -c SHA256SUMS.txt
fastboot flash boot naomi-linux-sm-g985f-boot.img
fastboot reboot
```

## Rollback to Stock Android

To return to stock Samsung firmware:
1. Boot the device into Samsung Download Mode (Odin / Heimdall mode).
2. Flash your own verified stock `SM-G985F` `AP` / `BL` / `CP` / `CSC` firmware package via Heimdall or Odin.

> **Verification Boundary:** Only `boot` partition reflashing via LK3rd fastboot has been tested on prior Naomi builds. Full stock-Android restoration has NOT been executed during this offline build and depends on your own verified stock backup.

## Stock Outer Stub Repacking (If Required by S-Boot)

The public `naomi-linux-sm-g985f-boot.img` uses 100% open-source `uniLoader` + `exynos990-y2s.dtb` with zero proprietary Samsung outer stubs. If your specific S-Boot/LK3rd firmware revision requires your device's stock outer DTB/ramdisk stub in the Android boot v2 header, repack locally using your own stock `boot.img` backup:

```bash
bash scripts/repack-stock-stub.sh naomi-linux-sm-g985f-uniLoader /path/to/your-stock-boot.img boot-repacked.img
```
