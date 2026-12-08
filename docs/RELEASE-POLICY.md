# Release Policy & Publication Gates (`v0.1.0-alpha.1`)

## Current Publication Strategy: Source-Only Developer Preview

`v0.1.0-alpha.1` is an **early public developer preview** consisting strictly of source code, build scripts, kernel patches, configuration overlays, automated tests, and qualification documentation.

**Prebuilt binaries (`boot.img`, `recovery.img`, `rootfs.tar.zst`, `modules.tar.gz`, `components.tar.zst`, `uniLoader`) MUST NOT be uploaded to GitHub Releases under `v0.1.0-alpha.1`.**

## Mandatory Gates Before Any Binary or End-User Release

1. **Independent Third-Party Security Review:**
   - Complete independent review of kernel patches, M5 installer, `fastboot-guard.sh`, recovery attestation, `ttyGS0` supervisor, `libnaomi_uinput_filter.so`, rootfs overlay, and build pipeline.
2. **Recovery SSH Installation Mechanism Completion:**
   - Add SSH server support to the recovery environment using **per-installation ephemeral keys generated locally on the user's host** (never embedding static reusable SSH host or attestation private keys in any publicly downloadable recovery image).
3. **Complete GPL / LGPL Corresponding-Source Compliance:**
   - Archive and host under project control alongside any distributed binaries:
     - Exact upstream `linux-6.12.119.tar.xz` (`SHA-256: 143b287965acb9e270095b95894e59e2eba306d7e1f6b260d4ba74fca70c0333`) + all 22 Naomi patches, defconfig, DTS, `boros_oled`, and build scripts *(packaged in release pipeline)*.
     - Exact upstream `ivoszbg/uniLoader` commit `0bd1dd1` source archive + `y2s` patch and board files *(packaged in release pipeline)*.
     - Exact matching Debian 13 (`trixie`) source packages (`.dsc`, `.orig.tar.*`, `.debian.tar.*`) for all GPL/LGPL/copyleft packages redistributed in the rootfs and initramfs (`naomi-linux-installed-packages.tsv`) *(pending before stable binary release)*.
     - Full license texts in `LICENSES/` (`GPL-2.0-only.txt`, `GPL-3.0-or-later.txt`, `LGPL-2.1-or-later.txt`, and `MIT.txt` — *included*).
4. **Physical Hardware Qualification (`SM-G985F` / `y2s`):**
   - Physically flash and verify the independently built public boot image, recovery image, and Debian 13 rootfs on `SM-G985F` with LK3rd (battery-only boot, USB disconnect/reconnect, 1440×3200 console fonts & Buffyboard under N-005, OLED sleep/wake, BCM4375 Wi-Fi with user-extracted firmware, MAX77705 charger, ACPM DVFS/TMU, and live `nftables`).
5. **Dedicated Public-Edition Production Signing Keys:**
   - Generate a fresh offline Ed25519 signing keypair dedicated solely to Naomi Linux Public Edition (never reusing personal Naomi keys), enroll its public PEM and SPKI SHA-256 into `installer/install.sh`, and sign `release-manifest.json` with `--release-channel production`.

## Preserved Qualification Evidence

The frozen local qualification candidate at tag `qualification-candidate-d3cd22d` (`d3cd22d`) and its complete offline + QEMU ARM64 verification report are preserved in [docs/QUALIFICATION-REPORT.md](QUALIFICATION-REPORT.md).
