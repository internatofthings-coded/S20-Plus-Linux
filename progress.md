# Naomi Linux Public Edition — Development Progress

Last updated: 2026-12-08 (Phase A complete; Phase B–F execution in progress)

## 1. Verified Baseline State (Phase A Audit)

All items below were **directly inspected and verified** in `/mnt/dev-storage/Naomi-Public/work/Naomi-Linux` on 2026-12-08:

### Repository & Clean Git Baseline
- Initialized local Git repository on branch `main` after verifying zero sensitive material.
- Baseline commit `74c6ff5` (`chore: import clean Dec 7 2026 public distribution baseline`, 87 files, 30,529 insertions).
- Verified `security/audit-secret-scan.py .` -> **PASS** (`0 findings across 87 file(s)`).
- Additional regex audit for personal emails, `/home/*` paths, private IPs, and tokens -> **0 private findings** (only standard `172.16.42.1/24` USB gadget subnet and upstream GPL copyright headers).
- Read-only reference directory `/mnt/dev-storage/Naomi-Public/reference` exists (`drwxr-x---`) and is currently **empty**.

### Host Environment & Toolchain (Verified)
- Host: Fedora 44 x86_64 (`7.3.4-200.fc44.x86_64`), unprivileged build user, 4 CPU cores, 7.7 GiB RAM, 77 GiB free on `/dev/sdb1`.
- Available build tools: `aarch64-linux-gnu-gcc`, `gcc`, `make`, `bc`, `flex`, `bison`, `perl`, `dtc`, `mkbootimg`, `unpack_bootimg`, `avbtool`, `cpio`, `ar`, `depmod`, `qemu-system-aarch64`, `qemu-aarch64-static`, `mke2fs`/`mkfs.ext4`, `debugfs`, `e2fsck`, `resize2fs`, `dpkg`, `dpkg-deb`, `openssl`, `gpg`, `zstd`, `xz`, `tar`, `curl`, `wget`, `fastboot`, `adb`, `python3`, `git`, `unshare`, `podman`.
- Not installed on host: `debootstrap`, `mmdebstrap`, `fakeroot`, `clang`, `shellcheck`, `pytest`, `lz4`, `sgdisk`, Python `cryptography`. (None block builds: rootfs builds unprivileged inside `qemu-system-aarch64`, and Ed25519 uses `openssl`.)
- Public internet access verified (`cdn.kernel.org` returns HTTP 200 for `linux-6.12.119.tar.xz`).

### Existing Implementation Verification Results
1. **Static validation (`tests/test-static-config.sh`)**: **PASS**.
2. **Secret/privacy scan (`security/audit-secret-scan.py`)**: **PASS** (0 findings across 87 files).
3. **Offline installer security test suite (`tests/test-installer-offline.py`)**: **37/37 PASS** (Note: `README.md` claimed 45 tests; 8 Bundle A/B tests are skipped because `scripts/install-bundle-a.sh` and `scripts/install-bundle-b.sh` are not in the public repo).
4. **Telemetry self-test (`naomi-telemetry.py --self-test`)**: **5/5 PASS**.
5. **Powerkey daemon self-test (`naomi-powerkeyd.py --self-test`)**: **18/18 PASS**.
6. **Device tree compilation (`dtc -I dts -O dtb kernel/dts/exynos990-y2s.dts`)**: **PASS** (80 KiB DTB produced; 10 non-fatal `gpios_property` warnings on phandle cell 0).
7. **22-patch kernel series (`kernel/patches/0001`–`0022`)**: Directly verified against Boot-056 requirements:
   - `0016`: N-004 (`max77705_charger` fail-closed disable, teardown ordering, readback verification).
   - `0017`: N-005 (unprivileged `/dev/uinput` OSK key allowlist, SysRq exclusion via `untrusted_virtual`).
   - `0018`: N-001 (Exynos 990 S2MPU dedicated 64 KiB DMA pool and bounce buffers).
   - `0019`: N-002 (fail-closed S2MPU revocation state machine, quarantine, `pci_clear_master` DMA halt).
   - `0020`: N-003 (ACPM SRAM bounds, channel metadata, mailbox IDs, mutable queue index validation).
   - `0021`: N-006 (UFS physical/DMA address disclosure removal and rate-limited OCS logs).
   - `0022`: Boot-056 commit `713a068dcdc3d22e58679aa6c47c903bfbcf67ad` — 384 preallocated 64 KiB slabs in `GFP_KERNEL`, bounded async refill up to 512 slabs, standby 64 KiB large bounce buffers.
   - `exynos990-y2s_defconfig`: `CONFIG_LOCALVERSION="-naomi056"`, `CONFIG_SECURITY_DMESG_RESTRICT=y`, `CONFIG_MAGIC_SYSRQ_DEFAULT_ENABLE=0x0`, `CONFIG_NF_TABLES=y`, `CONFIG_NF_TABLES_INET=y`, `CONFIG_NFT_CT=y`, `CONFIG_NF_CONNTRACK=y`, `CONFIG_NFT_REJECT_INET=y`, `CONFIG_INPUT_UINPUT=m`, `CONFIG_BRCMFMAC=y`.

### Gaps & Defects Identified During Phase A Audit (To Fix in Phases B–G)
1. **No release artifacts exist yet**: `release-out/` and `build/` do not exist; claims in `CHANGELOG.md` about 159 packages / 480 modules / built images are unverified until freshly built.
2. **Rootfs builder path bug**: `rootfs/packages/debian-trixie-base.sha256` uses `debian-pool/<pkg>.deb` relative paths while `rootfs/build-rootfs.sh` copies `$DEBIAN_POOL/$fname` to `$WORK/stage/debs/$fname` and then globs `/mnt/stage/debs/*.deb` (which fails when `$fname` contains `debian-pool/`). Needs clean pool download + verification script and bug fix in `build-rootfs.sh`.
3. **Missing `nftables` userspace in rootfs**: `docs/KNOWN-LIMITATIONS.md` notes `nftables` is not in the offline package list. Phase C requires `nftables` installed and enabled by default before network services are exposed.
4. **Missing interactive first-boot onboarding**: Current `naomi-firstboot.sh` only creates SSH host keys and applies a pre-staged pubkey; Phase C requires a secure first-boot onboarding flow (username creation, local auth, optional SSH key enrollment, hostname, networking, firmware setup) while retaining local terminal access before networking.
5. **Missing USB gadget / `ttyGS0` safe serial-getty remediation**: No USB composite gadget setup (`usb0` ECM + `ttyGS0` ACM) or non-blocking `ttyGS0` serial-getty configuration is present in the rootfs overlay.
6. **Missing Buffyboard package & N-005 compatibility layer**: `buffyboard` (and its systemd service `naomi-buffyboard.service` / compatibility alias for `naomi-powerkeyd.py`) is not included, and no userspace uinput capability filter exists for N-005.
7. **Missing terminal readability / font / orientation & adaptive MOTD (Phase D)**: Kernel defconfig only enables 8×8 and 8×16 fonts (`# CONFIG_FONTS is not set`) for a 1440×3200 portrait display; no configurable large framebuffer font (`ter-v32n`/`ter-v24n`), no OSK viewport/margin helper, and no adaptive Naomi MOTD exist yet.
8. **Installer & release artifact naming mismatch**: `installer/install.sh` defaults to `NAOMI_VERSION=v0.3.0`, `NAOMI_REPO=naomi-linux/Naomi-Linux`, expects `naomi-components-*.tar.zst` and `boot-recovery-*.img`, and references "Boot-052"/"Boot-051" in `--help`, whereas `scripts/build-release.sh` produces `naomi-linux-sm-g985f-boot.img` and `naomi-linux-debian13-arm64-rootfs.tar.zst` without a recovery image or components tarball. Also, the newer M5 installer (88 tests + 20 offline qualification checks, independent read-only fastboot guard, separation of synthetic qualification vs production signing) needs integration/reconciliation.
9. **Stale documentation & scanner conflict**:
   - `SECURITY.md` links to missing `docs/SECURITY-AUDIT-REPORT.md`.
   - `README.md` claims 45 installer tests (only 37 exist).
   - `security/audit-secret-scan.py` flags `internatofthings-coded` as `private_github_user`, conflicting with the handoff's intended public repository `https://github.com/internatofthings-coded/S20-Plus-Linux` (must be clarified/updated cleanly).
   - Several runtime scripts/units still reference internal `boros-*` naming (`boros-buffyboard.service`, `boros-powerkeyd`, `boros-telemetry`).

## 2. Active Execution Log

- [2026-12-08] Phase A inspection, secret scan, baseline tests, and clean Git baseline (`74c6ff5`) completed.
- [2026-12-08] Next: Download verified upstream Linux 6.12.119 LTS and `SoMainline/uniLoader` (`0bd1dd1`), verify clean kernel compilation & patch application, then execute Phases B–G autonomously.
