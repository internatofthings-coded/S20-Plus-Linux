# Naomi Linux Public Edition — Blockers & Consolidated Administrator Requests

This file tracks items that genuinely require administrator intervention or missing read-only reference material. Autonomous local development continues on all unblocked work in parallel.

## 1. Consolidated Missing Reference Request (`/mnt/dev-storage/Naomi-Public/reference`)

As of 2026-12-08, `/mnt/dev-storage/Naomi-Public/reference` is **empty**.

To reconcile exact upstream/personal implementations from Phase B where available, please provide the following scrubbed, non-sensitive reference files in `/mnt/dev-storage/Naomi-Public/reference` (no private keys, tokens, personal configs, or device backups):

1. **Latest M5 Installer & Qualification Suite**:
   - Upgraded `install.sh` (M5 remediation with independent read-only fastboot guard, synthetic vs. production signing separation, enhanced TOCTOU protections).
   - Updated `sign-release-manifest.py` (if changed).
   - 88-test automated installer test suite and 20-check offline qualification harness.
   - Recovery-side `/usr/local/sbin/naomi-recovery-attest` script/binary source (and recovery initramfs/image build script).
2. **USB Serial Console (`ttyGS0`) Remediation**:
   - The qualified userspace service/override/udev/helper preventing `serial-getty@ttyGS0` from blocking boot when no USB host is attached or draining, plus USB composite gadget (`usb0` ECM + `ttyGS0` ACM) configuration.
3. **Buffyboard N-005 Compatibility Mechanism**:
   - The qualified userspace compatibility filter (e.g., `LD_PRELOAD` shim or upstream-compatible Buffyboard source patch) and systemd service unit (`buffyboard.service` / `boros-buffyboard.service`) used with Boot-056's restricted `/dev/uinput`.

> **Autonomous Mitigation:** While waiting for these reference files, clean, auditable public implementations are being built and tested in the public workspace so Phases B–G are not stalled. If reference bundles are later placed in `/mnt/dev-storage/Naomi-Public/reference`, they will be diffed and reconciled without regressing public behavior.

## 2. Human-Intervention Gates (Required Before Publication / Stable Status)

1. **Production Release Signing Key Generation & Enrollment**:
   - Generate a dedicated **public-edition** offline Ed25519 signing keypair (never reusing any personal Naomi signing key).
   - Enroll its public PEM and SPKI SHA-256 fingerprint into `installer/install.sh` and sign the final `release-manifest.json` -> `release-manifest.json.sig`.
   - Provision dedicated public recovery SSH host key and recovery attestation keypair for the public recovery image.
2. **Physical Hardware Qualification (SM-G985F / y2s)**:
   - Flash and test the independently built public `naomi-linux-sm-g985f-boot.img` (100% open-source outer boot v2 stub), public recovery image, and fresh Debian 13 ARM64 rootfs on physical `SM-G985F` hardware with LK3rd.
   - Physically verify: battery-only boot, USB disconnect/reconnect (`usb0` + `ttyGS0`), 1440×3200 portrait console font & Buffyboard OSK under Boot-056 N-005, OLED sleep/wake & long-press poweroff, BCM4375 Wi-Fi with user-extracted firmware (384-slab Boot-056 prealloc), MAX77705 charger fail-safe, ACPM DVFS/TMU, and default `nftables` firewall.
3. **GitHub Repository Target Clarification & Publication Approval**:
   - Confirm whether `internatofthings-coded/S20-Plus-Linux` should be permitted in public docs and `installer/install.sh` default `NAOMI_REPO` (note: migrated `security/audit-secret-scan.py` line 21 currently flags `internatofthings-coded` as `private_github_user`).
   - Provision GitHub push credentials and grant explicit publication approval before any `git push` or GitHub Release creation.
