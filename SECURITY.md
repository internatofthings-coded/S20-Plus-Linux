# Security Policy

## Supported Versions

Only the latest public release of Naomi Linux for `SM-G985F` receives security updates.

## Reporting a Vulnerability

Please report security vulnerabilities privately via GitHub Security Advisories on the project repository (once published) rather than opening a public issue.

**Do NOT include** device serial numbers, IMEI, EFS/sec_efs dumps, Wi-Fi NVRAM/MAC calibration files, or private keys in vulnerability reports.

### Response Targets

- **Acknowledgement:** Within 72 hours.
- **Triage & Severity Assessment:** Within 7 days.
- **Remediation / Advisory:** Coordinated disclosure once a verified fix is available.

## Security Architecture

- **No default passwords:** `root` and `naomi` accounts are password-locked; SSH enforces key-only authentication (`PasswordAuthentication no`, `PermitRootLogin no`).
- **Per-device first-boot identity:** `/etc/machine-id` and `/etc/ssh/ssh_host_ed25519_key` are generated uniquely on first boot.
- **Signed releases:** `installer/install.sh` enforces pinned Ed25519 release manifest verification and fails closed unless a valid production signing key is enrolled.
- **Kernel & runtime hardening:** See [security/threat-model.md](security/threat-model.md) and [docs/SECURITY-AUDIT-REPORT.md](docs/SECURITY-AUDIT-REPORT.md).
