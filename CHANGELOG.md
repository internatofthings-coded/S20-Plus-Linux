# Changelog

## v0.1.0-public (Unreleased — Pending Physical Hardware & Publication Gates)

- Initial independent public distribution edition of Naomi Linux for Samsung Galaxy S20+ (`SM-G985F`, Exynos 990 / `y2s`).
- Linux `6.12.119` LTS kernel with 22 Exynos 990 hardware and security hardening patches (Boot-056 series: N-001 through N-006).
- 100% open-source Android boot v2 image (`uniLoader` + `Image` + `exynos990-y2s.dtb` + clean Debian 13 initramfs; zero proprietary Samsung blobs).
- Reproducible Debian 13 (`trixie`) ARM64 root filesystem constructed from scratch in unprivileged ARM64 QEMU (159 verified official Debian packages + 480 vermagic-matched kernel modules).
- Security-hardened M5 installer (`install.sh`) with pinned Ed25519 manifest verification, private `0700` TOCTOU-safe staging, and pinned recovery SSH attestation.
- CycloneDX 1.5 SBOM, SLSA provenance metadata, SHA-256 checksums, and corresponding GPL source archive.
