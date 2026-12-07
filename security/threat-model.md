# Naomi Linux Security Architecture & Threat Model

## Trust Boundaries

1. **Build & Release Pipeline -> User Host:**
   - Every Debian 13 `.deb` package is SHA-256 verified against an explicit allowlist before rootfs assembly.
   - Release bundles include `SHA256SUMS.txt`, CycloneDX 1.5 SBOM (`naomi-linux-sbom.cdx.json`), SLSA build provenance (`naomi-linux-provenance.intoto.json`), and support offline Ed25519 manifest signing (`installer/sign-release-manifest.py`).
2. **Installer (`installer/install.sh`) -> Connected SM-G985F Device:**
   - Fails closed if no production Ed25519 release signing key is pinned (N-007).
   - Uses private `0700` staging directories (`mktemp -d`), symlink/hardlink rejection, and point-of-use SHA-256 re-verification to mitigate TOCTOU tampering (N-008).
   - Enforces exact `SM-G985F`/`y2s` + LK3rd fastboot verification, pinned recovery SSH host key, fastboot serial+nonce Ed25519 attestation, and full remote UFS `userdata` geometry verification before destructive operations (N-010).
3. **Kernel & Hardware Attack Surface (Boot-056 Hardening):**
   - **Wi-Fi DMA (N-001/N-002):** Dedicated 64 KiB-aligned/64 KiB-exclusive S2MPU bounce pool preallocated in sleepable `GFP_KERNEL` context with fail-closed quarantine and `pci_clear_master` DMA halt on revocation failure.
   - **ACPM Firmware IPC (N-003):** Overflow-checked SRAM bounds, channel ID/count validation, and runtime queue index revalidation before MMIO access.
   - **Charger Safety (N-004):** Fail-closed `max77705` charger disable on probe error, unbind, or shutdown with register readback verification (Stage 7 physically qualified).
   - **Unprivileged Input / SysRq (N-005):** Unprivileged `/dev/uinput` confined to OSK key allowlist; `untrusted_virtual` excluded from `sysrq_connect()`; `CONFIG_MAGIC_SYSRQ_DEFAULT_ENABLE=0x0` + `kernel.sysrq=0`.
   - **Infoleak Mitigation (N-006):** UFS physical/DMA address format strings removed; `CONFIG_SECURITY_DMESG_RESTRICT=y` + `kernel.dmesg_restrict=1` + `kernel.kptr_restrict=1`.
4. **First-Boot & Runtime Userspace:**
   - Zero default passwords (`root` and `naomi` locked).
   - SSH key-only authentication (`PermitRootLogin no`, `PasswordAuthentication no`, forwarding disabled).
   - Unique `/etc/machine-id` and `/etc/ssh/ssh_host_ed25519_key` generated on first boot.
   - Least-privilege systemd unit sandboxing (`NoNewPrivileges`, `ProtectSystem=strict`, `ProtectHome=yes`, `PrivateTmp=yes`, `MemoryMax=32M`).
   - Default-deny inbound `/etc/nftables.conf` policy ready for `nftables`.
