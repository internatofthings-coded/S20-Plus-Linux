# Naomi Linux Public Edition — Blockers & Consolidated Administrator Requests

All locally achievable phases (Phases A–F and local Phase G preparation) are **complete** as of 2026-12-08. The items below represent the only remaining administrator inputs and human-intervention gates before public publication and stable-release promotion.

## 1. Consolidated Optional Reference Reconciliation (`/mnt/dev-storage/Naomi-Public/reference`)

As of 2026-12-08, `/mnt/dev-storage/Naomi-Public/reference` is **empty**. Clean, independently tested public implementations have been completed for all Phase B items (106 M5 installer tests, 20 offline qualification checks, `fastboot-guard.sh`, `naomi-recovery-attest`, non-blocking `naomi-ttygs0-getty.py` + `naomi-usb-gadget.sh`, and ARM64 `libnaomi_uinput_filter.so`).

If you still wish to reconcile exact personal-deployment source files against these public implementations, place scrubbed non-sensitive copies in `/mnt/dev-storage/Naomi-Public/reference`:

1. Personal M5 `install.sh` + 88-test / 20-check harnesses + recovery `naomi-recovery-attest` source.
2. Personal `ttyGS0` serial-getty remediation unit/helper + USB gadget config.
3. Personal Buffyboard N-005 compatibility filter / unit file (and confirm if an upstream Buffyboard binary build should be bundled).

## 2. Mandatory Human-Intervention Gates Before Public Release

1. **Dedicated Public-Edition Production Signing Keys (Never Reuse Personal Keys):**
   - Generate an offline Ed25519 signing keypair dedicated solely to Naomi Linux Public Edition.
   - Enroll its public PEM and DER-SPKI SHA-256 into `installer/install.sh` (`NAOMI_PINNED_RELEASE_PUBKEY_PEM` and `NAOMI_PINNED_RELEASE_PUBKEY_SHA256`), keeping `NAOMI_ALLOW_SYNTHETIC_QUALIFICATION=0`.
   - Provision dedicated public recovery SSH host key and recovery attestation keypair for `naomi-linux-sm-g985f-recovery.img`.
   - Sign `release-out/v0.1.0-public/release-manifest.json` -> `release-manifest.json.sig` with `--release-channel production`.
2. **Physical Hardware Qualification on SM-G985F (`y2s`) with LK3rd:**
   - Flash and test the independently built public `naomi-linux-sm-g985f-boot.img` (100% open-source outer boot v2 stub), `naomi-linux-sm-g985f-recovery.img`, and `naomi-linux-debian13-arm64-rootfs.tar.zst` on physical hardware.
   - Verify: battery-only boot, USB disconnect/reconnect (`usb0` + `ttyGS0`), 1440×3200 portrait console font & OSK margin (`naomi-display-ctl`), Buffyboard touch typing under Boot-056 N-005, OLED sleep/wake & long-press poweroff (`boros_oled.ko` + `naomi-powerkeyd`), BCM4375 Wi-Fi with user-extracted firmware (384-slab Boot-056 prealloc), MAX77705 charger fail-safe, ACPM DVFS/TMU, and live `nftables` firewall.
3. **GitHub Credentials & Explicit Publication Approval:**
   - Provision GitHub credentials for `https://github.com/internatofthings-coded/S20-Plus-Linux` and approve the initial `git push` and GitHub Release upload of `release-out/v0.1.0-public/`.
