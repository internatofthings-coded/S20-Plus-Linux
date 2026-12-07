# Known Limitations — Naomi Linux (`v0.1.0-public`)

1. **Pending Physical Hardware Qualification (Required for Stable Release):**
   - The independently compiled public kernel (`6.12.119-naomi056-public`), 100% open-source Android boot v2 image, USB recovery image, and fresh Debian 13 ARM64 rootfs have passed **Static**, **Offline/Synthetic**, and **QEMU ARM64** qualification, but have **not yet been flashed or booted on physical SM-G985F hardware**.
2. **Production Public-Edition Signing Key Enrollment Required Before Publication:**
   - `installer/install.sh` intentionally **fails closed** (`UNCONFIGURED_ENROLL_PRODUCTION_RELEASE_KEY`, `NAOMI_ALLOW_SYNTHETIC_QUALIFICATION=0`) until the release administrator generates a dedicated public-edition offline Ed25519 signing keypair (separate from any personal signing key) and enrolls its public key PEM + SPKI SHA-256 fingerprint.
   - Similarly, the clean public USB recovery image ships with **zero pre-baked SSH host or attestation private keys**; dedicated public recovery keys must be provisioned at signed release assembly.
3. **Proprietary Wi-Fi Firmware Excluded:**
   - Broadcom BCM4375 Wi-Fi firmware and NVRAM are not redistributed. Users must extract them lawfully from their own device (`firmware/README.md`).
4. **Unsigned Bootloader AVB Chain (N-009 Policy):**
   - `naomi-linux-sm-g985f-boot.img` and `naomi-linux-sm-g985f-recovery.img` use an AVB SHA-256 hash footer with `--algorithm NONE` (rollback index `0`) to avoid altering device bootloader trust chains or triggering irreversible rollback fuses. Host-side release manifest signatures verify downloads on the host computer and do **not** provide device-enforced Verified Boot.
5. **Buffyboard On-Screen Keyboard Binary Not Packaged in Debian 13 `main`:**
   - Debian 13 (`trixie`) `main` does not ship a `buffyboard` `.deb`. Naomi Linux preinstalls the reviewed ARM64 N-005 uinput compatibility shim (`/usr/local/lib/naomi/libnaomi_uinput_filter.so`), udev confinement (`99-naomi-uinput.rules`), and hardened `naomi-buffyboard.service`, alongside upstream build/patch instructions in [userspace/buffyboard/README.md](../userspace/buffyboard/README.md).
6. **Charger I2C Watchdog (`WDTEN`) & Unverified Physical Cutoffs:**
   - `max77705` charger I2C watchdog is disabled in the current driver; hardware die thermal regulation, `4.38 V` CV, and `10h` `FCHGTIME` remain active. Live overheat/overcharge fault actuation has not been physically forced.
7. **Unsupported Subsystems:**
   - Mali-G77 3D GPU acceleration, audio, cameras, cellular modem, and suspend-to-RAM are unsupported.
