# Security Policy

## Supported Versions

Only the latest public release of Naomi Linux for `SM-G985F` receives security updates.

## Reporting a Vulnerability

Please report security vulnerabilities privately via GitHub Security Advisories on `https://github.com/internatofthings-coded/S20-Plus-Linux` (once published) rather than opening a public issue.

**Do NOT include** device serial numbers, IMEI, EFS/sec_efs dumps, Wi-Fi NVRAM/MAC calibration files, or private keys in vulnerability reports.

### Response Targets

- **Acknowledgement:** Within 72 hours.
- **Triage & Severity Assessment:** Within 7 days.
- **Remediation / Advisory:** Coordinated disclosure once a verified fix is available.

## Security Architecture

- **No default passwords:** `root` and `naomi` accounts ship password-locked; SSH enforces key-only authentication (`PasswordAuthentication no`, `PermitRootLogin no`, forwarding disabled).
- **Per-device first-boot identity:** `/etc/machine-id` and `/etc/ssh/ssh_host_ed25519_key` are generated uniquely on first boot.
- **Offline default-deny firewall:** `nftables` userspace is preinstalled and `/etc/nftables.conf` (`policy drop` inbound) is enabled before `network-pre.target` and `ssh.service`.
- **Signed releases & strict synthetic/production separation:** `installer/install.sh` enforces pinned Ed25519 production release manifests (`release_channel="production"`), rejects synthetic qualification manifests, enforces read-only/allowlisted fastboot via `fastboot-guard.sh`, and fails closed until a dedicated public-edition production key is enrolled.
- **Explicit AVB trust boundary:** Boot images use unsigned AVB SHA-256 hash footers (`--algorithm NONE`); host-side release signatures do not provide device-enforced verified boot.
- **Kernel & runtime hardening:** See [security/threat-model.md](security/threat-model.md) and [docs/QUALIFICATION-REPORT.md](docs/QUALIFICATION-REPORT.md).
