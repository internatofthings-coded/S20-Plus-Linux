# Download & Manual Installation Guide — Samsung SM-G985F (`v0.1.0-public` Experimental Pre-Release)

> [!CAUTION]
> **EXPERIMENTAL PRE-RELEASE — NOT PHYSICALLY QUALIFIED — DATA LOSS WARNING**
>
> - **Not Physically Qualified:** Independently built `v0.1.0-public` images passed **Static**, **Offline/Synthetic**, and **ARM64 QEMU** qualification only; they have **NOT** yet been flashed or booted on physical `SM-G985F` hardware.
> - **Data Loss & Irreversible Bootloader Unlock:** Installing Naomi Linux replaces the `boot` partition and formats `userdata` (`sda32`). Unlocking the bootloader permanently trips Samsung Knox (`0x1`) and voids warranty. Back up all personal data plus `boot`, `efs`, and `sec_efs` before proceeding.
> - **Automated Installer Preserved Fail-Closed:** `installer/install.sh` intentionally **fails closed** until dedicated public Ed25519 publisher signing keys are enrolled and ephemeral-key recovery SSH provisioning is implemented. Use the manual workflow below to install prebuilt binaries without compiling.

> [!IMPORTANT]
> **Integrity Verification vs. Publisher Authentication:**
> - **Unsigned AVB Hash Footer (`--algorithm NONE`, rollback index `0`):** Verifies `boot.img` / `recovery.img` payload hash integrity only (detects corruption). It does **NOT** provide cryptographic publisher authentication or device-enforced Verified Boot (`Authentication Block: 0 bytes`).
> - **`SHA256SUMS.txt` over HTTPS:** Verifies bit-exact downloads from GitHub Releases; it does **NOT** replace offline publisher key signing.
> - **Pinned Ed25519 Manifest Signing (`install.sh`):** Authenticates host-side downloads from the publisher (currently **not enrolled / fail-closed**). Even when enrolled, host-side signatures do **NOT** create device-enforced Verified Boot.

---

## Prerequisites

- **Hardware:** Samsung Galaxy S20+ **`SM-G985F` (Exynos 990 / `y2s`) ONLY** — unlocked bootloader with **LK3rd** fastboot installed.
- **Host:** Linux PC with `fastboot`, `sha256sum`, and a USB-C data cable.
- **Recovery Input / Transfer:** Because the keyless `v0.1.0-public` recovery image does not yet run `sshd`, manual provisioning requires either:
  - A **USB-OTG keyboard** (to interact with the recovery console) + either a **microSD card** or **USB Ethernet (`usb0`)**, **or**
  - An existing Linux/recovery shell on the device (e.g., TWRP/existing Linux) to format and extract the rootfs before flashing `boot.img`.

---

## Step 1 — Download & Verify Prebuilt Files (No Compilation Required)

Download these 5 files (~206 MiB total) from the `v0.1.0-public` GitHub Release into an empty directory on your Linux host:

- `naomi-linux-sm-g985f-boot.img` (57 MiB)
- `naomi-linux-sm-g985f-recovery.img` (57 MiB)
- `naomi-linux-debian13-arm64-rootfs.tar.zst` (92 MiB)
- `fastboot-guard.sh` (4.6 KiB)
- `SHA256SUMS.txt` (2.0 KiB)

Verify every downloaded file's SHA-256 checksum (do **not** proceed if any check fails):

```bash
sha256sum -c SHA256SUMS.txt --ignore-missing
chmod +x fastboot-guard.sh
```

---

## Step 2 — Verify Target Device in LK3rd Fastboot (Read-Only)

Boot your `SM-G985F` into **LK3rd fastboot mode**, connect USB-C, and verify model and bootloader using the read-only guard:

```bash
./fastboot-guard.sh --mode read-only -- devices
./fastboot-guard.sh --mode read-only -- getvar product
./fastboot-guard.sh --mode read-only -- getvar version-bootloader
```

Confirm:
- Exactly **one** device is listed.
- `product` matches `y2s`, `SM-G985F`, or `exynos990` (stop immediately on any other model).
- `version-bootloader` identifies **LK3rd**.

---

## Step 3 — Boot Keyless Recovery & Verify UFS Partition Geometry

Boot `naomi-linux-sm-g985f-recovery.img` into RAM (non-destructive — does not modify any flash partition):

```bash
./fastboot-guard.sh --mode safe-flash -- boot naomi-linux-sm-g985f-recovery.img
```

Inside the recovery shell (or an existing device recovery shell), verify the exact `SM-G985F` UFS partition table before touching `userdata`:

```sh
grep -E '^(PARTNAME|PARTN|PARTUUID)=' /sys/class/block/sda13/uevent /sys/class/block/sda32/uevent /sys/class/block/sda33/uevent
```

Confirm ALL of the following match before formatting:
- `sda13`: `PARTNAME=lk3rd`
- `sda32`: `PARTNAME=userdata`, `PARTN=32`, `PARTUUID=52444e41-494f-2044-7573-657264617461`
- `sda33`: `PARTNAME=boot`

---

## Step 4 — Format `userdata` & Extract Debian 13 ARM64 Rootfs

Format `userdata` (`sda32`) with label `naomi-root` and mount it:

```sh
DEV="/dev/disk/by-partuuid/52444e41-494f-2044-7573-657264617461"
mkfs.ext4 -F -L naomi-root "$DEV"
mkdir -p /mnt/naomi
mount "$DEV" /mnt/naomi
```

Transfer `naomi-linux-debian13-arm64-rootfs.tar.zst` to the device using **either** method below:

### Option A — Offline microSD Card (Recommended)

Copy `naomi-linux-debian13-arm64-rootfs.tar.zst` and `SHA256SUMS.txt` onto a microSD card on your host, insert it into the S20+ microSD slot, and verify + extract directly from recovery:

```sh
mkdir -p /mnt/sd
mount -o ro /dev/mmcblk0p1 /mnt/sd
(cd /mnt/sd && grep 'naomi-linux-debian13-arm64-rootfs.tar.zst' SHA256SUMS.txt | sha256sum -c -)
tar --zstd -xpf /mnt/sd/naomi-linux-debian13-arm64-rootfs.tar.zst -C /mnt/naomi
sync && umount /mnt/sd /mnt/naomi
```

### Option B — Point-to-Point USB Ethernet (`usb0`, Using Built-In `bash /dev/tcp`)

1. On your **Linux host**, configure the USB Ethernet link and stream the rootfs tarball over a one-shot TCP listener:
   ```bash
   sudo ip addr add 172.16.42.2/24 dev usb0 2>/dev/null || true
   sudo ip link set usb0 up
   python3 -c 'import socket; s=socket.create_server(("172.16.42.2",9000)); c,_=s.accept(); c.sendfile(open("naomi-linux-debian13-arm64-rootfs.tar.zst","rb")); c.close(); s.close()'
   ```
2. In the **recovery shell** (`usb0` is preconfigured at `172.16.42.1/24`), receive into `/mnt/naomi/.rootfs.tar.zst`, verify its SHA-256 against `SHA256SUMS.txt`, extract, and delete the archive:
   ```sh
   bash -c 'cat < /dev/tcp/172.16.42.2/9000 > /mnt/naomi/.rootfs.tar.zst'
   sha256sum /mnt/naomi/.rootfs.tar.zst
   # Verify the printed digest matches naomi-linux-debian13-arm64-rootfs.tar.zst in SHA256SUMS.txt!
   tar --zstd -xpf /mnt/naomi/.rootfs.tar.zst -C /mnt/naomi
   rm -f /mnt/naomi/.rootfs.tar.zst
   sync && umount /mnt/naomi
   ```

---

## Step 5 — Flash `boot` Only & Reboot

Reboot back into **LK3rd fastboot mode** and flash **only** the `boot` partition using `fastboot-guard.sh` (which blocks writes to `sboot`, `pit`, `efs`, `sec_efs`, `modem`, `lk3rd`, `vbmeta`, `dtbo`, etc.):

```bash
./fastboot-guard.sh --mode safe-flash -- flash boot naomi-linux-sm-g985f-boot.img
./fastboot-guard.sh --mode safe-flash -- reboot
```

*(If your specific S-Boot/LK3rd firmware revision requires your device's stock outer DTB/ramdisk stub, repack locally using your own stock `boot.img` backup: see [docs/RECOVERY.md](RECOVERY.md).)*

---

## Step 6 — First Boot & Post-Install

On first boot:
- Default-deny `nftables` (`policy drop` inbound) activates before networking and SSH.
- Unique `/etc/machine-id` and `0600` `/etc/ssh/ssh_host_ed25519_key` are generated automatically; `root` and `naomi` passwords ship locked.
- Complete local interactive onboarding (`naomi-setup`) on `tty1`, or enroll an SSH key for `naomi` over USB Ethernet (`172.16.42.1`) / USB serial (`ttyGS0`).
- To enable onboard Broadcom BCM4375 Wi-Fi, extract firmware lawfully from your own stock `vendor` backup (`firmware/README.md`).

---

## Automated M5 Installer (`installer/install.sh`) — Fail-Closed Status & Developer Verification

`installer/install.sh` is **intentionally preserved fail-closed** (`NAOMI_PINNED_RELEASE_PUBKEY_SHA256="UNCONFIGURED_ENROLL_PRODUCTION_RELEASE_KEY"`, `NAOMI_ALLOW_SYNTHETIC_QUALIFICATION=0`) until:
1. Dedicated public-edition offline Ed25519 publisher signing keys are generated and enrolled.
2. Recovery SSH (`sshd`) with host-generated per-session ephemeral keys is added to `recovery.img`.
3. Independent third-party security review and physical `SM-G985F` hardware qualification are completed.

Developers and reviewers can inspect and test the M5 installer offline without touching any device:

```bash
less installer/install.sh
less installer/fastboot-guard.sh
python3 tests/test-installer-offline.py
python3 tests/test-offline-qualification.py
```
