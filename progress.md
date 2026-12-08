# Naomi Linux Public Edition — Development Progress

Last updated: 2026-12-08 (Frozen qualification candidate tagged at `qualification-candidate-d3cd22d`; public source repo prepared for `v0.1.0-alpha.1` source-only developer preview, pending admin credentials & push approval)

## 0. Publication Strategy Update (`v0.1.0-alpha.1` Developer Preview)
- Preserved frozen qualification candidate at commit `d3cd22d` (annotated tag `qualification-candidate-d3cd22d`) and untouched local build/release artifacts in `build/` and `release-out/v0.1.0-public/`.
- Prepared public source repository as **early public developer preview `v0.1.0-alpha.1` (source-only, experimental, physically unqualified, installer not ready for end users)**.
- Added explicit disclosures across `README.md`, `CHANGELOG.md`, `SECURITY.md`, `docs/INSTALL.md`, `docs/KNOWN-LIMITATIONS.md`, and `docs/RELEASE-POLICY.md` covering:
  - Experimental & physically unqualified status.
  - Incomplete recovery SSH installation mechanism (`sshd` + public-safe ephemeral key injection pending).
  - Outstanding independent Codex/Daybreak security review.
  - Mandatory GPL/LGPL corresponding-source archival before any prebuilt binary publication.
- Configured local remote `origin` (`https://github.com/internatofthings-coded/S20-Plus-Linux.git`) and annotated tag `v0.1.0-alpha.1`; **not pushed** (awaiting administrator credentials & explicit publication approval).

## 1. Completed Phases & Verified Evidence

### Phase A — Baseline Recovery & Audit (COMPLETE)
- Audited migrated Dec 7, 2026 project, verified zero secrets (`audit-secret-scan.py`), initialized local Git repo on `main`, and recorded clean baseline commit `74c6ff5`.
- Verified `/mnt/dev-storage/Naomi-Public/reference` is currently empty and documented the consolidated reference request in `BLOCKERS.md`.
- Verified all 22 Boot-056 kernel patches (`0001`–`0022`) apply cleanly onto SHA-256-verified upstream `linux-6.12.119.tar.xz` (`143b287965...`) and `ivoszbg/uniLoader` (`0bd1dd1`) applies `0001-y2s-exynos990-reloc-and-board.patch` cleanly.

### Phase B — Security Remediation Integration (COMPLETE — Offline & QEMU Qualified)
- **Boot-056 Kernel (`6.12.119-naomi056-public`):** Compiled independently from verified upstream Linux `6.12.119` + 22 patches + `boros_oled.ko` (480 total `.ko` modules). Verified `brcmf_s2mpu_init_dev` (384 prealloc -> 512 slabs), `acpm_probe`/`acpm_validate_chan_meta`, `max77705_charger_force_disable_locked`, `uinput.ko` N-005 binary markers, 0 N-006 leaked UFS addresses, and sanitized reproducible banner `(builder@naomi-linux)`.
- **M5 Installer Remediation:** Upgraded `installer/install.sh` (`0.4.0`), `installer/sign-release-manifest.py`, added independent `installer/fastboot-guard.sh`, added real recovery-side `device/sm-g985f/recovery/naomi-recovery-attest`, added immutable synthetic/production channel separation, fixed FIFO `O_NONBLOCK|O_NOFOLLOW` blocking vulnerability, and verified **106/106** automated tests + **20/20** structured offline qualification checks.
- **USB Composite Gadget & Non-Blocking `ttyGS0`:** Implemented `naomi-usb-gadget.sh` (ECM `usb0` + ACM `ttyGS0`, per-device MAC derived from `/etc/machine-id`) + UDC-aware `naomi-ttygs0-getty.py` supervisor (9/9 unit tests PASS; masks blocking `serial-getty@ttyGS0.service`; verified non-blocking `parked:absent` in live ARM64 QEMU).
- **Buffyboard N-005 Compatibility:** Implemented and cross-compiled ARM64 `libnaomi_uinput_filter.so` (Full RELRO, stack protector, FORTIFY_SOURCE=2; host allowlist parity tests PASS; `LD_PRELOAD` verified live in ARM64 QEMU), added hardened `naomi-buffyboard.service` (`Alias=boros-buffyboard.service`), and documented native upstream-compatible Buffyboard patch (`userspace/buffyboard/`).

### Phase C — Clean Public Debian 13 ARM64 Rootfs (COMPLETE — Offline & QEMU Qualified)
- Built `rootfs/fetch-debian-pool.py` chaining SHA-256 verification from Debian `Release` -> `Packages.xz` -> **170 `.deb` packages** (`162 base + 8 wifi`, including `nftables` 1.1.3-1, `kbd`, `console-setup-linux`, `fbset`, `wpasupplicant`, `iw`, `rfkill`, `wireless-regdb`) and generated clean `bootstrap-stage1.tar`.
- Built fresh `naomi-linux-debian13-arm64-rootfs.tar.zst` (`92 MiB`) inside unprivileged `qemu-system-aarch64` (`dpkg --audit CLEAN`).
- Enabled default-deny `nftables.service` before `network-pre.target` and `ssh.service` — verified active live in ARM64 QEMU (`table inet naomi_filter`, `policy drop`) with zero internet required.
- Implemented interactive first-boot onboarding (`naomi-setup` + `naomi-onboarding.service`) preserving local terminal access before networking.

### Phase D — Public Usability Improvements (COMPLETE — Offline & QEMU Qualified)
- Enabled `CONFIG_FONTS=y`, `CONFIG_FONT_TER16x32=y`, and `CONFIG_FRAMEBUFFER_CONSOLE_ROTATION=y` in kernel defconfig.
- Implemented `naomi-display-ctl` + `/etc/naomi/display.conf` + `naomi-display.service` + `20-naomi-tty-layout.sh` (reads real `/sys/class/graphics/fb0/virtual_size`, configures `small`/`medium`/`large`/`xlarge` Terminus fonts, handles portrait/landscape orientation, and reserves bottom 35% of `tty1` rows for Buffyboard without touching SSH/serial geometry).
- Implemented width-, SSH-, and monochrome-aware adaptive MOTD (`naomi-motd` + `99-naomi-motd.sh`); **8/8** display/MOTD tests PASS and verified live in ARM64 QEMU.

### Phase E & F — Complete Release & Qualification (COMPLETE LOCALLY)
- Built complete `release-out/v0.1.0-public/` (17 files, 199 MiB total; all under 2 GiB GitHub asset limit): `boot.img`, `recovery.img`, `rootfs.tar.zst`, `components.tar.zst`, `modules.tar.gz`, `gpl-source.tar.xz`, `sbom.cdx.json` (174 components), `provenance.intoto.json` (15 subjects), `SHA256SUMS.txt`, installer + guard + signer.
- `scripts/verify-release.sh` -> **`RELEASE_VERIFY_OK`** (`SECRET_SCAN_PASS: 0 findings across 17 file(s)`, `avbtool verify_image` PASS on both `boot.img` & `recovery.img`).
- `tests/test-rootfs-offline.sh` -> **`ROOTFS_OFFLINE_AUDIT_PASS`**.
- `tests/test-firstboot-qemu.sh` -> **`FIRSTBOOT_QEMU_TEST_PASS`**.
- Real-artifact synthetic signing + installer dry-run -> **`REAL_RELEASE_SYNTHETIC_INSTALLER_QUAL_PASS`**.
- Wrote consolidated `docs/QUALIFICATION-REPORT.md`.

### Phase G — GitHub Preparation (LOCAL READY — PUSH GATED)
- All documentation, security policy, changelog, CI workflow, and local Git commits prepared with zero private material in source, artifacts, or Git history.
- Do **not** push or publish until human gates in `BLOCKERS.md` are satisfied.
