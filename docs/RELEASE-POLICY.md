# Release Policy & Publication Gates (`v0.1.0-public` Experimental Pre-Release)

## Current Publication Status: Experimental Pre-Release (Complete Corresponding Source)

`v0.1.0-public` is an **experimental, physically unqualified pre-release** containing prebuilt `SM-G985F` (`y2s`) images (`boot.img`, `recovery.img`, `rootfs.tar.zst`, `components.tar.zst`, `modules.tar.gz`, `uniLoader`, `dtb`, initramfs) accompanied on the same GitHub Release by **complete corresponding source archives** for every copyleft and Debian component distributed in binary form.

## Mandatory Licensing & Corresponding-Source Compliance (Satisfied for `v0.1.0-public`)

Every binary release published under Naomi Linux MUST ship complete corresponding source archives directly alongside the binaries (never deferred to later releases and never relying solely on external third-party mirrors):

- **Linux Kernel `6.12.119` LTS (`GPL-2.0-only`):** Exact upstream `linux-6.12.119.tar.xz` (`SHA-256: 143b287965acb9e270095b95894e59e2eba306d7e1f6b260d4ba74fca70c0333`) + all 22 Naomi patches, defconfig, DTS, `boros_oled.c`, and build scripts (`naomi-linux-gpl-source-v0.1.0-public.tar.xz`).
- **`ivoszbg/uniLoader` (`GPL-2.0-only`):** Exact upstream commit `0bd1dd1b55420bebf6ddf24a4e46b16372ae53fb` source archive (`uniLoader-0bd1dd1-source.tar.xz`) + `y2s` patch and board files.
- **Debian 13 (`trixie`) ARM64 Bundled Packages (170 `.deb`s -> 175 Unique Source Packages):** Exact matching `.dsc`, `.orig.tar.*`, `.debian.tar.*` / `.tar.*` files for all **109** primary `Source` packages plus all **66** `Built-Using` and `Static-Built-Using` packages (`548` SHA-256 & `.dsc`-verified files archived in `naomi-linux-debian13-source-v0.1.0-public.tar`, mapped in `naomi-linux-debian13-sources.tsv` and pinned in `rootfs/packages/debian-trixie-sources.sha256`).
- **Full License Texts (`LICENSES/`):** `GPL-2.0-only.txt`, `GPL-3.0-or-later.txt`, `LGPL-2.1-or-later.txt`, and `MIT.txt`.

## Remaining Gates Before Stable Release Promotion

1. **Physical Hardware Qualification (`SM-G985F` / `y2s`):**
   - Physically flash and verify the independently built public `boot.img`, `recovery.img`, and Debian 13 rootfs on `SM-G985F` with LK3rd (battery-only boot, USB disconnect/reconnect, 1440×3200 console fonts & Buffyboard under N-005, OLED sleep/wake, BCM4375 Wi-Fi with user-extracted firmware, MAX77705 charger, ACPM DVFS/TMU, and live `nftables`).
2. **Independent Third-Party Security Review:**
   - Complete independent review of kernel patches, M5 installer, `fastboot-guard.sh`, recovery attestation, `ttyGS0` supervisor, `libnaomi_uinput_filter.so`, rootfs overlay, and build pipeline.
3. **Recovery SSH Installation Mechanism Completion:**
   - Add SSH server support to `recovery.img` using **per-installation ephemeral keys generated locally on the user's host** (never embedding static reusable SSH host or attestation private keys in any publicly downloadable recovery image).
4. **Dedicated Public-Edition Publisher Ed25519 Signing Key Enrollment:**
   - Generate a fresh offline Ed25519 publisher signing keypair dedicated solely to Naomi Linux Public Edition, enroll its public PEM and SPKI SHA-256 into `installer/install.sh` (currently preserved **fail-closed**), and sign `release-manifest.json` with `--release-channel production`.

## Integrity vs. Publisher Authentication Boundary

Unsigned AVB hash footers (`--algorithm NONE`) provide payload integrity verification only and do **not** authenticate the publisher or provide device-enforced Verified Boot. Offline cryptographic publisher authentication is established only by a pinned Ed25519 release manifest signature (`release-manifest.json.sig`, currently fail-closed pending key enrollment).

## Qualification Evidence

See [docs/QUALIFICATION-REPORT.md](QUALIFICATION-REPORT.md) for full Static, Offline/Synthetic, and QEMU ARM64 verification evidence.
