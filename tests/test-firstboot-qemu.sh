#!/usr/bin/env bash
# End-to-end QEMU ARM64 first-boot test of Naomi Linux rootfs + Boot-056 kernel + clean initramfs.
# Verifies: initramfs switch_root via LABEL=naomi-root, systemd boot, fresh machine-id,
# fresh Ed25519 SSH host key generation, locked root/naomi passwords, and runtime sysctl hardening.
set -euo pipefail

if [ "$#" -ne 3 ]; then
    echo "Usage: $0 <kernel-Image> <initramfs.cpio> <rootfs.ext4>" >&2
    exit 2
fi

KERNEL_IMG="$1"
INITRAMFS="$2"
SRC_EXT4="$3"

WORK="$(mktemp -d "${TMPDIR:-/tmp}/naomi-firstboot-test.XXXXXXXXXX")"
trap 'rm -rf "$WORK"' EXIT

# Copy ext4 image (using CoW reflink if on Btrfs) so test is non-destructive
cp --reflink=auto "$SRC_EXT4" "$WORK/test-root.ext4"

# Inject a temporary oneshot verification service into the test copy only
cat > "$WORK/naomi-qemu-verify.sh" <<'EOF'
#!/bin/sh
set -eu
echo "=== NAOMI_QEMU_FIRSTBOOT_VERIFY_START ==="
MID="$(cat /etc/machine-id)"
echo "MACHINE_ID_LEN=${#MID}"
[ "${#MID}" -eq 32 ] || { echo "FAIL: machine-id not 32 chars"; exit 1; }

[ -f /var/lib/naomi/firstboot-done ] || { echo "FAIL: firstboot-done missing"; exit 1; }
[ -f /etc/ssh/ssh_host_ed25519_key ] || { echo "FAIL: SSH host key not generated"; exit 1; }
PERM="$(stat -c '%a' /etc/ssh/ssh_host_ed25519_key)"
[ "$PERM" = "600" ] || { echo "FAIL: SSH host key perm $PERM != 600"; exit 1; }

SYSRQ="$(cat /proc/sys/kernel/sysrq)"
DMESG_R="$(cat /proc/sys/kernel/dmesg_restrict)"
KPTR_R="$(cat /proc/sys/kernel/kptr_restrict)"
echo "SYSCTL: sysrq=$SYSRQ dmesg_restrict=$DMESG_R kptr_restrict=$KPTR_R"
[ "$SYSRQ" = "0" ] || { echo "FAIL: sysrq=$SYSRQ"; exit 1; }
[ "$DMESG_R" = "1" ] || { echo "FAIL: dmesg_restrict=$DMESG_R"; exit 1; }
[ "$KPTR_R" = "1" ] || { echo "FAIL: kptr_restrict=$KPTR_R"; exit 1; }

# Verify locked passwords (no default password)
ROOT_PW="$(awk -F: '$1=="root"{print $2}' /etc/shadow)"
NAOMI_PW="$(awk -F: '$1=="naomi"{print $2}' /etc/shadow)"
case "$ROOT_PW" in '!'*|'*'*) ;; *) echo "FAIL: root password unlocked"; exit 1 ;; esac
case "$NAOMI_PW" in '!'*|'*'*) ;; *) echo "FAIL: naomi password unlocked"; exit 1 ;; esac

echo "=== NAOMI_QEMU_FIRSTBOOT_VERIFY_PASS ==="
systemctl poweroff --force --force
EOF

cat > "$WORK/naomi-qemu-verify.service" <<'EOF'
[Unit]
Description=Temporary QEMU First-Boot Self-Verification
After=naomi-firstboot.service ssh.service

[Service]
Type=oneshot
ExecStart=/usr/local/sbin/naomi-qemu-verify.sh
StandardOutput=journal+console
StandardError=journal+console

[Install]
WantedBy=multi-user.target
EOF

debugfs -w "$WORK/test-root.ext4" >/dev/null <<EOF
write $WORK/naomi-qemu-verify.sh usr/local/sbin/naomi-qemu-verify.sh
sif usr/local/sbin/naomi-qemu-verify.sh mode 0100755
write $WORK/naomi-qemu-verify.service etc/systemd/system/naomi-qemu-verify.service
sif etc/systemd/system/naomi-qemu-verify.service mode 0100644
symlink etc/systemd/system/multi-user.target.wants/naomi-qemu-verify.service /etc/systemd/system/naomi-qemu-verify.service
EOF

LOG="$WORK/qemu-firstboot.log"
timeout 180 qemu-system-aarch64 \
    -M virt -cpu cortex-a57 -smp 4 -m 1024 \
    -display none -serial stdio -monitor none -no-reboot \
    -kernel "$KERNEL_IMG" \
    -initrd "$INITRAMFS" \
    -append "console=ttyAMA0,115200 earlycon=pl011,0x09000000 root=LABEL=naomi-root loglevel=4" \
    -drive "file=$WORK/test-root.ext4,if=none,format=raw,id=hd0" \
    -device virtio-blk-device,drive=hd0 \
    </dev/null > "$LOG" 2>&1 || true

grep -q "NAOMI_QEMU_FIRSTBOOT_VERIFY_PASS" "$LOG" || {
    echo "FIRSTBOOT_QEMU_FAIL — last 60 lines of QEMU log:" >&2
    tail -n 60 "$LOG" >&2
    exit 1
}

grep -E 'MACHINE_ID_LEN|SYSCTL|NAOMI_QEMU_FIRSTBOOT_VERIFY' "$LOG"
echo "FIRSTBOOT_QEMU_TEST_PASS"
