# Installation Guide — Naomi Linux (SM-G985F)

> **DATA LOSS & IRREVERSIBLE CHANGE WARNING:** Installing Naomi Linux replaces the Android `boot` partition and formats the `userdata` partition on your Samsung Galaxy S20+ (`SM-G985F`). Unlocking the bootloader trips Samsung Knox permanently (`0x1`) and voids warranty. Back up all personal data, `boot`, `efs`, and `sec_efs` before proceeding.

> **UNSIGNED AVB LIMITATION:** Naomi Linux boot images include an AVB SHA-256 hash footer with `--algorithm NONE` (rollback index `0`) so the installer never modifies bootloader trust chains or triggers irreversible rollback fuses. Host-side Ed25519 release signatures authenticate your download on the host computer; they do **not** establish device-enforced Verified Boot.

## Prerequisites

1. **Exact supported hardware:** Samsung Galaxy S20+ **`SM-G985F`** (Exynos 990 / `y2s`). Snapdragon models (`SM-G986U`, `SM-G986B`, etc.) and S20 Ultra (`z3s`) are **incompatible** and rejected by the installer.
2. **Unlocked bootloader with LK3rd fastboot** installed and accessible over USB.
3. **Linux host** with `fastboot`, `openssl`, `sha256sum`, `tar`, `zstd`, `python3`, `ssh`, `scp`, and `>= 1 GiB` free space.
4. **Optional SSH public key** (e.g., `~/.ssh/id_ed25519.pub`) — Naomi Linux has **no default password** and enforces key-only SSH. You can enroll an SSH key during installation (`--ssh-pubkey`) or during local first-boot onboarding (`naomi-setup`).
5. **Verified release artifacts** downloaded from GitHub Releases alongside `SHA256SUMS.txt` and a signed `release-manifest.json` + `release-manifest.json.sig`.

## Step 1: Verify Downloaded Release Integrity

```bash
sha256sum -c SHA256SUMS.txt
```

## Step 2: Inspect the Installer and Run Read-Only Pre-Flight Checks

Never pipe remote scripts directly into `bash`. Inspect `install.sh` and `fastboot-guard.sh` first, then run `--check` and `--dry-run` (both strictly enforce read-only fastboot via `fastboot-guard.sh`):

```bash
less installer/install.sh
bash installer/install.sh --check --release-dir /path/to/release
bash installer/install.sh --install --dry-run \
  --version v0.1.0-public \
  --release-dir /path/to/release \
  --ssh-pubkey ~/.ssh/id_ed25519.pub
```

## Step 3: Flash and Provision (Destructive — Requires Explicit `YES` Confirmation)

Once the production public-edition signing key is enrolled and `--dry-run` passes:

```bash
bash installer/install.sh --install \
  --version v0.1.0-public \
  --release-dir /path/to/release \
  --user naomi \
  --ssh-pubkey ~/.ssh/id_ed25519.pub \
  --recovery-identity /path/to/recovery-client-key
```

The installer will:
- Verify the pinned Ed25519 production release manifest signature and artifact sizes/SHA-256s in a private `0700` staging directory, re-verifying at point of use.
- Confirm a single connected `SM-G985F` (`y2s`) device in LK3rd fastboot mode.
- Require explicit interactive `YES` confirmation before any destructive step.
- Boot the USB recovery image, cryptographically verify fastboot serial + fresh nonce Ed25519 attestation over pinned SSH, and verify exact UFS `userdata` GPT PARTUUID (`52444e41-494f-2044-7573-657264617461`) and sector geometry before formatting.
- Flash **only** the `boot` partition (`fastboot-guard.sh` blocks all writes to `sboot`, `pit`, `efs`, `sec_efs`, `modem`, `lk3rd`, `vbmeta`, `dtbo`, etc.).

## Step 4: First Boot, Local Onboarding & Optional Wi-Fi Firmware

On first boot:
1. `nftables.service` enables the default-deny inbound firewall **before** networking or SSH start.
2. `naomi-firstboot.service` generates a unique `/etc/machine-id` and `/etc/ssh/ssh_host_ed25519_key`.
3. `naomi-display.service` configures a readable `16×32` console font and OSK-safe terminal height on the 1440×3200 portrait OLED display.
4. `naomi-onboarding.service` launches `naomi-setup` on local `tty1` so you can configure your username, local console password, optional SSH key, hostname, font size, and networking — without needing internet access first.

Connect over USB gadget networking (`172.16.42.1`) using your enrolled SSH key:

```bash
ssh naomi@172.16.42.1
```

To enable BCM4375 Wi-Fi, extract firmware from your own stock `vendor` backup following [firmware/README.md](../firmware/README.md).
