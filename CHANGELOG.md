# Changelog

## v0.1.0-public (Experimental Pre-Release — SM-G985F / Exynos 990)

> **Experimental & Not Physically Qualified:** Downloadable pre-release candidate that passed Static, Offline/Synthetic (20/20 checks & 106/106 M5 installer security tests), and ARM64 QEMU first-boot qualification, packaged with complete GPL/LGPL corresponding-source archives. Physical `SM-G985F` hardware qualification, independent third-party security review, ephemeral-key recovery SSH provisioning, and production publisher Ed25519 key enrollment remain pending before stable promotion. `installer/install.sh` is preserved **fail-closed**.

### Added & Resolved in `v0.1.0-public`
- **Complete GPL/LGPL corresponding-source distribution:** Added `rootfs/fetch-debian-sources.py` and pinned `rootfs/packages/debian-trixie-sources.sha256` covering all **175/175** Debian 13 `Source`, `Built-Using`, and `Static-Built-Using` source packages (`548` SHA-256 & `.dsc`-verified files packaged in `naomi-linux-debian13-source-v0.1.0-public.tar` + `naomi-linux-debian13-sources.tsv`), alongside exact upstream `linux-6.12.119.tar.xz`, `uniLoader-0bd1dd1-source.tar.xz`, `naomi-linux-gpl-source-v0.1.0-public.tar.xz`, and full `GPL-2.0-only`, `GPL-3.0-or-later`, `LGPL-2.1-or-later`, and `MIT` license texts in `LICENSES/`.
- **Privacy & cleanliness remediation:** Fixed rootfs overlay packaging in `rootfs/build-rootfs.sh` and `tests/test-static-config.sh` so host `__pycache__/*.pyc` bytecode files are never staged into distributed rootfs archives, rebuilt the clean Debian 13 ARM64 rootfs in QEMU, removed internal development tracking records from `HEAD`, and generalized `security/audit-secret-scan.py` with `--extra-patterns-file`.
- **SM-G985F manual installation guide & trust-boundary clarity:** Documented concise manual installation from prebuilt binaries without compiling (`docs/INSTALL.md`), explicitly distinguishing unsigned AVB payload integrity (`--algorithm NONE`) from HTTPS `SHA256SUMS.txt` integrity and host-side cryptographic publisher authentication (`release-manifest.json.sig`, currently fail-closed).

## v0.1.0-alpha.1 (Early Public Developer Preview — Source Only)

### Included Source & Qualification Tooling (from Frozen Qualification Candidate `d3cd22d`)
- Linux `6.12.119-naomi056-public` LTS ARM64 patch series (22 Exynos 990 hardware & Boot-056 security patches: N-001 through N-006, 384-slab preallocated S2MPU bounce pool with bounded async refill to 512 slabs) + `CONFIG_FONT_TER16x32=y` + `CONFIG_FRAMEBUFFER_CONSOLE_ROTATION=y` + sanitized reproducible kernel banner (`builder@naomi-linux`).
- Open-source `ivoszbg/uniLoader` (`0bd1dd1`) `y2s` board support and deterministic gzipped Debian 13 initramfs builders.
- Official Debian 13 (`trixie`) ARM64 package resolver (`rootfs/fetch-debian-pool.py`) and unprivileged QEMU ARM64 rootfs builder with preinstalled default-deny `nftables` enabled before networking, Wi-Fi userspace tools, and high-DPI Terminus console fonts.
- M5 installer prototype (`installer/install.sh`), independent read-only/allowlisted `fastboot-guard.sh`, deterministic Ed25519 manifest signer with immutable synthetic/production channel separation, FIFO-safe `O_NONBLOCK|O_NOFOLLOW` TOCTOU protections, recovery attestation helper (`naomi-recovery-attest`), 106 automated offline tests, and 20 structured offline qualification checks.
- Non-blocking USB composite gadget (`usb0` ECM + `ttyGS0` ACM) and UDC-aware `naomi-ttygs0-getty.py` supervisor.
- Reviewed N-005 `/dev/uinput` compatibility filter (`userspace/uinput-filter/naomi_uinput_filter.c`) and hardened `naomi-buffyboard.service` without weakening kernel uinput confinement.
- Usability tooling: interactive first-boot onboarding (`naomi-setup`), console font/orientation/OSK viewport manager (`naomi-display-ctl`), and adaptive width/SSH/monochrome MOTD (`naomi-motd`).
- Automated CI workflow, CycloneDX 1.5 SBOM & SLSA v1 provenance generators, and recursive secret/privacy scanner.
