#!/usr/bin/env bash
# Static configuration, shell syntax, Python syntax, and JSON validation for Naomi Linux.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "[static] Checking bash syntax on all .sh scripts..."
for f in $(find "$REPO_ROOT" -name '*.sh' ! -path '*/.git/*' ! -path '*/build/*' ! -path '*/release-out/*' | sort); do
    bash -n "$f"
done

echo "[static] Checking POSIX sh syntax on initramfs/firstboot/gadget scripts..."
sh -n "$REPO_ROOT/device/sm-g985f/initramfs/init"
sh -n "$REPO_ROOT/rootfs/overlay/usr/local/sbin/naomi-firstboot.sh"
sh -n "$REPO_ROOT/rootfs/overlay/usr/local/sbin/naomi-enroll-key"
sh -n "$REPO_ROOT/rootfs/overlay/usr/local/sbin/naomi-usb-gadget.sh"
bash -n "$REPO_ROOT/rootfs/overlay/usr/local/sbin/naomi-setup"
bash -n "$REPO_ROOT/rootfs/overlay/etc/profile.d/20-naomi-tty-layout.sh"
bash -n "$REPO_ROOT/rootfs/overlay/etc/profile.d/99-naomi-motd.sh"

echo "[static] Checking Python syntax..."
for f in $(find "$REPO_ROOT" -name '*.py' ! -path '*/.git/*' ! -path '*/build/*' ! -path '*/release-out/*' | sort); do
    python3 -B -c 'import ast, pathlib, sys; ast.parse(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"), filename=sys.argv[1])' "$f"
done

echo "[static] Checking JSON files..."
for f in $(find "$REPO_ROOT" -name '*.json' ! -path '*/.git/*' ! -path '*/build/*' ! -path '*/release-out/*' | sort); do
    python3 -m json.tool "$f" >/dev/null
done

echo "[static] Checking systemd unit files with systemd-analyze verify (if available)..."
if command -v systemd-analyze >/dev/null 2>&1; then
    for u in "$REPO_ROOT"/rootfs/overlay/etc/systemd/system/naomi-*.service "$REPO_ROOT"/rootfs/overlay/etc/systemd/system/naomi-*.timer; do
        # Basic syntax check (ignore missing target executables on host)
        systemd-analyze verify "$u" 2>&1 | grep -vE 'not found|No such file|is not executable|Failed to load' || true
    done
fi

echo "STATIC_CONFIG_PASS"
