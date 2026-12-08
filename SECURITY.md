# Security Policy

## Current Status (`v0.1.0-public` Experimental Pre-Release)

> **Experimental & Not Physically Qualified:** Naomi Linux `v0.1.0-public` is an experimental pre-release that has passed Static, Offline/Synthetic, and ARM64 QEMU qualification only, with complete GPL/LGPL corresponding-source archives packaged alongside the release. Independent third-party security review, ephemeral-key recovery SSH provisioning, production publisher signing key enrollment, and physical `SM-G985F` hardware qualification remain pending before stable promotion. The automated installer (`installer/install.sh`) is preserved **fail-closed**.

## Supported Versions

Once formally released, only the latest public release of Naomi Linux for `SM-G985F` will receive security updates.

## Reporting a Vulnerability

Please report security vulnerabilities privately via GitHub Security Advisories on `https://github.com/internatofthings-coded/S20-Plus-Linux` rather than opening a public issue.

**Do NOT include** device serial numbers, IMEI, EFS/sec_efs dumps, Wi-Fi NVRAM/MAC calibration files, or private keys in vulnerability reports.

### Response Targets

- **Acknowledgement:** Within 72 hours.
- **Triage & Severity Assessment:** Within 7 days.
- **Remediation / Advisory:** Coordinated disclosure once a verified fix is available.

## Security Architecture & Known Review Gates

- **No default passwords or pre-baked credentials:** `root` and `naomi` accounts ship password-locked; SSH enforces key-only authentication (`PasswordAuthentication no`, `PermitRootLogin no`, forwarding disabled); zero SSH host keys or reusable private credentials are committed or embedded in recovery images.
- **Per-device first-boot identity:** `/etc/machine-id` and `/etc/ssh/ssh_host_ed25519_key` are generated uniquely on first boot.
- **Offline default-deny firewall:** `nftables` userspace is configured with `/etc/nftables.conf` (`policy drop` inbound) enabled before `network-pre.target` and `ssh.service`.
- **Signed releases & strict synthetic/production separation:** `installer/install.sh` enforces pinned Ed25519 production release manifests (`release_channel="production"`), rejects synthetic qualification manifests, enforces read-only/allowlisted fastboot via `fastboot-guard.sh`, and fails closed until a dedicated public-edition production key is enrolled.
- **Recovery SSH key lifecycle (open gate):** Static reusable SSH/attestation private keys must never be embedded in public recovery images; ephemeral host-generated per-session key injection is tracked as a mandatory pre-binary gate ([docs/RELEASE-POLICY.md](docs/RELEASE-POLICY.md)).
- **Integrity Verification vs. Cryptographic Publisher Authentication (Explicit AVB & Trust Boundary):**
  - **Unsigned AVB Hash Footer (`--algorithm NONE`, rollback index `0`, `Authentication Block: 0 bytes`):** Verifies `boot.img` and `recovery.img` payload hash integrity only (accidental corruption detection). It does **not** verify publisher identity and does **not** establish device-enforced Verified Boot.
  - **`SHA256SUMS.txt` over HTTPS:** Verifies bit-exact downloads from GitHub Releases transport; it does **not** provide offline cryptographic publisher authentication.
  - **Pinned Ed25519 Release Manifest (`release-manifest.json.sig` in `installer/install.sh`):** Provides offline cryptographic publisher authentication on the host computer once dedicated public signing keys are enrolled (currently preserved **fail-closed**). Even when enrolled, host-side publisher signatures do **not** establish device-enforced Verified Boot.
- **Kernel & runtime hardening:** See [security/threat-model.md](security/threat-model.md) and [docs/QUALIFICATION-REPORT.md](docs/QUALIFICATION-REPORT.md).
