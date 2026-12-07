# Naomi Linux Security Architecture & Threat Model

## Trust Boundaries

1. **Build & Release Pipeline -> User Host:**
   - Every Debian 13 `.deb` package is SHA-256 verified against Debian's official `Release` -> `Packages.xz` metadata chain (`rootfs/fetch-debian-pool.py`) and pinned allowlists before rootfs assembly.
   - Release bundles include `SHA256SUMS.txt`, CycloneDX 1.5 SBOM (`naomi-linux-sbom.cdx.json`), SLSA v1 build provenance (`naomi-linux-provenance.intoto.json`), corresponding GPL source archive, and support offline Ed25519 manifest signing (`installer/sign-release-manifest.py`).
   - **Unsigned AVB Boundary (N-009):** Boot images carry an unsigned AVB SHA-256 hash footer (`--algorithm NONE`, rollback index `0`) so the installer never alters bootloader trust chains or trips irreversible rollback fuses. Host-side Ed25519 manifest signatures do **not** establish device-enforced Verified Boot.
2. **M5 Installer (`installer/install.sh`) -> Connected SM-G985F Device:**
   - Fails closed if no production Ed25519 release signing key is pinned (N-007).
   - Immutably separates synthetic qualification manifests (`release_channel="synthetic-qualification"`) from production signing (`release_channel="production"`).
   - Routes fastboot operations through independent `installer/fastboot-guard.sh` (strict read-only in `--check`/`--dry-run`; partition allowlist limited strictly to `boot` in live flash modes).
   - Uses private `0700` staging directories (`mktemp -d`), `O_NOFOLLOW | O_NONBLOCK` file opening (rejecting symlinks, hardlinks, FIFOs, and non-regular files), `0400` sealing, and point-of-use SHA-256 + signature re-verification to mitigate TOCTOU tampering (N-008).
   - Enforces exact `SM-G985F`/`y2s` + LK3rd fastboot verification, pinned recovery SSH host key, fastboot serial + fresh 256-bit nonce Ed25519 attestation (`naomi-recovery-attest`), and full remote UFS `userdata` geometry verification before formatting (N-010).
3. **Kernel & Hardware Attack Surface (Boot-056 Hardening):**
   - **Wi-Fi DMA (N-001/N-002/Boot-056):** Dedicated 64 KiB-aligned/64 KiB-exclusive S2MPU bounce pool (384 preallocated `GFP_KERNEL` slabs, bounded async refill up to 512 slabs, standby 64 KiB large buffers) with fail-closed quarantine and `pci_clear_master` DMA halt on revocation failure.
   - **ACPM Firmware IPC (N-003):** Overflow-checked SRAM bounds, channel ID/count validation, and runtime queue index revalidation before MMIO access.
   - **Charger Safety (N-004):** Fail-closed `max77705` charger disable on probe error, unbind, or shutdown with register readback verification.
   - **Unprivileged Input / SysRq (N-005):** Unprivileged `/dev/uinput` confined to OSK key allowlist; `untrusted_virtual` excluded from `sysrq_connect()`; `CONFIG_MAGIC_SYSRQ_DEFAULT_ENABLE=0x0` + `kernel.sysrq=0`. Userspace `libnaomi_uinput_filter.so` preserves OSK compatibility without weakening kernel enforcement.
   - **Infoleak Mitigation (N-006):** UFS physical/DMA address format strings removed; `CONFIG_SECURITY_DMESG_RESTRICT=y` + `kernel.dmesg_restrict=1` + `kernel.kptr_restrict=1`.
4. **First-Boot & Runtime Userspace:**
   - Zero default passwords (`root` and `naomi` locked).
   - SSH key-only authentication (`PermitRootLogin no`, `PasswordAuthentication no`, forwarding disabled).
   - Unique `/etc/machine-id` and `/etc/ssh/ssh_host_ed25519_key` generated on first boot.
   - Functional `nftables` userspace preinstalled and `/etc/nftables.conf` (`policy drop` inbound) loaded before `network-pre.target` and `ssh.service` — no internet required.
   - Least-privilege systemd unit sandboxing (`NoNewPrivileges`, `ProtectSystem=strict`, `ProtectHome=yes`, `PrivateTmp=yes`, bounded memory limits).
