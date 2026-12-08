# Known Limitations & Open Gates — Naomi Linux (`v0.1.0-alpha.1` Developer Preview)

1. **Experimental & Physically Unqualified (Not Ready for End Users):**
   - `v0.1.0-alpha.1` is an early public **source-only developer preview**. Although the frozen local qualification candidate (`qualification-candidate-d3cd22d`) passed **Static**, **Offline/Synthetic**, and **QEMU ARM64** verification, the independently built public `boot.img`, `recovery.img`, and Debian 13 rootfs have **NOT** been flashed or tested on physical `SM-G985F` hardware.
2. **Incomplete Recovery SSH Installation Mechanism:**
   - Live `--install` and `--reinstall` in `installer/install.sh` expect an authenticated SSH server (`root@172.16.42.1`) and `/usr/local/sbin/naomi-recovery-attest` inside the USB recovery environment.
   - The current clean recovery initramfs (`device/sm-g985f/recovery/build-recovery-initramfs.py`) intentionally ships with **zero pre-baked private keys** and does **not** yet bundle `sshd` or host-generated per-session ephemeral recovery key injection. Static reusable SSH/attestation private keys must never be embedded in a publicly downloadable recovery image.
3. **Pending Independent Security Review (Codex / Daybreak):**
   - Independent security review of the kernel patches, M5 installer, fastboot guard, recovery attestation architecture, `ttyGS0` supervisor, `libnaomi_uinput_filter.so`, and rootfs hardening is pending and required before binary publication.
4. **Pending Complete GPL / LGPL Corresponding-Source Archival (No Prebuilt Binaries Yet):**
   - Prebuilt binaries are **withheld** in `v0.1.0-alpha.1`. The local `naomi-linux-gpl-source-*.tar.xz` archive currently bundles Naomi's patches, configs, and scripts only; before distributing any prebuilt binaries publicly, complete corresponding source archives must be hosted for upstream Linux `6.12.119`, `ivoszbg/uniLoader@0bd1dd1`, and all matching Debian 13 (`trixie`) GPL/LGPL packages, along with full `GPL-3.0-or-later` and `LGPL-2.1-or-later` license texts.
5. **Production Public-Edition Signing Key Enrollment Required Before Live Flashing:**
   - `installer/install.sh` intentionally **fails closed** (`UNCONFIGURED_ENROLL_PRODUCTION_RELEASE_KEY`, `NAOMI_ALLOW_SYNTHETIC_QUALIFICATION=0`) until a dedicated public-edition offline Ed25519 keypair (never reusing personal Naomi keys) is generated and enrolled.
6. **Proprietary Wi-Fi Firmware Excluded:**
   - Broadcom BCM4375 Wi-Fi firmware and NVRAM are not redistributed. Users must extract them lawfully from their own device (`firmware/README.md`).
7. **Unsigned Bootloader AVB Chain (N-009 Policy):**
   - Boot images use an AVB SHA-256 hash footer with `--algorithm NONE` (rollback index `0`) to avoid altering device bootloader trust chains or triggering irreversible rollback fuses. Host-side release manifest signatures verify downloads on the host computer only and do **not** provide device-enforced Verified Boot.
8. **Buffyboard On-Screen Keyboard Binary Not Packaged in Debian 13 `main`:**
   - Debian 13 (`trixie`) `main` does not ship a `buffyboard` `.deb`. Naomi Linux provides the reviewed N-005 `/dev/uinput` compatibility shim (`userspace/uinput-filter/naomi_uinput_filter.c`), udev confinement (`99-naomi-uinput.rules`), hardened `naomi-buffyboard.service`, and upstream patch notes in [userspace/buffyboard/README.md](../userspace/buffyboard/README.md).
9. **Charger I2C Watchdog (`WDTEN`) & Unverified Physical Cutoffs:**
   - `max77705` charger I2C watchdog is disabled in the current driver; hardware die thermal regulation, `4.38 V` CV, and `10h` `FCHGTIME` remain active. Live overheat/overcharge fault actuation has not been physically forced.
10. **Unsupported Subsystems:**
    - Mali-G77 3D GPU acceleration, audio, cameras, cellular modem, and suspend-to-RAM are unsupported.
