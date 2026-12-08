# Naomi Linux — `v0.1.0-public` (Experimental Pre-Release)

> [!WARNING]
> **EXPERIMENTAL PRE-RELEASE — NOT PHYSICALLY QUALIFIED ON `SM-G985F` HARDWARE**
>
> - **Qualification Boundary:** Independently built `v0.1.0-public` images have passed **Tier 1 (Static & Privacy)**, **Tier 2 (Offline / Synthetic — 20/20 checks & 106/106 M5 installer security tests)**, and **Tier 3 (ARM64 QEMU First-Boot)** qualification. They have **NOT** yet been flashed or booted on physical Samsung Galaxy S20+ (`SM-G985F`) hardware.
> - **Automated Installer Preserved Fail-Closed:** `installer/install.sh` intentionally **fails closed** (`UNCONFIGURED_ENROLL_PRODUCTION_RELEASE_KEY`, `NAOMI_ALLOW_SYNTHETIC_QUALIFICATION=0`) until a dedicated public-edition offline Ed25519 publisher key is enrolled and ephemeral-key recovery SSH provisioning is completed. Testers can install the prebuilt release manually without compiling using [docs/INSTALL.md](docs/INSTALL.md).
> - **Integrity vs. Publisher Authentication:** Boot images carry an **unsigned AVB SHA-256 hash footer (`--algorithm NONE`)**, which checks image payload integrity only and does **not** provide cryptographic publisher authentication or device-enforced Verified Boot. See [Security Verification & Trust Boundaries](#security-verification--trust-boundaries) below.

Native **Debian 13 (`trixie`) ARM64** Linux distribution for the **Samsung Galaxy S20+ (`SM-G985F`, Exynos 990 / `y2s`)**.

Naomi Linux provides 100% open-source Android boot v2 images (`uniLoader` + Linux `6.12.119` LTS + `exynos990-y2s.dtb` + clean initramfs), a reproducible Debian 13 ARM64 root filesystem built from 170 SHA-256-verified official Debian packages, complete corresponding source archives (kernel, `uniLoader`, Naomi patches/scripts, and all 175 Debian 13 source packages), and a security-hardened M5 installer so compatible device owners can run native Linux without compiling the project themselves.

## Current Release Gate Status (`v0.1.0-public` Pre-Release)

| Gate | Status | Details |
|---|---|---|
| **Static & Privacy Verification** | **PASS** | Syntax, DTS compile, `audit-secret-scan.py` (0 findings on source & release archives), zero proprietary firmware blobs |
| **Offline & Synthetic Qualification** | **PASS** | 20/20 offline qualification checks, 106/106 M5 installer tests, `ttyGS0` (9/9), display/MOTD (8/8), N-005 uinput filter parity, `avbtool` hash footer verification |
| **QEMU ARM64 First-Boot Qualification** | **PASS** | Live `6.12.119-naomi056-public` + clean initramfs + Debian 13 rootfs (`nftables` default-deny active, fresh `machine-id` & SSH host key, locked passwords, `boros_oled.ko` vermagic match) |
| **GPL/LGPL Corresponding-Source Archival** | **COMPLETE** | Upstream `linux-6.12.119.tar.xz`, `uniLoader@0bd1dd1`, Naomi patches/scripts, all **175/175** Debian 13 `Source` + `Built-Using` + `Static-Built-Using` packages (`548` SHA-256 & `.dsc`-verified files), and all 4 license texts in `LICENSES/` |
| **Recovery SSH Provisioning Mechanism** | **INCOMPLETE** | Recovery initramfs is currently a keyless console + USB gadget (`usb0`) shell without `sshd` or per-session ephemeral host-injected keys; manual installation works without compiling, while automated `--install`/`--reinstall` awaits recovery SSH completion |
| **Production Publisher Ed25519 Key Enrollment** | **FAIL-CLOSED (Admin Gate)** | `installer/install.sh` intentionally fails closed (`UNCONFIGURED_ENROLL_PRODUCTION_RELEASE_KEY`) until dedicated offline public signing keys are enrolled |
| **Independent Third-Party Security Review** | **PENDING** | Required before stable promotion |
| **Physical Hardware Qualification (`SM-G985F`)** | **NOT YET EXECUTED** | Required before promoting from experimental pre-release to stable |

See [docs/QUALIFICATION-REPORT.md](docs/QUALIFICATION-REPORT.md), [docs/KNOWN-LIMITATIONS.md](docs/KNOWN-LIMITATIONS.md), and [docs/RELEASE-POLICY.md](docs/RELEASE-POLICY.md) for full details.

## Security Verification & Trust Boundaries

Naomi Linux strictly separates **integrity verification** from **cryptographic publisher authentication** and **device-enforced Verified Boot**:

| Mechanism | What It Verifies | What It Does **NOT** Establish | Status in `v0.1.0-public` |
|---|---|---|---|
| **Unsigned AVB Hash Footer** (`--algorithm NONE`, rollback index `0`) | Accidental corruption / payload hash integrity of `boot.img` & `recovery.img` (`avbtool verify_image`) | Does **not** verify publisher identity; does **not** establish cryptographic bootloader signing or device-enforced Verified Boot (`Authentication Block: 0 bytes`) | **Active** (intentional N-009 policy to avoid altering bootloader trust chains or rollback fuses) |
| **`SHA256SUMS.txt` over HTTPS** | Bit-exact download integrity against GitHub Releases transport (`sha256sum -c`) | Does **not** establish independent offline publisher key authentication beyond GitHub account/TLS trust | **Active** (all 20 release assets covered) |
| **Signed Release Manifest (`release-manifest.json.sig` + pinned Ed25519 key)** | Offline cryptographic publisher authentication of host downloads (`installer/install.sh`) | Even when enrolled, authenticates downloads on the host computer only — does **not** create device-enforced Verified Boot | **Fail-Closed (Pending Key Enrollment)** — `install.sh` refuses execution until enrolled |

## Target Hardware

- **Device:** Samsung Galaxy S20+ (`SM-G985F`, Exynos 990 / `y2s` ONLY)
- **Bootloader:** Unlocked bootloader with **LK3rd** fastboot support
- **Incompatible devices** (Qualcomm Snapdragon `SM-G986U`/`SM-G986B`, S20 Ultra `z3s`, other Galaxy models) are explicitly rejected.

See [docs/HARDWARE-COMPATIBILITY.md](docs/HARDWARE-COMPATIBILITY.md) for the exact subsystem verification boundary.

## Architecture & Security Highlights

- **Zero personal data or pre-baked credentials:** No SSH host keys, no default passwords, empty `/etc/machine-id` generated uniquely on first boot, SSH key-only authentication (`PasswordAuthentication no`, `PermitRootLogin no`).
- **Default-deny firewall offline at first boot:** Functional `nftables` userspace + kernel `CONFIG_NF_TABLES=y` with `/etc/nftables.conf` (`policy drop`) loaded before `network-pre.target` and `ssh.service`.
- **Kernel hardening (Boot-056 22-patch series on Linux `6.12.119` LTS):**
  - **N-001 / N-002 / Boot-056:** BCM4375 S2MPU 64 KiB isolated DMA pool (384 preallocated `GFP_KERNEL` slabs, bounded async refill to 512 slabs), fail-closed quarantine, and `pci_clear_master` DMA halt.
  - **N-003:** Exynos ACPM SRAM bounds, channel metadata, mailbox ID, and mutable queue index validation.
  - **N-004:** MAX77705 charger fail-closed disable, teardown ordering, and register readback verification.
  - **N-005:** Unprivileged `/dev/uinput` OSK key allowlist & SysRq exclusion, paired with a reviewed userspace N-005 compatibility shim (`libnaomi_uinput_filter.so`).
  - **N-006:** UFS physical/DMA address redaction & `CONFIG_SECURITY_DMESG_RESTRICT=y`.
- **Installer hardening (M5):** Pinned Ed25519 manifest verification (N-007, fail-closed), immutable synthetic/production channel separation, independent read-only/partition-allowlisted `fastboot-guard.sh`, private `0700` FIFO/TOCTOU-safe staging (N-008), and recovery attestation design (N-010; recovery `sshd` + ephemeral key injection pending).
- **Zero proprietary blobs:** No Samsung stock firmware or Broadcom BCM4375 Wi-Fi binaries are distributed. See [firmware/README.md](firmware/README.md).
- **Usability components:** `CONFIG_FONT_TER16x32=y` + Terminus console fonts and OSK viewport reservation (`naomi-display-ctl`), interactive first-boot onboarding (`naomi-setup`), non-blocking USB composite gadget (`usb0` + `ttyGS0`), and adaptive MOTD (`naomi-motd`).

## Repository Layout

- `kernel/` — Linux 6.12.119 LTS patch series (22 patches), `exynos990-y2s_defconfig`, `exynos990-y2s.dts`, and GPL-2.0 `boros_oled` driver.
- `device/` — SM-G985F hardware metadata, GPL-2.0 `uniLoader` y2s board patches, clean Debian 13 initramfs builder, and keyless recovery initramfs/attestation helper.
- `userspace/` — Reviewed N-005 `/dev/uinput` compatibility filter (`naomi_uinput_filter.c`) and upstream-compatible Buffyboard patch documentation.
- `rootfs/` — Official Debian 13 ARM64 binary & corresponding-source fetchers (`fetch-debian-pool.py`, `fetch-debian-sources.py`), verified SHA-256 allowlists (`debian-trixie-{base,wifi,sources}.sha256`), unprivileged QEMU ARM64 rootfs builder, and clean system overlay.
- `firmware/` — Proprietary firmware policy and user-side BCM4375 extraction helper.
- `installer/` — M5 installer (`install.sh`, fail-closed until key enrollment), independent `fastboot-guard.sh`, and Ed25519 manifest signer (`sign-release-manifest.py`).
- `security/` — Runtime `sysctl`, hardened `sshd`, default-deny `nftables`, threat model, and recursive secret/privacy scanner.
- `scripts/` — Reproducible kernel, boot image, SBOM/provenance, and release build/verification scripts.
- `tests/` — Static validation, 106-test M5 installer security suite, 20-check offline qualification harness, display/MOTD tests, `ttyGS0` supervisor tests, rootfs offline audit, and QEMU ARM64 first-boot qualification.
- `docs/` — Release policy, build guide, SM-G985F manual install guide, recovery guide, display/keyboard guide, hardware compatibility, known limitations, and consolidated qualification report.

## Quick Links

- [Download & Manual Installation Guide (SM-G985F)](docs/INSTALL.md)
- [Consolidated Qualification Report](docs/QUALIFICATION-REPORT.md)
- [Known Limitations & Open Gates](docs/KNOWN-LIMITATIONS.md)
- [Release Policy & Publication Gates](docs/RELEASE-POLICY.md)
- [Building from Source (Reproducible)](docs/BUILD.md)
- [Recovery & Rollback](docs/RECOVERY.md)
- [Display, Fonts & Keyboard](docs/DISPLAY-AND-KEYBOARD.md)
- [Hardware Compatibility Matrix](docs/HARDWARE-COMPATIBILITY.md)
- [Security Policy](SECURITY.md)
- [Third-Party Notices, Provenance & Licensing](THIRD_PARTY_NOTICES.md)
