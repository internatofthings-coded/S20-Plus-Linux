# Known Limitations — Naomi Linux (`v0.1.0-public`)

1. **Pending Physical Hardware Qualification (Phase E Gate):**
   - Kernel security patches **N-001, N-002, N-003, N-005, N-006** (Boot-056) and the 100% open-source public `boot.img` + clean initramfs + fresh Debian 13 rootfs have been **offline-qualified and QEMU-tested**, but have **NOT yet been flashed or booted on physical SM-G985F hardware** (awaiting explicit human approval).
2. **Production Release Signing Key Enrollment Required Before Live Flashing:**
   - `installer/install.sh` intentionally **fails closed** (`UNCONFIGURED_ENROLL_PRODUCTION_RELEASE_KEY`) until the release maintainer generates an offline Ed25519 signing key and pins its public key PEM + SPKI SHA-256 into `installer/install.sh` at publication time.
3. **Proprietary Wi-Fi Firmware Excluded:**
   - Broadcom BCM4375 Wi-Fi firmware and NVRAM are not redistributed. Users must extract them from their own device (`firmware/README.md`).
4. **Unsigned Bootloader AVB Chain (N-009 Policy):**
   - `naomi-linux-sm-g985f-boot.img` uses an AVB SHA-256 hash footer with `--algorithm NONE` (rollback index 0) to avoid altering device bootloader trust chains or triggering irreversible rollback fuses. Host-side cryptographic integrity is enforced by `installer/install.sh` via Ed25519 signed release manifests.
5. **Firewall Userspace Package (`nftables`):**
   - The kernel has `CONFIG_NF_TABLES=y` built in and `/etc/nftables.conf` ships with a default-deny inbound policy, but the `nftables` userspace binary is not in the minimal offline Debian 13 bootstrap pool. Users enabling network access should run `sudo apt update && sudo apt install -y nftables && sudo systemctl enable --now nftables`.
6. **Charger I2C Watchdog (`WDTEN`) & Unverified Physical Cutoffs:**
   - `max77705` charger I2C watchdog is disabled in the current driver; hardware die thermal regulation, `4.38 V` CV, and `10h` `FCHGTIME` remain active. Live overheat/overcharge fault actuation has not been physically forced.
7. **Unsupported Subsystems:**
   - Mali-G77 3D GPU acceleration, audio, cameras, cellular modem, and suspend-to-RAM are unsupported.
