# Security Policy

## Current Status (`v0.1.0-alpha.1` Developer Preview)

> **Experimental / Pre-Review Status:** Naomi Linux `v0.1.0-alpha.1` / `v0.1.0-public` is an experimental pre-release awaiting independent third-party security review, completion of ephemeral-key recovery SSH provisioning, full Debian 13 corresponding-source archival, production signing key enrollment, and physical `SM-G985F` hardware qualification. The automated installer fails closed until production signing keys are enrolled.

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
- **Explicit AVB trust boundary:** Boot images use unsigned AVB SHA-256 hash footers (`--algorithm NONE`); host-side release signatures do not provide device-enforced Verified Boot.
- **Kernel & runtime hardening:** See [security/threat-model.md](security/threat-model.md) and [docs/QUALIFICATION-REPORT.md](docs/QUALIFICATION-REPORT.md).
