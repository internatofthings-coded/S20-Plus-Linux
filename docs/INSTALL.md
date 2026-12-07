# Installation Guide — Naomi Linux (SM-G985F)

> **DATA LOSS & IRREVERSIBLE CHANGE WARNING:** Installing Naomi Linux replaces the Android `boot` partition and formats the `userdata` partition on your Samsung Galaxy S20+ (`SM-G985F`). Unlocking the bootloader trips Samsung Knox permanently (`0x1`) and voids warranty. Back up all personal data, `boot`, `efs`, and `sec_efs` before proceeding.

## Prerequisites

1. **Exact supported hardware:** Samsung Galaxy S20+ **`SM-G985F`** (Exynos 990 / `y2s`). Snapdragon models (`SM-G986U`, `SM-G986B`, etc.) are **incompatible** and rejected.
2. **Unlocked bootloader with LK3rd fastboot** installed and accessible over USB.
3. **Linux host** with `fastboot`, `openssl`, `sha256sum`, `tar`, `zstd`, `python3`, `ssh`, `scp`, and `>= 1 GiB` free space.
4. **Your own SSH public key** (e.g., `~/.ssh/id_ed25519.pub`) — Naomi Linux has **no default password** and enforces key-only SSH.
5. **Verified release artifacts** downloaded alongside `SHA256SUMS.txt` and a signed `release-manifest.json` + `.sig`.

## Step 1: Verify Downloaded Release Integrity

```bash
sha256sum -c SHA256SUMS.txt
```

## Step 2: Inspect the Installer and Run Non-Destructive Checks

Never pipe remote scripts directly into `bash`. Inspect `install.sh` first, then run `--check` and `--dry-run`:

```bash
less installer/install.sh
bash installer/install.sh --check --release-dir /path/to/release
bash installer/install.sh --install --dry-run \
  --release-dir /path/to/release \
  --ssh-pubkey ~/.ssh/id_ed25519.pub
```

## Step 3: Flash and Provision (Destructive — Requires Explicit Confirmation)

Once production release signing keys are enrolled and `--dry-run` passes:

```bash
bash installer/install.sh --install \
  --release-dir /path/to/release \
  --user naomi \
  --ssh-pubkey ~/.ssh/id_ed25519.pub \
  --recovery-identity /path/to/recovery-client-key
```

The installer will:
- Verify the Ed25519 release manifest signature and SHA-256 of every image.
- Confirm a single connected `SM-G985F` (`y2s`) device in LK3rd fastboot mode.
- Require explicit interactive confirmation before any destructive operation.
- Verify exact UFS `userdata` GPT PARTUUID (`52444e41-494f-2044-7573-657264617461`) and sector geometry before formatting.
- Flash **only** the `boot` partition and provision Debian 13 onto `userdata` (never touching `sboot`, PIT, `efs`, `sec_efs`, or modem partitions).

## Step 4: First Boot & Optional Wi-Fi Firmware

On first boot, `naomi-firstboot.service` generates a unique `/etc/machine-id` and `/etc/ssh/ssh_host_ed25519_key`. Connect over USB gadget networking (`172.16.42.1`) using your enrolled SSH key:

```bash
ssh naomi@172.16.42.1
```

To enable BCM4375 Wi-Fi, extract firmware from your own stock `vendor` backup following [firmware/README.md](../firmware/README.md).
