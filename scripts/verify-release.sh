#!/usr/bin/env bash
# Verify a Naomi Linux release directory (checksums, boot & recovery AVB footers, asset limits, secret scan).
set -euo pipefail

if [ "$#" -ne 1 ]; then
    echo "Usage: $0 <release-dir>" >&2
    exit 2
fi

REL_DIR="$(cd "$1" && pwd)"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

echo "[verify] 1. Verifying SHA256SUMS.txt..."
(cd "$REL_DIR" && sha256sum -c SHA256SUMS.txt)

echo "[verify] 2. Verifying Android boot v2 AVB hash footers..."
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
ln -sf "$REL_DIR/naomi-linux-sm-g985f-boot.img" "$TMP/boot.img"
avbtool verify_image --image "$TMP/boot.img"
if [ -f "$REL_DIR/naomi-linux-sm-g985f-recovery.img" ]; then
    rm -f "$TMP/boot.img"
    ln -sf "$REL_DIR/naomi-linux-sm-g985f-recovery.img" "$TMP/boot.img"
    avbtool verify_image --image "$TMP/boot.img"
fi

echo "[verify] 3. Checking GitHub Releases 2 GiB single-asset size constraint..."
for f in "$REL_DIR"/*; do
    [ -f "$f" ] || continue
    sz="$(stat -c '%s' "$f")"
    if [ "$sz" -gt 2147483648 ]; then
        echo "ERROR: $f exceeds GitHub 2 GiB release asset limit ($sz bytes)" >&2
        exit 1
    fi
done
echo "[verify] All release assets are well under GitHub's 2 GiB per-file limit."

echo "[verify] 4. Running recursive secret & privacy scan on release artifacts..."
python3 "$REPO_ROOT/security/audit-secret-scan.py" "$REL_DIR"

echo "RELEASE_VERIFY_OK"
