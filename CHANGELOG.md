# Changelog

## v0.1.0-public (Release Candidate — Pending Physical Hardware Qualification & Publication Approval)

- Independently built Linux `6.12.119-naomi056-public` LTS ARM64 kernel with all 22 Exynos 990 hardware & Boot-056 security hardening patches (N-001 through N-006, 384-slab preallocated S2MPU bounce pool with bounded async refill to 512 slabs) plus `CONFIG_FONT_TER16x32=y` and `CONFIG_FRAMEBUFFER_CONSOLE_ROTATION=y`.
- 100% open-source Android boot v2 image (`naomi-linux-sm-g985f-boot.img`) and clean USB recovery boot image (`naomi-linux-sm-g985f-recovery.img`) built with upstream `ivoszbg/uniLoader` (`0bd1dd1`) + `exynos990-y2s.dtb` + deterministic gzipped Debian 13 initramfs (zero proprietary Samsung blobs).
- Clean Debian 13 (`trixie`) ARM64 root filesystem built from scratch in unprivileged ARM64 QEMU from official SHA-256-verified Debian packages, including preinstalled default-deny `nftables` enabled before networking, Wi-Fi userspace tools, and high-DPI Terminus console fonts.
- M5 hardened installer (`installer/install.sh`) with pinned Ed25519 manifest verification, immutable synthetic/production channel separation, independent read-only/allowlisted `fastboot-guard.sh`, FIFO-safe `O_NONBLOCK`/`O_NOFOLLOW` TOCTOU protections, recovery attestation helper (`naomi-recovery-attest`), 106 automated security tests, and 20 structured offline qualification checks.
- Non-blocking USB composite gadget (`usb0` ECM + `ttyGS0` ACM) and UDC-aware `naomi-ttygs0-getty.py` supervisor preserving battery-only boot and USB disconnect/reconnect.
- Reviewed ARM64 N-005 `/dev/uinput` compatibility filter (`libnaomi_uinput_filter.so`) and hardened `naomi-buffyboard.service` without weakening kernel uinput confinement.
- Public usability suite: interactive first-boot onboarding (`naomi-setup`), configurable console font/orientation/OSK viewport manager (`naomi-display-ctl`), and width-/SSH-/monochrome-aware adaptive MOTD (`naomi-motd`).
- CycloneDX 1.5 SBOM, SLSA v1 build provenance, SHA-256 checksums, and corresponding GPL source archive.
