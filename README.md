# Naomi Linux — Public Developer Preview (`v0.1.0-alpha.1`)

> [!WARNING]
> **EXPERIMENTAL DEVELOPER PREVIEW — SOURCE ONLY — NOT FOR END USERS**
>
> - **Physically Unqualified:** Independently built images have passed **Static**, **Offline/Synthetic**, and **QEMU ARM64** qualification only. They have **NOT** been flashed or booted on physical `SM-G985F` hardware.
> - **Installer Not Ready for End Users:** `installer/install.sh` intentionally fails closed until dedicated public signing keys are enrolled, and the recovery SSH provisioning mechanism (`sshd` + public-safe ephemeral per-session key injection) is **incomplete**.
> - **No Production Stable Binaries Yet:** Prebuilt release artifacts are built and verified through **QEMU ARM64** qualification, while stable end-user release status remains gated on independent third-party security review, ephemeral-key recovery SSH completion, full Debian 13 source mirroring, production Ed25519 key enrollment, and physical `SM-G985F` hardware qualification.

Native **Debian 13 (`trixie`) ARM64** Linux distribution project for the **Samsung Galaxy S20+ (`SM-G985F`, Exynos 990 / `y2s`)**.

Naomi Linux aims to provide 100% open-source Android boot v2 images (`uniLoader` + Linux `6.12.119` LTS + `exynos990-y2s.dtb` + clean initramfs), a reproducible Debian 13 ARM64 root filesystem built from verified official Debian packages, and a security-hardened M5 installer so compatible device owners can eventually run native Linux without compiling the kernel themselves.

## Current Preview Status (`v0.1.0-alpha.1`)

| Gate | Status | Details |
|---|---|---|
| **Static & Privacy Verification** | **PASS** | Syntax, DTS compile, `audit-secret-scan.py` (0 findings), clean Git history |
| **Offline & Synthetic Qualification** | **PASS** | 20/20 offline qualification checks, 106/106 M5 installer tests, `ttyGS0` (9/9), display/MOTD (8/8), N-005 uinput filter parity, `avbtool` verification |
| **QEMU ARM64 First-Boot Qualification** | **PASS** | Live `6.12.119-naomi056-public` + clean initramfs + Debian 13 rootfs (`nftables` default-deny active, fresh `machine-id` & SSH host key, locked passwords, `boros_oled.ko` vermagic match) |
| **Recovery SSH Provisioning Mechanism** | **INCOMPLETE** | Recovery initramfs is currently a keyless USB gadget shell without `sshd` or per-session ephemeral host-injected keys; live `--install`/`--reinstall` over SSH is incomplete |
| **Independent Third-Party Security Review** | **PENDING** | Scheduled before stable release or physical qualification promotion |
| **GPL/LGPL Corresponding-Source Archival** | **PARTIAL (Kernel + uniLoader Ready)** | Exact upstream `linux-6.12.119.tar.xz`, `uniLoader@0bd1dd1`, Naomi patches/scripts, and `GPL-2.0`/`GPL-3.0`/`LGPL-2.1`/`MIT` texts are packaged; matching Debian 13 source package archival is tracked before stable binary distribution |
| **Physical Hardware Qualification (`SM-G985F`)** | **NOT YET EXECUTED** | Required before end-user installer or stable release status |
| **Production Public Signing Key Enrollment** | **PENDING (Admin Gate)** | `installer/install.sh` fails closed (`UNCONFIGURED_ENROLL_PRODUCTION_RELEASE_KEY`) |

See [docs/QUALIFICATION-REPORT.md](docs/QUALIFICATION-REPORT.md), [docs/KNOWN-LIMITATIONS.md](docs/KNOWN-LIMITATIONS.md), and [docs/RELEASE-POLICY.md](docs/RELEASE-POLICY.md) for full details.

## Target Hardware

- **Device:** Samsung Galaxy S20+ (`SM-G985F`, Exynos 990 / `y2s` ONLY)
- **Bootloader:** Unlocked bootloader with **LK3rd** fastboot support
- **Incompatible devices** (Qualcomm Snapdragon `SM-G986U`/`SM-G986B`, S20 Ultra `z3s`, other Galaxy models) are explicitly rejected by the installer.

See [docs/HARDWARE-COMPATIBILITY.md](docs/HARDWARE-COMPATIBILITY.md) for the exact subsystem verification boundary.

## Architecture & Security Highlights (Preview Scope)

- **Zero personal data or pre-baked credentials:** No SSH host keys, no default passwords, empty `/etc/machine-id` generated uniquely on first boot, SSH key-only authentication (`PasswordAuthentication no`, `PermitRootLogin no`).
- **Default-deny firewall offline at first boot:** Functional `nftables` userspace + kernel `CONFIG_NF_TABLES=y` with `/etc/nftables.conf` (`policy drop`) loaded before `network-pre.target` and `ssh.service`.
- **Kernel hardening (Boot-056 22-patch series on Linux `6.12.119` LTS):**
  - **N-001 / N-002 / Boot-056:** BCM4375 S2MPU 64 KiB isolated DMA pool (384 preallocated `GFP_KERNEL` slabs, bounded async refill to 512 slabs), fail-closed quarantine, and `pci_clear_master` DMA halt.
  - **N-003:** Exynos ACPM SRAM bounds, channel metadata, mailbox ID, and mutable queue index validation.
  - **N-004:** MAX77705 charger fail-closed disable, teardown ordering, and register readback verification.
  - **N-005:** Unprivileged `/dev/uinput` OSK key allowlist & SysRq exclusion, paired with a reviewed userspace N-005 compatibility shim (`libnaomi_uinput_filter.so`).
  - **N-006:** UFS physical/DMA address redaction & `CONFIG_SECURITY_DMESG_RESTRICT=y`.
- **Installer hardening (M5 — Developer Preview Only):** Pinned Ed25519 manifest verification (N-007), immutable synthetic/production channel separation, independent read-only/partition-allowlisted `fastboot-guard.sh`, private `0700` FIFO/TOCTOU-safe staging (N-008), and recovery attestation design (N-010; recovery `sshd` + ephemeral key injection pending).
- **Unsigned AVB transparency:** Boot images use an AVB SHA-256 hash footer with `--algorithm NONE` (rollback index `0`) to avoid irreversible bootloader trust-chain or rollback-fuse modifications. Host-side release signatures authenticate downloads only and do **not** establish device-enforced Verified Boot.
- **Zero proprietary blobs:** No Samsung stock firmware or Broadcom BCM4375 Wi-Fi binaries are distributed. See [firmware/README.md](firmware/README.md).
- **Usability components:** `CONFIG_FONT_TER16x32=y` + Terminus console fonts and OSK viewport reservation (`naomi-display-ctl`), interactive first-boot onboarding (`naomi-setup`), non-blocking USB composite gadget (`usb0` + `ttyGS0`), and adaptive MOTD (`naomi-motd`).

## Repository Layout

- `kernel/` — Linux 6.12.119 LTS patch series (22 patches), `exynos990-y2s_defconfig`, `exynos990-y2s.dts`, and GPL-2.0 `boros_oled` driver.
- `device/` — SM-G985F hardware metadata, GPL-2.0 `uniLoader` y2s board patches, clean Debian 13 initramfs builder, and incomplete keyless recovery initramfs/attestation helper.
- `userspace/` — Reviewed N-005 `/dev/uinput` compatibility filter (`naomi_uinput_filter.c`) and upstream-compatible Buffyboard patch documentation.
- `rootfs/` — Official Debian 13 ARM64 package pool resolver (`fetch-debian-pool.py`), verified SHA-256 allowlists, unprivileged QEMU ARM64 rootfs builder, and clean system overlay.
- `firmware/` — Proprietary firmware policy and user-side BCM4375 extraction helper.
- `installer/` — M5 installer prototype (`install.sh` — **not ready for end users**), independent `fastboot-guard.sh`, and Ed25519 manifest signer (`sign-release-manifest.py`).
- `security/` — Runtime `sysctl`, hardened `sshd`, default-deny `nftables`, threat model, and recursive secret/privacy scanner.
- `scripts/` — Reproducible kernel, boot image, SBOM/provenance, and release build/verification scripts.
- `tests/` — Static validation, 106-test M5 installer security suite, 20-check offline qualification harness, display/MOTD tests, `ttyGS0` supervisor tests, rootfs offline audit, and QEMU ARM64 first-boot qualification.
- `docs/` — Developer preview release policy, build guide, experimental install/recovery docs, display/keyboard guide, hardware compatibility, known limitations, and consolidated qualification report.

## Quick Links

- [Release Policy & Publication Gates](docs/RELEASE-POLICY.md)
- [Consolidated Qualification Report](docs/QUALIFICATION-REPORT.md)
- [Known Limitations & Open Gates](docs/KNOWN-LIMITATIONS.md)
- [Building from Source (Developers)](docs/BUILD.md)
- [Experimental Installer Documentation (Not End-User Ready)](docs/INSTALL.md)
- [Recovery & Rollback](docs/RECOVERY.md)
- [Display, Fonts & Keyboard](docs/DISPLAY-AND-KEYBOARD.md)
- [Hardware Compatibility Matrix](docs/HARDWARE-COMPATIBILITY.md)
- [Security Policy](SECURITY.md)
- [Third-Party Notices & Licensing](THIRD_PARTY_NOTICES.md)
