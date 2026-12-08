# Experimental Installer Architecture & Developer Preview Guide (`v0.1.0-alpha.1`)

> [!CAUTION]
> **NOT READY FOR END USERS — EXPERIMENTAL DEVELOPER PREVIEW ONLY**
>
> - **Do NOT attempt end-user installation using `v0.1.0-alpha.1`.**
> - No prebuilt release binaries are published for `v0.1.0-alpha.1` (see [RELEASE-POLICY.md](RELEASE-POLICY.md)).
> - `installer/install.sh` intentionally **fails closed** (`UNCONFIGURED_ENROLL_PRODUCTION_RELEASE_KEY`) until dedicated public production signing keys are enrolled after review.
> - **Incomplete Recovery SSH Mechanism:** Live `--install` and `--reinstall` rely on an authenticated SSH session and `/usr/local/sbin/naomi-recovery-attest` inside `recovery.img`, but the current keyless recovery initramfs does **not** yet bundle `sshd` or host-generated per-session ephemeral key injection.
> - Independently built images are **NOT physically qualified** on `SM-G985F` hardware yet.

> **DATA LOSS & IRREVERSIBLE CHANGE WARNING (Future Qualified Releases):** Installing Naomi Linux replaces the Android `boot` partition and formats the `userdata` partition on your Samsung Galaxy S20+ (`SM-G985F`). Unlocking the bootloader trips Samsung Knox permanently (`0x1`) and voids warranty. Back up all personal data, `boot`, `efs`, and `sec_efs` before ever flashing a device.

> **UNSIGNED AVB LIMITATION:** Naomi Linux boot images include an AVB SHA-256 hash footer with `--algorithm NONE` (rollback index `0`) so the installer never modifies bootloader trust chains or triggers irreversible rollback fuses. Host-side Ed25519 release signatures authenticate downloads on the host computer only; they do **not** establish device-enforced Verified Boot.

## Manual Installation From Prebuilt Release Assets (No Compilation Required)

When prebuilt release assets are downloaded from a GitHub Release (`naomi-linux-sm-g985f-boot.img`, `naomi-linux-sm-g985f-recovery.img`, `naomi-linux-debian13-arm64-rootfs.tar.zst`, `fastboot-guard.sh`, and `SHA256SUMS.txt`), testers can install Naomi Linux on an unlocked `SM-G985F` (`y2s`) with **LK3rd** without compiling the kernel or rootfs:

1. **Verify SHA-256 checksums on your Linux host:**
   ```bash
   sha256sum -c SHA256SUMS.txt --ignore-missing
   chmod +x fastboot-guard.sh
   ```
2. **Confirm `SM-G985F` (`y2s`) in LK3rd fastboot mode (read-only):**
   ```bash
   ./fastboot-guard.sh --mode read-only -- devices
   ./fastboot-guard.sh --mode read-only -- getvar product
   ./fastboot-guard.sh --mode read-only -- getvar version-bootloader
   ```
3. **Boot the keyless USB recovery environment (non-destructive):**
   ```bash
   ./fastboot-guard.sh --mode safe-flash -- boot naomi-linux-sm-g985f-recovery.img
   ```
4. **Verify UFS `userdata` (`sda32`) geometry and extract the rootfs inside recovery:**
   Confirm `/sys/class/block/sda32/uevent` reports `PARTNAME=userdata`, `PARTN=32`, and `PARTUUID=52444e41-494f-2044-7573-657264617461` (`sda13=lk3rd`, `sda33=boot`), then format and extract:
   ```sh
   mkfs.ext4 -F -L naomi-root /dev/disk/by-partuuid/52444e41-494f-2044-7573-657264617461
   mount /dev/disk/by-partuuid/52444e41-494f-2044-7573-657264617461 /mnt/naomi
   tar --zstd -xpf /tmp/naomi-linux-debian13-arm64-rootfs.tar.zst -C /mnt/naomi
   sync && umount /mnt/naomi
   ```
5. **Flash ONLY the `boot` partition via `fastboot-guard.sh` and reboot:**
   ```bash
   ./fastboot-guard.sh --mode safe-flash -- flash boot naomi-linux-sm-g985f-boot.img
   ./fastboot-guard.sh --mode safe-flash -- reboot
   ```

## Developer Inspection & Offline Verification (`installer/install.sh`)

Developers and security reviewers can inspect the M5 installer and run offline read-only/synthetic verification suites without touching physical hardware:

```bash
# Inspect installer and independent fastboot guard
less installer/install.sh
less installer/fastboot-guard.sh

# Run full 106-test offline installer security suite and 20-check qualification harness
python3 tests/test-installer-offline.py
python3 tests/test-offline-qualification.py
```

## Intended End-User Flow (Blocked Until Post-Review Binary Release)

Once independent third-party security review, recovery SSH ephemeral key injection, full Debian 13 corresponding-source archival, physical `SM-G985F` qualification, and production signing key enrollment are complete, the automated installer is designed to:

1. Verify `SHA256SUMS.txt` and pinned Ed25519 production release manifest signatures (`release_channel="production"`) inside a private `0700` staging directory with `O_NOFOLLOW|O_NONBLOCK` and point-of-use TOCTOU re-verification.
2. Enforce read-only fastboot in `--check` / `--dry-run` via `installer/fastboot-guard.sh` and confirm a single `SM-G985F` (`y2s`) device in LK3rd fastboot mode.
3. Require explicit interactive `YES` confirmation before any destructive operation.
4. Boot the USB recovery environment, verify fastboot serial + fresh 256-bit nonce Ed25519 attestation over pinned SSH, and verify exact UFS `userdata` GPT PARTUUID (`52444e41-494f-2044-7573-657264617461`) and sector geometry before formatting.
5. Flash **only** the `boot` partition (`fastboot-guard.sh` blocks all writes to `sboot`, `pit`, `efs`, `sec_efs`, `modem`, `lk3rd`, `vbmeta`, `dtbo`, etc.).
6. On first boot: enforce default-deny `nftables` before networking, generate unique `/etc/machine-id` and `/etc/ssh/ssh_host_ed25519_key`, configure readable `16×32` console fonts, and launch interactive local `naomi-setup` onboarding on `tty1`.

For lawful user-side BCM4375 Wi-Fi firmware extraction from your own stock `vendor` backup, see [firmware/README.md](../firmware/README.md).
