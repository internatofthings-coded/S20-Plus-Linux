#!/usr/bin/env bash
# End-to-end QEMU ARM64 first-boot qualification of Naomi Linux rootfs + Boot-056 kernel + clean initramfs.
# Verifies:
#   - initramfs switch_root via LABEL=naomi-root
#   - systemd boot without ttyGS0 blocking (battery-only / no-UDC behavior)
#   - fresh 32-char /etc/machine-id & fresh 0600 Ed25519 SSH host key
#   - locked root/naomi passwords (zero default passwords)
#   - runtime sysctl hardening (sysrq=0, dmesg_restrict=1, kptr_restrict=1)
#   - active default-deny inbound nftables firewall ruleset (policy drop)
#   - adaptive MOTD, display-ctl, onboarding status, and ARM64 LD_PRELOAD uinput filter loadability
set -euo pipefail

if [ "$#" -ne 3 ]; then
    echo "Usage: $0 <kernel-Image> <initramfs.cpio> <rootfs.ext4>" >&2
    exit 2
fi

KERNEL_IMG="$1"
INITRAMFS="$2"
SRC_EXT4="$3"

WORK_BASE="$(dirname "$SRC_EXT4")"
WORK="$(mktemp -d "${WORK_BASE}/.naomi-firstboot-test.XXXXXXXXXX")"
trap 'rm -rf "$WORK"' EXIT

cp --reflink=auto "$SRC_EXT4" "$WORK/test-root.ext4"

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

# Verify default-deny inbound nftables firewall is loaded and active in kernel
NFT_OUT="$(nft list ruleset)"
echo "$NFT_OUT" | grep -q 'table inet naomi_filter' || { echo "FAIL: naomi_filter nftables table missing"; exit 1; }
echo "$NFT_OUT" | grep -q 'policy drop;' || { echo "FAIL: nftables input policy drop missing"; exit 1; }
echo "NFTABLES_ACTIVE: table inet naomi_filter (policy drop)"

# Verify non-blocking ttyGS0 supervisor parked cleanly without blocking boot
TTYGS0_ST="$(/usr/local/sbin/naomi-ttygs0-getty.py --once | tail -n 1)"
echo "TTYGS0_ONCE_STATE=$TTYGS0_ST"
case "$TTYGS0_ST" in parked:*) ;; *) echo "FAIL: unexpected ttyGS0 state $TTYGS0_ST"; exit 1 ;; esac

# Verify ARM64 LD_PRELOAD uinput filter loads cleanly into glibc dynamic linker
LD_PRELOAD=/usr/local/lib/naomi/libnaomi_uinput_filter.so /bin/true
echo "UINPUT_FILTER_LD_PRELOAD: OK"

# Verify adaptive MOTD, display-ctl, and onboarding status run cleanly
/usr/local/bin/naomi-motd --mono --width 78
/usr/local/bin/naomi-motd --mono --width 38 >/dev/null
/usr/local/sbin/naomi-display-ctl --status
/usr/local/sbin/naomi-setup --status

# Verify kernel module matching (modinfo boros_oled)
KVER="$(uname -r)"
MOD_VERMAGIC="$(modinfo -F vermagic boros_oled)"
echo "KERNEL_RELEASE=$KVER BOROS_OLED_VERMAGIC=$MOD_VERMAGIC"
echo "$MOD_VERMAGIC" | grep -q "$KVER" || { echo "FAIL: boros_oled vermagic mismatch"; exit 1; }

echo "=== NAOMI_QEMU_FIRSTBOOT_VERIFY_PASS ==="
systemctl poweroff --force --force
EOF

cat > "$WORK/naomi-qemu-verify.service" <<'EOF'
[Unit]
Description=Temporary QEMU First-Boot Self-Verification
After=naomi-firstboot.service ssh.service nftables.service naomi-ttygs0.service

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
    echo "FIRSTBOOT_QEMU_FAIL — last 80 lines of QEMU log:" >&2
    tail -n 80 "$LOG" >&2
    exit 1
}

grep -E 'MACHINE_ID_LEN|SYSCTL|NFTABLES_ACTIVE|TTYGS0_ONCE_STATE|UINPUT_FILTER_LD_PRELOAD|KERNEL_RELEASE|NAOMI_QEMU_FIRSTBOOT_VERIFY' "$LOG"
echo "FIRSTBOOT_QEMU_TEST_PASS"
