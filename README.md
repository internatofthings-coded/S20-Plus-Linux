# Naomi Linux — Public Distribution Edition

Native **Debian 13 (`trixie`) ARM64** Linux distribution for the **Samsung Galaxy S20+ (`SM-G985F`, Exynos 990 / `y2s`)**.

Naomi Linux provides pre-built Android boot v2 images (`uniLoader` + Linux `6.12.119` LTS + `exynos990-y2s.dtb` + clean initramfs), a reproducible Debian 13 ARM64 root filesystem built from scratch, and a security-hardened installer so compatible device owners can run native Linux without compiling the kernel themselves.

## Supported Hardware

- **Device:** Samsung Galaxy S20+ (`SM-G985F`, Exynos 990 / `y2s` ONLY)
- **Bootloader:** Unlocked bootloader with **LK3rd** fastboot support
- **Incompatible devices** (Qualcomm Snapdragon `SM-G986U`/`SM-G986B`, other Galaxy models) are explicitly rejected by the installer.

See [docs/HARDWARE-COMPATIBILITY.md](docs/HARDWARE-COMPATIBILITY.md) and [docs/KNOWN-LIMITATIONS.md](docs/KNOWN-LIMITATIONS.md) for the exact status of verified vs. offline-qualified vs. unsupported hardware subsystems.

## Security & Privacy Highlights

- **Zero personal data or pre-baked credentials:** No SSH host keys, no default passwords, empty `/etc/machine-id` generated on first boot, SSH key-only authentication.
- **Kernel hardening (Boot-056 patch series):** MAX77705 charger fail-safe (N-004), unprivileged `/dev/uinput` OSK allowlist & SysRq exclusion (N-005), BCM4375 S2MPU 64 KiB isolated DMA pool & fail-closed quarantine (N-001/N-002), Exynos ACPM SRAM bounds validation (N-003), UFS physical/DMA address redaction & `CONFIG_SECURITY_DMESG_RESTRICT=y` (N-006).
- **Installer hardening (M5):** Mandatory pinned Ed25519 signed release manifests (N-007), private `0700` staging & point-of-use TOCTOU re-verification (N-008), pinned recovery SSH host key & fastboot serial+nonce attestation + remote UFS geometry verification (N-010).
- **Zero proprietary blobs:** No Samsung stock firmware or Broadcom BCM4375 Wi-Fi binaries are distributed. See [firmware/README.md](firmware/README.md) for lawful user-side extraction from your own device.

## Repository Layout

- `kernel/` — Linux 6.12.119 LTS patch series (22 patches), `exynos990-y2s_defconfig`, `exynos990-y2s.dts`, and GPL-2.0 `boros_oled` driver.
- `device/` — SM-G985F hardware metadata, GPL-2.0 `uniLoader` y2s board patches, and clean Debian 13 initramfs builder.
- `rootfs/` — Reproducible unprivileged QEMU ARM64 Debian 13 rootfs builder, verified package SHA-256 allowlists, and clean system overlay.
- `firmware/` — Proprietary firmware policy and user-side BCM4375 extraction helper.
- `installer/` — Hardened fastboot/recovery installer (`install.sh`) and deterministic Ed25519 manifest signing tool.
- `security/` — Runtime `sysctl`, hardened `sshd`, default-deny `nftables`, threat model, and recursive secret/privacy scanner.
- `scripts/` — Reproducible kernel, boot image, SBOM/provenance, and release build/verification scripts.
- `tests/` — Static validation, offline installer security suite (45 tests), rootfs offline audit, and QEMU ARM64 first-boot test.
- `docs/` — Installation, recovery, build, hardware compatibility, limitations, and audit reports.

## Quick Links

- [Installation Guide](docs/INSTALL.md)
- [Recovery & Rollback](docs/RECOVERY.md)
- [Building from Source](docs/BUILD.md)
- [Security Policy](SECURITY.md)
- [Third-Party Notices & Licensing](THIRD_PARTY_NOTICES.md)
