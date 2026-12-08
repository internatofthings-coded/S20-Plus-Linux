# Changelog

## v0.1.0-alpha.1 (Early Public Developer Preview — Source Only)

> **Experimental & Physically Unqualified:** Source-only developer preview published for transparency, early developer inspection, and independent Codex/Daybreak security review. **No prebuilt binary images are distributed** and the **installer is NOT ready for end users**.

### Scope & Disclosures
- **Source-only preview:** Preserves the locally built qualification candidate (tagged locally at `qualification-candidate-d3cd22d`) and its verification evidence in [docs/QUALIFICATION-REPORT.md](docs/QUALIFICATION-REPORT.md) without uploading prebuilt binaries until complete GPL/LGPL corresponding-source archives are satisfied.
- **Incomplete recovery SSH provisioning:** The clean recovery initramfs intentionally ships with zero private keys and does not yet include `sshd` or host-generated per-session ephemeral recovery key injection; live end-user `--install`/`--reinstall` is not yet complete.
- **Pending gates before binary/end-user release:** Independent Codex/Daybreak security review, recovery SSH ephemeral key lifecycle completion, complete GPL/LGPL corresponding-source hosting (Linux `6.12.119`, `uniLoader@0bd1dd1`, and matching Debian 13 source packages), physical `SM-G985F` hardware qualification, and dedicated public Ed25519 signing key enrollment.

### Included Source & Qualification Tooling (from Frozen Qualification Candidate `d3cd22d`)
- Linux `6.12.119-naomi056-public` LTS ARM64 patch series (22 Exynos 990 hardware & Boot-056 security patches: N-001 through N-006, 384-slab preallocated S2MPU bounce pool with bounded async refill to 512 slabs) + `CONFIG_FONT_TER16x32=y` + `CONFIG_FRAMEBUFFER_CONSOLE_ROTATION=y` + sanitized reproducible kernel banner (`builder@naomi-linux`).
- Open-source `ivoszbg/uniLoader` (`0bd1dd1`) `y2s` board support and deterministic gzipped Debian 13 initramfs builders.
- Official Debian 13 (`trixie`) ARM64 package resolver (`rootfs/fetch-debian-pool.py`) and unprivileged QEMU ARM64 rootfs builder with preinstalled default-deny `nftables` enabled before networking, Wi-Fi userspace tools, and high-DPI Terminus console fonts.
- M5 installer prototype (`installer/install.sh`), independent read-only/allowlisted `fastboot-guard.sh`, deterministic Ed25519 manifest signer with immutable synthetic/production channel separation, FIFO-safe `O_NONBLOCK|O_NOFOLLOW` TOCTOU protections, recovery attestation helper (`naomi-recovery-attest`), 106 automated offline tests, and 20 structured offline qualification checks.
- Non-blocking USB composite gadget (`usb0` ECM + `ttyGS0` ACM) and UDC-aware `naomi-ttygs0-getty.py` supervisor.
- Reviewed N-005 `/dev/uinput` compatibility filter (`userspace/uinput-filter/naomi_uinput_filter.c`) and hardened `naomi-buffyboard.service` without weakening kernel uinput confinement.
- Usability tooling: interactive first-boot onboarding (`naomi-setup`), console font/orientation/OSK viewport manager (`naomi-display-ctl`), and adaptive width/SSH/monochrome MOTD (`naomi-motd`).
- Automated CI workflow, CycloneDX 1.5 SBOM & SLSA v1 provenance generators, and recursive secret/privacy scanner.
