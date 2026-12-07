# Proprietary Firmware Policy & User-Side Extraction (SM-G985F)

**Naomi Linux does NOT distribute proprietary Samsung or Broadcom firmware binaries.**

Redistribution rights for Samsung stock partition images and Broadcom BCM4375 Wi-Fi/Bluetooth firmware blobs are not granted under an open-source license. Accordingly, this repository and its release artifacts contain **zero** proprietary firmware files.

## Required User-Side Firmware for Wi-Fi (BCM4375)

To enable the onboard Broadcom BCM4375 (`wlp1s0`) Wi-Fi adapter after installing Naomi Linux, extract the firmware and NVRAM calibration files from **your own** Samsung Galaxy S20+ (`SM-G985F`) stock `vendor` partition backup (or lawfully obtained stock firmware for your device):

| Target Path on Naomi Linux | Purpose |
|---|---|
| `/lib/firmware/brcm/brcmfmac4375-pcie.bin` | BCM4375B1 Wi-Fi firmware |
| `/lib/firmware/brcm/brcmfmac4375-pcie.txt` | Board-specific NVRAM calibration |
| `/lib/firmware/brcm/brcmfmac4375-pcie.clm_blob` | Regulatory CLM blob (if present on stock vendor) |

## Extraction Procedure

Run the included helper against a mounted read-only copy of your own stock `vendor` image:

```bash
bash firmware/extract-bcm4375-firmware.sh /path/to/mounted-stock-vendor /path/to/output-brcm-dir
```

Then copy the extracted files into `/lib/firmware/brcm/` on your installed Naomi Linux device with `root:root` ownership and `0644` permissions, and reload the `brcmfmac` module (or reboot).

> **Warning:** Never share or publish your device's `efs`, `sec_efs`, IMEI, or MAC address calibration files.
