#!/usr/bin/env bash
# Offline inspection of generated Debian 13 ARM64 rootfs tarball & ext4 image.
set -euo pipefail

if [ "$#" -lt 1 ]; then
    echo "Usage: $0 <rootfs.tar.zst> [rootfs.ext4]" >&2
    exit 2
fi

TAR_ZST="$1"
EXT4_IMG="${2:-}"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "[rootfs-audit] 1. Checking tar.zst archive integrity and listing..."
TMP_LIST="$(mktemp)"
trap 'rm -f "$TMP_LIST"' EXIT
zstd -dc "$TAR_ZST" | tar -tf - > "$TMP_LIST"

echo "[rootfs-audit] 2. Verifying required files exist..."
for req in \
    "./etc/naomi-rootfs-ready" \
    "./etc/sysctl.d/90-naomi-security.conf" \
    "./etc/ssh/sshd_config.d/90-naomi-hardening.conf" \
    "./etc/nftables.conf" \
    "./etc/systemd/system/naomi-firstboot.service" \
    "./usr/local/sbin/naomi-firstboot.sh" \
    "./usr/local/sbin/naomi-enroll-key" \
    "./etc/machine-id"; do
    grep -Fxq "$req" "$TMP_LIST" || { echo "ERROR: Missing required file in rootfs: $req" >&2; exit 1; }
done

echo "[rootfs-audit] 3. Verifying forbidden files/secrets are ABSENT..."
if grep -Eq '(ssh_host_.*_key|authorized_keys|tailscaled|AdGuardHome|\.bash_history)' "$TMP_LIST"; then
    echo "ERROR: Forbidden file found in rootfs!" >&2
    grep -E '(ssh_host_.*_key|authorized_keys|tailscaled|AdGuardHome|\.bash_history)' "$TMP_LIST" >&2
    exit 1
fi

echo "[rootfs-audit] 4. Verifying kernel modules and depmod metadata are present..."
grep -Eq '^\./lib/modules/6\.12\.119-naomi056-.*/extra/boros_oled\.ko$' "$TMP_LIST" \
    || { echo "ERROR: boros_oled.ko missing from rootfs!" >&2; exit 1; }
grep -Eq '^\./lib/modules/6\.12\.119-naomi056-.*/modules\.dep$' "$TMP_LIST" \
    || { echo "ERROR: modules.dep missing from rootfs!" >&2; exit 1; }

echo "[rootfs-audit] 5. Verifying zero secrets inside rootfs tarball..."
python3 "$REPO_ROOT/security/audit-secret-scan.py" "$TAR_ZST"

if [ -n "$EXT4_IMG" ] && [ -f "$EXT4_IMG" ]; then
    echo "[rootfs-audit] 6. Verifying ext4 filesystem integrity..."
    e2fsck -f -n "$EXT4_IMG"
fi

echo "ROOTFS_OFFLINE_AUDIT_PASS"
