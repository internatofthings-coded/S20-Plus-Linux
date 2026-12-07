# Naomi Linux — Public Distribution Edition

Native **Debian 13 (`trixie`) ARM64** Linux distribution for the **Samsung Galaxy S20+ (`SM-G985F`, Exynos 990 / `y2s`)**.

Naomi Linux delivers independently built, 100% open-source Android boot v2 images (`uniLoader` + Linux `6.12.119` LTS + `exynos990-y2s.dtb` + clean initramfs), a matching USB recovery image, a reproducible Debian 13 ARM64 root filesystem built from verified official Debian packages, and a security-hardened M5 installer so compatible device owners can install native Linux without compiling the kernel themselves.

> **Release Status:** Pre-publication Release Candidate (`v0.1.0-public`). Independently built and verified through **Static**, **Offline/Synthetic**, and **QEMU ARM64** qualification. **Physical SM-G985F hardware qualification** of the independently built public images and production Ed25519 key enrollment are required before stable publication.

## Supported Hardware

- **Device:** Samsung Galaxy S20+ (`SM-G985F`, Exynos 990 / `y2s` ONLY)
- **Bootloader:** Unlocked bootloader with **LK3rd** fastboot support
- **Incompatible devices** (Qualcomm Snapdragon `SM-G986U`/`SM-G986B`, S20 Ultra `z3s`, other Galaxy models) are explicitly rejected by the installer.

See [docs/HARDWARE-COMPATIBILITY.md](docs/HARDWARE-COMPATIBILITY.md) and [docs/KNOWN-LIMITATIONS.md](docs/KNOWN-LIMITATIONS.md) for the exact status of verified vs. offline/QEMU-qualified vs. unsupported hardware subsystems.

## Security & Privacy Highlights

- **Zero personal data or pre-baked credentials:** No SSH host keys, no default passwords, empty `/etc/machine-id` generated uniquely on first boot, SSH key-only authentication (`PasswordAuthentication no`, `PermitRootLogin no`).
- **Default-deny firewall offline at first boot:** Functional `nftables` userspace + kernel `CONFIG_NF_TABLES=y` with `/etc/nftables.conf` (`policy drop`) loaded before `network-pre.target` and `ssh.service` — no internet access required to establish baseline firewall protection.
- **Kernel hardening (Boot-056 patch series, 22 patches):**
  - **N-001 / N-002 / Boot-056:** BCM4375 S2MPU 64 KiB isolated DMA pool with 384 preallocated `GFP_KERNEL` slabs (bounded async refill to 512 slabs), fail-closed quarantine, and `pci_clear_master` DMA halt.
  - **N-003:** Exynos ACPM SRAM bounds, channel metadata, mailbox ID, and mutable queue index validation.
  - **N-004:** MAX77705 charger fail-closed disable, teardown ordering, and register readback verification.
  - **N-005:** Unprivileged `/dev/uinput` OSK key allowlist & SysRq exclusion, paired with a reviewed userspace N-005 compatibility shim (`libnaomi_uinput_filter.so`) so Buffyboard works without weakening kernel restrictions.
  - **N-006:** UFS physical/DMA address redaction & `CONFIG_SECURITY_DMESG_RESTRICT=y`.
- **Installer hardening (M5):** Mandatory pinned Ed25519 signed release manifests (N-007), strict separation of synthetic qualification from production signing, independent read-only & partition-allowlisted `fastboot-guard.sh`, private `0700` staging & point-of-use TOCTOU re-verification (N-008), pinned recovery SSH host key + fastboot serial/nonce Ed25519 attestation + remote UFS geometry verification (N-010).
- **Unsigned AVB transparency:** Boot images use an AVB SHA-256 hash footer with `--algorithm NONE` (rollback index 0) to avoid irreversible bootloader trust-chain or rollback-fuse modifications. Host-side release signatures authenticate downloads but do **not** establish device-enforced verified boot.
- **Zero proprietary blobs:** No Samsung stock firmware or Broadcom BCM4375 Wi-Fi binaries are distributed. See [firmware/README.md](firmware/README.md).

## Usability Highlights

- **Readable 1440×3200 console:** Kernel `CONFIG_FONT_TER16x32=y` + userspace Terminus PSF fonts (`naomi-display-ctl --set-font small|medium|large|xlarge`), portrait/landscape orientation control, and automatic bottom-row reservation on `tty1` so Buffyboard never obscures terminal output.
- **Safe first-boot onboarding (`naomi-setup`):** Interactive local console setup for username, console password, optional SSH key, hostname, display font, networking, and Wi-Fi firmware status — keeping local terminal access functional before networking is configured.
- **Non-blocking USB serial recovery (`ttyGS0`) + USB Ethernet (`usb0`):** Composite gadget (`172.16.42.1/24` + `ttyGS0`) with a UDC-aware non-blocking serial-getty supervisor that preserves battery-only boot and clean USB disconnect/reconnect.
- **Adaptive MOTD (`naomi-motd`):** Adapts cleanly to wide, medium, narrow portrait, SSH, and monochrome (`NO_COLOR`) terminals without exposing MAC addresses, serial numbers, or machine IDs.

## Repository Layout

- `kernel/` — Linux 6.12.119 LTS patch series (22 patches), `exynos990-y2s_defconfig`, `exynos990-y2s.dts`, and GPL-2.0 `boros_oled` driver.
- `device/` — SM-G985F hardware metadata, GPL-2.0 `uniLoader` y2s board patches, clean Debian 13 initramfs builder, and USB recovery initramfs/attestation tools.
- `userspace/` — Reviewed N-005 `/dev/uinput` compatibility filter (`libnaomi_uinput_filter.so`) and upstream-compatible Buffyboard patch documentation.
- `rootfs/` — Official Debian 13 ARM64 package pool resolver (`fetch-debian-pool.py`), verified SHA-256 allowlists, unprivileged QEMU ARM64 rootfs builder, and clean system overlay.
- `firmware/` — Proprietary firmware policy and user-side BCM4375 extraction helper.
- `installer/` — Hardened M5 installer (`install.sh`), independent `fastboot-guard.sh`, and deterministic Ed25519 manifest signer (`sign-release-manifest.py`).
- `security/` — Runtime `sysctl`, hardened `sshd`, default-deny `nftables`, threat model, and recursive secret/privacy scanner.
- `scripts/` — Reproducible kernel, boot image, SBOM/provenance, and end-to-end release build/verification scripts.
- `tests/` — Static validation, 106-test M5 installer security suite, 20-check offline qualification harness, display/MOTD tests, `ttyGS0` supervisor tests, rootfs offline audit, and QEMU ARM64 first-boot qualification.
- `docs/` — Installation, recovery, build, display/keyboard, hardware compatibility, limitations, security audit, and qualification reports.

## Quick Links

- [Installation Guide](docs/INSTALL.md)
- [Recovery & Rollback](docs/RECOVERY.md)
- [Display, Fonts & Keyboard](docs/DISPLAY-AND-KEYBOARD.md)
- [Building from Source](docs/BUILD.md)
- [Hardware Compatibility](docs/HARDWARE-COMPATIBILITY.md)
- [Known Limitations](docs/KNOWN-LIMITATIONS.md)
- [Security Policy](SECURITY.md)
- [Qualification Report](docs/QUALIFICATION-REPORT.md)
- [Third-Party Notices & Licensing](THIRD_PARTY_NOTICES.md)
