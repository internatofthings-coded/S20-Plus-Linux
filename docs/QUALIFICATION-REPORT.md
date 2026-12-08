# Naomi Linux (`v0.1.0-public`) — Consolidated Qualification Report

**Date:** 2026-12-08  
**Target Hardware:** Samsung Galaxy S20+ (`SM-G985F`, Exynos 990 / `y2s`)  
**Kernel Release:** `6.12.119-naomi056-public` (`Linux version 6.12.119-naomi056-public (builder@naomi-linux) ... #1 SMP PREEMPT 2026-12-08 00:00:00 UTC`)  
**Rootfs Suite:** Debian 13 (`trixie`) ARM64 (170 official verified packages, 480 kernel modules)  
**Release Directory:** `release-out/v0.1.0-public/`

---

## 1. Qualification Tier Summary

Naomi Linux strictly separates verification tiers. Passing Tiers 1–3 does **not** substitute for Tier 4 physical hardware qualification of the independently built public release.

| Tier | Scope | Result | Evidence |
|---|---|---|---|
| **1. Static Verification** | Shell/Python/JSON/systemd syntax, DTS compilation, secret/privacy scan, proprietary-blob scan, Git history audit, license & firmware policy audit | **PASS** | `tests/test-static-config.sh` PASS; `dtc` 81,639 B DTB PASS; `audit-secret-scan.py` 0 findings (117 source files + 17 release files); Git history clean |
| **2. Offline / Synthetic Qualification** | 22-patch Boot-056 clean application & binary symbol audit, M5 installer security suite, 20-check qualification harness, real-artifact synthetic manifest verification, `fastboot-guard.sh`, `naomi-recovery-attest`, `libnaomi_uinput_filter.so`, `ttyGS0`, `naomi-powerkeyd`, `naomi-telemetry`, display/MOTD, rootfs tarball audit, AVB hash footer verification | **PASS** | 20/20 offline qualification checks PASS; 106/106 M5 installer tests PASS; `REAL_RELEASE_SYNTHETIC_INSTALLER_QUAL_PASS`; `ROOTFS_OFFLINE_AUDIT_PASS`; `RELEASE_VERIFY_OK`; `avbtool verify_image` PASS on both `boot.img` & `recovery.img` |
| **3. QEMU ARM64 Qualification** | End-to-end ARM64 QEMU boot of `6.12.119-naomi056-public` + clean initramfs (`LABEL=naomi-root` handoff) + fresh Debian 13 ARM64 ext4 rootfs | **PASS** | `tests/test-firstboot-qemu.sh` (`FIRSTBOOT_QEMU_TEST_PASS`): 32-char `/etc/machine-id`, `0600` Ed25519 SSH host key, locked `root`/`naomi` passwords, `sysrq=0`/`dmesg_restrict=1`/`kptr_restrict=1`, live default-deny `nftables` (`policy drop`), `ttyGS0` `parked:absent`, `LD_PRELOAD` `libnaomi_uinput_filter.so` OK, `naomi-motd` & `naomi-display-ctl` OK, `boros_oled.ko` vermagic match |
| **4. Physical Hardware Qualification** | Live SM-G985F LK3rd fastboot flashing & boot of public `boot.img`, `recovery.img`, rootfs, Wi-Fi (user-extracted firmware), touch/OSK, OLED sleep/wake, USB disconnect/reconnect, battery/charger | **PENDING (Human Gate)** | Not yet executed; required before promoting `v0.1.0-public` from Release Candidate to Stable |

---

## 2. Source Provenance & Clean Build Verification

1. **Upstream Linux `6.12.119` LTS (`kernel.org`):**
   - Verified SHA-256 against upstream `sha256sums.asc`: `143b287965acb9e270095b95894e59e2eba306d7e1f6b260d4ba74fca70c0333`.
   - All 22 patches (`kernel/patches/0001`–`0022`) applied cleanly via `GIT_DIR=/dev/null git apply` with explicit source-marker verification.
   - Binary verification of compiled `Image`, `System.map`, and `uinput.ko`:
     - Boot-056 N-001/N-002: `brcmf_s2mpu_init_dev` symbol + `S2MPU preallocated` string present (384 preallocated 64 KiB slabs, bounded async refill to 512 slabs).
     - N-003: `acpm_probe` + `acpm_validate_chan_meta` applied and compiled.
     - N-004: `max77705_charger_force_disable_locked` symbol present.
     - N-005: `unprivileged EV_KEY` present in `uinput.ko`; `untrusted_virtual` SysRq exclusion compiled; `CONFIG_MAGIC_SYSRQ_DEFAULT_ENABLE=0x0`.
     - N-006: **0 leaked UFS physical/DMA address strings** (`ucdl_dma=`, `utrdl_dma=`, `prdt0_addr=`, `B050 OCS diag` absent); `CONFIG_SECURITY_DMESG_RESTRICT=y`.
     - Display & Firewall: `TER16x32` font, `CONFIG_FRAMEBUFFER_CONSOLE_ROTATION=y`, `CONFIG_NF_TABLES=y`, `CONFIG_NFT_CT=y`, `CONFIG_NF_CONNTRACK=y` compiled in.
     - Reproducible sanitized kernel banner: `Linux version 6.12.119-naomi056-public (builder@naomi-linux) ... #1 SMP PREEMPT 2026-12-08 00:00:00 UTC`.
     - Modules: **480 `.ko` modules** (including out-of-tree `extra/boros_oled.ko` and `s2dos05-regulator.ko`), vermagic verified in live ARM64 QEMU.
2. **Upstream `uniLoader` (`https://github.com/ivoszbg/uniLoader`, commit `0bd1dd1`):**
   - Clean archive export + `0001-y2s-exynos990-reloc-and-board.patch` applied cleanly.
3. **Official Debian 13 (`trixie`, `trixie-updates`, `trixie-security`) ARM64 Packages:**
   - Every `Packages.xz` index SHA-256 verified against official Debian `Release` files; all **170 `.deb` packages** (`162 base + 8 wifi`) SHA-256 verified against `Packages.xz` and pinned in `rootfs/packages/debian-trixie-{base,wifi}.sha256`.
   - Built inside unprivileged `qemu-system-aarch64` with `dpkg --audit` CLEAN.

---

## 3. Release Artifact Inventory (`release-out/v0.1.0-public/`)

| Artifact | Size | SHA-256 |
|---|---|---|
| `naomi-linux-sm-g985f-boot.img` | 57 MiB (`59,768,832` B) | `57cb950e3ecd49d4f27875e0eb9bcb57584c854be74a497b273341963339350c` |
| `naomi-linux-sm-g985f-recovery.img` | 57 MiB (`59,768,832` B) | `8051223af16a296906a9ee3c5cd049d3466b576dc04cb9b1fdd1bed4e00f9f74` |
| `naomi-linux-debian13-arm64-rootfs.tar.zst` | 92 MiB | `b4db8e010f629e179bb7a0dd79277fa9552fa6eb852240c25125405d0219a4f5` |
| `naomi-linux-components-v0.1.0-public.tar.zst` | 6.7 MiB | `072a31a4980bc1de712b662eeccb71e667e55888457cd12348db42b52af93a36` |
| `naomi-linux-modules-6.12.119-naomi056-public.tar.gz` | 7.5 MiB | `789158e0b141ab45172d7bccbf735c9b28a4e66f125897bab9e692a5e6639dbf` |
| `naomi-linux-sm-g985f-uniLoader` | 27 MiB | `f6844dee46de1a328f8bb8841c0966411af91902a50a3ff7e1e43c683914cc17` |
| `naomi-linux-sm-g985f-initramfs.cpio` | 3.6 MiB (gzipped cpio) | `c2da1a9d6399582be6def5655548f9ef2732011e2d34ec5ca911b1975642eb2a` |
| `naomi-linux-sm-g985f-recovery-initramfs.cpio` | 6.5 MiB (gzipped cpio) | `346605c1824427173b769c0e5929384dd85c476e3dd49aecc38458246f9dc388` |
| `exynos990-y2s.dtb` | 80 KiB | `75ccfa0dcae5aefd48a556c42e1d93640e95d4ac956d787069cdf36377af4383` |
| `naomi-linux-gpl-source-v0.1.0-public.tar.xz` | 149 KiB | `817543567e025b70904c5c72c7d4e8a7a7f6aceb53fc66644e6a3c6f42e3e66f` |
| `uniLoader-0bd1dd1-source.tar.xz` | 224 KiB | `5f87040c4ead50ca089c04bf93ed85049eb05d8567fe5d1a79c497f66010f63e` |
| `linux-6.12.119.tar.xz` | 143 MiB | `143b287965acb9e270095b95894e59e2eba306d7e1f6b260d4ba74fca70c0333` |
| `naomi-linux-debian13-source-v0.1.0-public.tar` | 534 MiB (175 Debian source pkgs / 548 verified files) | `5e9f80ecc8d09acd2f08518ea0a645d8b5577a9bd006f3d98465cf5ba327c322` |
| `naomi-linux-debian13-sources.tsv` | 16 KiB (binary-to-source map) | `0605288d52c0e21d90392268e90f243a9fdd376ac26507bce664975c50d3c31c` |
| `naomi-linux-sbom.cdx.json` | 32 KiB (174 components) | `fd82ab43d92348bff919777d09ccd07404ad78a2f499f545276c0e50e4c6bf74` |
| `naomi-linux-provenance.intoto.json` | 4.4 KiB (19 subjects) | `bc5b48f06b46218a9696c1a4e6c3e963d836fbddc35bc3a325df27677767a09c` |
| `install.sh` | 41 KiB | `18f2710b577c792aac0017792e42494cf9c1394c0e2c3826ceb6d7cee91f1bf5` |
| `fastboot-guard.sh` | 4.6 KiB | `9e135fcbb1d58cc90f13ae8fe51951cf69a5e52f1069e7cd60241b6097098e6e` |
| `sign-release-manifest.py` | 5.2 KiB | `acafc08197d5983199e116504b0d21eb76fa24eff2a2874cabb2bff78804a72b` |
| `naomi-linux-installed-packages.tsv` | 8.4 KiB (170 packages) | `836ed1007e94661bb47847c5c187e3060cc346ae1dd422459d55ffb30061725c` |

All 21 release files (932.59 MiB total; largest file 533.5 MiB) are well under GitHub Releases' 2 GiB single-file limit and passed `scripts/verify-release.sh` (`RELEASE_VERIFY_OK`, 0 secret/privacy findings across all release files).

> **Integrity vs. Publisher Authentication:** `avbtool verify_image` verifies the **unsigned AVB SHA-256 hash footer (`--algorithm NONE`, `Authentication Block: 0 bytes`)**, which checks image payload integrity only and provides **neither** cryptographic publisher authentication **nor** device-enforced Verified Boot. Offline publisher authentication (`release-manifest.json.sig` in `install.sh`) remains intentionally **fail-closed** until dedicated public-edition Ed25519 keys are enrolled.

---

## 4. Security & Negative-Path Verification Results

- **M5 Installer Automated Suite (`tests/test-installer-offline.py`):** **106/106 PASS**
  - Fail-closed unconfigured production key & SPKI SHA-256 mismatch rejection.
  - Immutable separation of `release_channel="synthetic-qualification"` from `release_channel="production"` (ignores env override `NAOMI_ALLOW_SYNTHETIC_QUALIFICATION=1`).
  - Ed25519 signature tampering, rogue signer, version mix-and-match, minimum installer version, schema version, target model/regex, rollback policy, path-traversal filename, size mismatch, same-size SHA-256 bitflip.
  - Private `0700` staging cleanup, `0777`/`0770`/symlink/`..`/file staging rejection, symlink/hardlink/FIFO (`O_NONBLOCK|O_NOFOLLOW`) artifact rejection, confirmation-window TOCTOU swap rejection before `fastboot flash`.
  - Independent `fastboot-guard.sh`: read-only mode blocks `flash`, `boot`, `reboot`, `erase`, `oem`, `flashing`; safe-flash mode blocks `sboot`, `efs`, `lk3rd`, `vbmeta`, symlinks, and `--disable-verity`.
  - Real `naomi-recovery-attest` Ed25519 serial+nonce binding and negative paths; recovery SSH host-key pinning, client identity permission/symlink/hardlink checks, remote UFS geometry negative paths (`sda13`, `sda33`, block size, size, duplicate PARTUUID).
  - Full positive PTY flows (`--install`, `--reinstall`, `--repair-boot`, `--rollback`, user decline abort).
- **Real Release Artifact Dry-Run:** Verified unmodified production `install.sh` fails closed on a synthetic manifest, and an isolated synthetic-channel test copy verifies all real `release-out/v0.1.0-public` artifacts end-to-end (`REAL_RELEASE_SYNTHETIC_INSTALLER_QUAL_PASS`).
- **Default Firewall (`nftables`):** Verified live in ARM64 QEMU (`table inet naomi_filter`, `policy drop` inbound, loopback/established/ICMP/SSH allowed) loaded prior to network services with zero internet connectivity.
- **Reproducibility Notes:** Kernel build pins `KBUILD_BUILD_USER=builder`, `KBUILD_BUILD_HOST=naomi-linux`, `KBUILD_BUILD_TIMESTAMP=2026-12-08 00:00:00 UTC`, `KBUILD_BUILD_VERSION=1`; initramfs uses `cpio --reproducible --owner 0:0` + `gzip(mtime=0)`; tarballs use `--sort=name --numeric-owner`. Exact bit-for-bit cross-host reproducibility of the kernel binary remains contingent on matching the cross-compiler toolchain version (`gcc 16.2.1` / `binutils 2.46.1`) and rootfs `dpkg` timestamps.

---

## 5. Remaining Gates Before Public Stable Release

1. **Production Ed25519 Release Signing Key Enrollment** (dedicated public-edition keypair — never reusing personal Naomi keys) and public recovery SSH/attestation key provisioning.
2. **Physical SM-G985F Hardware Qualification** of the independently built public `boot.img`, `recovery.img`, and rootfs (boot, Wi-Fi with user-extracted firmware, touch/OSK, OLED sleep/wake, USB disconnect/reconnect, battery/charger).
3. **Explicit Publication Approval & GitHub Credential Provisioning** before pushing to `https://github.com/internatofthings-coded/S20-Plus-Linux` or creating GitHub Releases.
