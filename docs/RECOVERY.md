# Recovery & Rollback Guide — Naomi Linux (SM-G985F)

## Boot-Only Repair (Preserves Debian Rootfs & User Data)

If the kernel/boot image fails to boot after an update, boot the phone into **LK3rd fastboot mode** and reflash only the `boot` partition:

```bash
bash installer/install.sh --repair-boot --version v0.1.0-public --release-dir /path/to/verified-release
```

`installer/install.sh` enforces `installer/fastboot-guard.sh`, which permits flashing **only** the `boot` partition and refuses writes to `sboot`, `pit`, `efs`, `sec_efs`, `modem`, `lk3rd`, `vbmeta`, or `dtbo`.

Or flash a previously verified `boot.img` directly after verifying `SHA256SUMS.txt`:

```bash
sha256sum -c SHA256SUMS.txt
bash installer/fastboot-guard.sh --mode safe-flash -- flash boot naomi-linux-sm-g985f-boot.img
bash installer/fastboot-guard.sh --mode safe-flash -- reboot
```

## Rollback to Previous Signed Naomi Boot Image

```bash
bash installer/install.sh --rollback --version v0.1.0-public --release-dir /path/to/verified-release
```

## USB Serial (`ttyGS0`) & USB Ethernet (`usb0`) Recovery

When booted into Naomi Linux or the USB recovery image (`naomi-linux-sm-g985f-recovery.img`), connecting a USB-C cable to a Linux host exposes:
- **USB Ethernet (`usb0`):** `172.16.42.1/24` (assign `172.16.42.2/24` on the host, then `ssh <user>@172.16.42.1`)
- **USB Serial (`ttyGS0` / `/dev/ttyACM0` on host):** `115200 8N1` non-blocking serial recovery console managed by `naomi-ttygs0.service` (parks cleanly on battery-only boot and resumes automatically on USB reconnect).

## Rollback to Stock Android

To return to stock Samsung firmware:
1. Boot the device into Samsung Download Mode (Odin / Heimdall mode).
2. Flash your own verified stock `SM-G985F` `AP` / `BL` / `CP` / `CSC` firmware package via Heimdall or Odin.

> **Verification Boundary:** Only `boot` partition reflashing via LK3rd fastboot has been exercised on prior Naomi builds. Full stock-Android restoration has not been executed during offline qualification and depends on your own verified stock backup.

## Stock Outer Stub Repacking (If Required by S-Boot)

The public `naomi-linux-sm-g985f-boot.img` uses 100% open-source `uniLoader` + `exynos990-y2s.dtb` with zero proprietary Samsung outer stubs. If your specific S-Boot/LK3rd firmware revision requires your device's stock outer DTB/ramdisk stub in the Android boot v2 header, repack locally using your own stock `boot.img` backup:

```bash
bash scripts/repack-stock-stub.sh naomi-linux-sm-g985f-uniLoader /path/to/your-stock-boot.img boot-repacked.img
```
