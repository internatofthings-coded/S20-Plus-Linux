# Known Limitations & Open Gates — Naomi Linux (`v0.1.0-public` Experimental Pre-Release)

1. **Experimental & Not Physically Qualified on `SM-G985F` Hardware:**
   - `v0.1.0-public` is an **experimental pre-release**. Although the release passed **Static**, **Offline/Synthetic (20/20 checks & 106/106 M5 installer security tests)**, and **QEMU ARM64** first-boot qualification, the independently built public `boot.img`, `recovery.img`, and Debian 13 rootfs have **NOT** yet been flashed or tested on physical `SM-G985F` hardware.
2. **Incomplete Recovery SSH Installation Mechanism (Manual Install Supported):**
   - Live automated `--install` and `--reinstall` in `installer/install.sh` expect an authenticated SSH server (`root@172.16.42.1`) and `/usr/local/sbin/naomi-recovery-attest` inside the USB recovery environment.
   - The current clean recovery initramfs (`device/sm-g985f/recovery/build-recovery-initramfs.py`) intentionally ships with **zero pre-baked private keys** and does **not** yet bundle `sshd` or host-generated per-session ephemeral recovery key injection. Static reusable SSH/attestation private keys must never be embedded in a publicly downloadable recovery image.
   - Testers can install the prebuilt release manually without compiling using [docs/INSTALL.md](INSTALL.md).
3. **Pending Independent Third-Party Security Review:**
   - Independent third-party security review of the kernel patches, M5 installer, fastboot guard, recovery attestation architecture, `ttyGS0` supervisor, `libnaomi_uinput_filter.so`, and rootfs hardening is pending and required before stable promotion.
4. **Automated Installer Preserved Fail-Closed (Pending Publisher Key Enrollment):**
   - `installer/install.sh` intentionally **fails closed** (`UNCONFIGURED_ENROLL_PRODUCTION_RELEASE_KEY`, `NAOMI_ALLOW_SYNTHETIC_QUALIFICATION=0`) until a dedicated public-edition offline Ed25519 publisher signing keypair (never reusing personal keys) is generated and enrolled.
5. **Unsigned AVB Integrity Verification vs. Cryptographic Publisher Authentication (N-009 Policy):**
   - Boot and recovery images carry an unsigned AVB SHA-256 hash footer (`--algorithm NONE`, rollback index `0`, `Authentication Block: 0 bytes`) to avoid altering device bootloader trust chains or triggering irreversible rollback fuses.
   - This AVB footer verifies payload **integrity** only (detects corruption) and provides **neither** cryptographic publisher authentication **nor** device-enforced Verified Boot.
   - `SHA256SUMS.txt` verifies HTTPS download integrity from GitHub Releases; offline cryptographic publisher authentication (`release-manifest.json.sig`) awaits production Ed25519 key enrollment and authenticates host downloads only.
6. **Proprietary Wi-Fi Firmware Excluded:**
   - Broadcom BCM4375 Wi-Fi firmware and NVRAM are not redistributed. Users must extract them lawfully from their own device (`firmware/README.md`).
7. **Buffyboard On-Screen Keyboard Binary Not Packaged in Debian 13 `main`:**
   - Debian 13 (`trixie`) `main` does not ship a `buffyboard` `.deb`. Naomi Linux provides the reviewed N-005 `/dev/uinput` compatibility shim (`userspace/uinput-filter/naomi_uinput_filter.c`), udev confinement (`99-naomi-uinput.rules`), hardened `naomi-buffyboard.service`, and upstream patch notes in [userspace/buffyboard/README.md](../userspace/buffyboard/README.md).
8. **Charger I2C Watchdog (`WDTEN`) & Unverified Physical Cutoffs:**
   - `max77705` charger I2C watchdog is disabled in the current driver; hardware die thermal regulation, `4.38 V` CV, and `10h` `FCHGTIME` remain active. Live overheat/overcharge fault actuation has not been physically forced.
9. **Unsupported Subsystems:**
   - Mali-G77 3D GPU acceleration, audio, cameras, cellular modem, and suspend-to-RAM are unsupported.
