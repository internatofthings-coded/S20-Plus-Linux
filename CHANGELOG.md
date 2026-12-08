# Changelog

## v0.1.0-alpha.1 (Early Public Developer Preview — Source Only)

> **Experimental & Physically Unqualified:** Published for transparency, developer inspection, and independent third-party security review. Physical `SM-G985F` hardware qualification and automated signed-installer production key enrollment are still pending.

### Scope & Disclosures
- **Verification boundary:** Local release candidate (`v0.1.0-public`, built from qualification baseline `qualification-candidate-d3cd22d`) passed Static, Offline/Synthetic (20/20 + 106/106 M5 installer tests), and ARM64 QEMU first-boot qualification ([docs/QUALIFICATION-REPORT.md](docs/QUALIFICATION-REPORT.md)).
- **Corresponding source & licensing:** Bundled upstream `linux-6.12.119.tar.xz`, `ivoszbg/uniLoader@0bd1dd1`, Naomi kernel patches/configs/scripts, and full `GPL-2.0-only`, `GPL-3.0-or-later`, `LGPL-2.1-or-later`, and `MIT` license texts; matching Debian 13 source package archival is tracked before stable binary distribution.
- **Incomplete recovery SSH provisioning:** The clean recovery initramfs intentionally ships with zero private keys and does not yet include `sshd` or host-generated per-session ephemeral recovery key injection; automated end-user `--install`/`--reinstall` via `installer/install.sh` is not yet active.
- **Pending gates before stable release:** Independent third-party security review, recovery SSH ephemeral key lifecycle completion, matching Debian 13 source package archival, physical `SM-G985F` hardware qualification, and dedicated public Ed25519 signing key enrollment.

### Included Source & Qualification Tooling (from Frozen Qualification Candidate `d3cd22d`)
- Linux `6.12.119-naomi056-public` LTS ARM64 patch series (22 Exynos 990 hardware & Boot-056 security patches: N-001 through N-006, 384-slab preallocated S2MPU bounce pool with bounded async refill to 512 slabs) + `CONFIG_FONT_TER16x32=y` + `CONFIG_FRAMEBUFFER_CONSOLE_ROTATION=y` + sanitized reproducible kernel banner (`builder@naomi-linux`).
- Open-source `ivoszbg/uniLoader` (`0bd1dd1`) `y2s` board support and deterministic gzipped Debian 13 initramfs builders.
- Official Debian 13 (`trixie`) ARM64 package resolver (`rootfs/fetch-debian-pool.py`) and unprivileged QEMU ARM64 rootfs builder with preinstalled default-deny `nftables` enabled before networking, Wi-Fi userspace tools, and high-DPI Terminus console fonts.
- M5 installer prototype (`installer/install.sh`), independent read-only/allowlisted `fastboot-guard.sh`, deterministic Ed25519 manifest signer with immutable synthetic/production channel separation, FIFO-safe `O_NONBLOCK|O_NOFOLLOW` TOCTOU protections, recovery attestation helper (`naomi-recovery-attest`), 106 automated offline tests, and 20 structured offline qualification checks.
- Non-blocking USB composite gadget (`usb0` ECM + `ttyGS0` ACM) and UDC-aware `naomi-ttygs0-getty.py` supervisor.
- Reviewed N-005 `/dev/uinput` compatibility filter (`userspace/uinput-filter/naomi_uinput_filter.c`) and hardened `naomi-buffyboard.service` without weakening kernel uinput confinement.
- Usability tooling: interactive first-boot onboarding (`naomi-setup`), console font/orientation/OSK viewport manager (`naomi-display-ctl`), and adaptive width/SSH/monochrome MOTD (`naomi-motd`).
- Automated CI workflow, CycloneDX 1.5 SBOM & SLSA v1 provenance generators, and recursive secret/privacy scanner.
