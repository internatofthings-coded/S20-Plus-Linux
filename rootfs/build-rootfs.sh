#!/usr/bin/env bash
# Reproducible, unprivileged ARM64 Debian 13 (trixie) rootfs builder for Naomi Linux.
# Uses verified official Debian 13 .deb packages + qemu-system-aarch64 (zero host root/sudo required).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

KERNEL_IMAGE="${NAOMI_KERNEL_IMAGE:?Set NAOMI_KERNEL_IMAGE to ARM64 kernel Image}"
MODULES_TAR="${NAOMI_MODULES_TAR:?Set NAOMI_MODULES_TAR to compiled modules .tar.gz}"
KREL="${NAOMI_KERNEL_RELEASE:?Set NAOMI_KERNEL_RELEASE (e.g. 6.12.119-naomi056-public)}"
DEBIAN_POOL="${NAOMI_DEBIAN_POOL:?Set NAOMI_DEBIAN_POOL to directory of verified Debian 13 base .debs}"
WIFI_POOL="${NAOMI_WIFI_POOL:-$DEBIAN_POOL}"
BOOTSTRAP_TAR="${NAOMI_BOOTSTRAP_TAR:?Set NAOMI_BOOTSTRAP_TAR to verified Debian 13 stage-1 bootstrap.tar}"
UINPUT_FILTER_SO="${NAOMI_UINPUT_FILTER_SO:-}"
OUT_DIR="${NAOMI_OUT_DIR:-$REPO_ROOT/build/rootfs}"

mkdir -p "$OUT_DIR"
WORK="$(mktemp -d "${OUT_DIR}/.naomi-rootfs-build.XXXXXXXXXX")"
trap 'rm -rf "$WORK"' EXIT

mkdir -p "$WORK"/{stage/debs,stage/overlay}

echo "[rootfs] [1/6] Verifying allowlisted Debian 13 .deb package SHA-256 checksums..."
(cd "$DEBIAN_POOL" && sha256sum -c "$REPO_ROOT/rootfs/packages/debian-trixie-base.sha256" --quiet)
echo "[rootfs] Base Debian 13 package pool verified (100% SHA-256 match)."

# Copy ONLY allowlisted packages from the verified manifest (flat into stage/debs)
while read -r _hash fname; do
    [ -n "$fname" ] || continue
    cp -f "$DEBIAN_POOL/$fname" "$WORK/stage/debs/$(basename "$fname")"
done < "$REPO_ROOT/rootfs/packages/debian-trixie-base.sha256"

if [ -n "$WIFI_POOL" ] && [ -d "$WIFI_POOL" ]; then
    (cd "$WIFI_POOL" && sha256sum -c "$REPO_ROOT/rootfs/packages/debian-trixie-wifi.sha256" --quiet)
    while read -r _hash fname; do
        [ -n "$fname" ] || continue
        cp -f "$WIFI_POOL/$fname" "$WORK/stage/debs/$(basename "$fname")"
    done < "$REPO_ROOT/rootfs/packages/debian-trixie-wifi.sha256"
    echo "[rootfs] Wi-Fi Debian 13 package pool verified and staged."
fi

cp -f "$BOOTSTRAP_TAR" "$WORK/stage/bootstrap-stage1.tar"
cp -f "$MODULES_TAR" "$WORK/stage/modules.tar.gz"
cp -a "$REPO_ROOT/rootfs/overlay/." "$WORK/stage/overlay/"
find "$WORK/stage/overlay" \( -type d -name '__pycache__' -o -type f -name '*.pyc' \) -exec rm -rf {} +

if [ -n "$UINPUT_FILTER_SO" ] && [ -f "$UINPUT_FILTER_SO" ]; then
    mkdir -p "$WORK/stage/overlay/usr/local/lib/naomi"
    cp -f "$UINPUT_FILTER_SO" "$WORK/stage/overlay/usr/local/lib/naomi/libnaomi_uinput_filter.so"
    echo "[rootfs] Staged ARM64 N-005 uinput compatibility shim: libnaomi_uinput_filter.so"
fi

echo "[rootfs] [2/6] Building clean QEMU builder initramfs from Debian 13 packages..."
cat > "$WORK/qemu-builder-init" <<'INITEOF'
#!/bin/sh
set -eu
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t devtmpfs devtmpfs /dev
echo "=== NAOMI LINUX QEMU ARM64 ROOTFS BUILDER ==="
mount -t ext4 -o rw /dev/vda /mnt/root
mount -t ext4 -o ro /dev/vdb /mnt/stage
mount -t ext4 -o rw /dev/vdc /mnt/out
exec /bin/sh /mnt/stage/vm-build.sh
INITEOF
chmod 0755 "$WORK/qemu-builder-init"

python3 "$REPO_ROOT/device/sm-g985f/initramfs/build-initramfs.py" \
    --debian-pool "$DEBIAN_POOL" \
    --init-script "$WORK/qemu-builder-init" \
    --output "$WORK/builder-initrd.cpio" \
    --for-qemu-builder

cat > "$WORK/stage/vm-build.sh" <<VMEOF
#!/bin/sh
set -eu
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
export DEBIAN_FRONTEND=noninteractive
export LC_ALL=C
KREL="${KREL}"

fail_out() {
    echo "=== NAOMI_ROOTFS_BUILD_STATUS: FAIL ==="
    sync
    /usr/sbin/poweroff
}
trap fail_out EXIT

echo "[vm] [1/6] Unpacking Debian 13 stage-1 bootstrap..."
/usr/bin/tar --numeric-owner -xpf /mnt/stage/bootstrap-stage1.tar -C /mnt/root
mkdir -p /mnt/root/var/lib/dpkg/info /mnt/root/var/lib/dpkg/updates /mnt/root/var/lib/dpkg/triggers /mnt/root/var/lib/dpkg/alternatives /mnt/root/var/cache/apt/archives /mnt/root/var/lib/apt/lists /mnt/root/stage-debs
touch /mnt/root/var/lib/dpkg/status /mnt/root/var/lib/dpkg/available
chmod 0755 /mnt/root /mnt/root/usr /mnt/root/usr/bin /mnt/root/usr/sbin /mnt/root/usr/lib /mnt/root/etc /mnt/root/var /mnt/root/run
chmod 1777 /mnt/root/tmp

cp -f /mnt/stage/debs/*.deb /mnt/root/stage-debs/

cat > /mnt/root/usr/sbin/policy-rc.d <<'PCEOF'
#!/bin/sh
exit 101
PCEOF
chmod 0755 /mnt/root/usr/sbin/policy-rc.d

mkdir -p /mnt/root/proc /mnt/root/sys /mnt/root/dev /mnt/root/dev/pts /mnt/root/run
mount -t proc proc /mnt/root/proc
mount -t sysfs sysfs /mnt/root/sys
mount -t devtmpfs devtmpfs /mnt/root/dev
mkdir -p /mnt/root/dev/pts
mount -t devpts devpts /mnt/root/dev/pts

echo "[vm] [2/6] Running native ARM64 dpkg --unpack and --configure -a..."
chroot /mnt/root /bin/sh -eu -c '
    export PATH=/usr/sbin:/usr/bin:/sbin:/bin DEBIAN_FRONTEND=noninteractive LC_ALL=C
    dpkg --force-unsafe-io --force-depends --unpack /stage-debs/*.deb
    dpkg --force-unsafe-io --configure -a
'

AUDIT_OUT="\$(chroot /mnt/root dpkg --audit || true)"
if [ -n "\$AUDIT_OUT" ]; then
    echo "dpkg --audit failed: \$AUDIT_OUT"
    exit 1
fi
chroot /mnt/root dpkg-query -W -f='\${Package}\t\${Version}\t\${Architecture}\t\${Status}\n' > /mnt/out/installed-packages.tsv
echo "[vm] dpkg --audit CLEAN; installed \$(wc -l < /mnt/out/installed-packages.tsv) packages."

rm -rf /mnt/root/stage-debs /mnt/root/usr/sbin/policy-rc.d /mnt/root/etc/apt/sources.list

echo "[vm] [3/6] Installing vermagic-matched kernel modules for \$KREL..."
mkdir -p "/mnt/root/lib/modules/\$KREL"
/usr/bin/tar --numeric-owner -xzf /mnt/stage/modules.tar.gz -C "/mnt/root/lib/modules/\$KREL"
chroot /mnt/root depmod -a "\$KREL"

echo "[vm] [4/6] Applying clean public Naomi Linux overlay, security & usability configs..."
cp -r --no-preserve=ownership,mode /mnt/stage/overlay/. /mnt/root/
chown -R 0:0 \
    /mnt/root/etc/hostname /mnt/root/etc/hosts /mnt/root/etc/apt/sources.list.d \
    /mnt/root/etc/naomi /mnt/root/etc/profile.d \
    /mnt/root/etc/ssh/sshd_config.d /mnt/root/etc/sysctl.d /mnt/root/etc/nftables.conf \
    /mnt/root/etc/systemd/journald.conf.d /mnt/root/etc/systemd/network \
    /mnt/root/etc/systemd/logind.conf.d /mnt/root/etc/udev/rules.d \
    /mnt/root/etc/systemd/system/nftables.service.d \
    /mnt/root/etc/systemd/system/naomi-*.service /mnt/root/etc/systemd/system/naomi-*.timer \
    /mnt/root/usr/local/bin/naomi-* /mnt/root/usr/local/sbin/naomi-*
if [ -d /mnt/root/usr/local/lib/naomi ]; then
    chown -R 0:0 /mnt/root/usr/local/lib/naomi
    chmod 0755 /mnt/root/usr/local/lib/naomi
    chmod 0755 /mnt/root/usr/local/lib/naomi/*.so 2>/dev/null || true
fi

chmod 0644 \
    /mnt/root/etc/hostname /mnt/root/etc/hosts /mnt/root/etc/apt/sources.list.d/debian.sources \
    /mnt/root/etc/naomi/display.conf \
    /mnt/root/etc/profile.d/20-naomi-tty-layout.sh \
    /mnt/root/etc/profile.d/99-naomi-motd.sh \
    /mnt/root/etc/ssh/sshd_config.d/90-naomi-hardening.conf \
    /mnt/root/etc/sysctl.d/90-naomi-security.conf \
    /mnt/root/etc/systemd/journald.conf.d/10-naomi-bounded.conf \
    /mnt/root/etc/systemd/network/10-usb0-recovery.network \
    /mnt/root/etc/systemd/logind.conf.d/10-naomi-powerkey.conf \
    /mnt/root/etc/udev/rules.d/99-naomi-uinput.rules \
    /mnt/root/etc/systemd/system/nftables.service.d/10-before-network.conf \
    /mnt/root/etc/systemd/system/naomi-*.service /mnt/root/etc/systemd/system/naomi-*.timer
chmod 0600 /mnt/root/etc/nftables.conf
chmod 0755 /mnt/root/usr/local/bin/naomi-* /mnt/root/usr/local/sbin/naomi-*

cat > /mnt/root/etc/fstab <<'FSTABEOF'
# Naomi Linux Public Edition fstab
LABEL=naomi-root  /     ext4   defaults,noatime,errors=remount-ro  0  1
tmpfs             /tmp  tmpfs  defaults,nosuid,nodev,mode=1777     0  0
FSTABEOF
chmod 0644 /mnt/root/etc/fstab

# Create non-root user 'naomi' with LOCKED password (zero default passwords; SSH key-only)
if ! chroot /mnt/root id naomi >/dev/null 2>&1; then
    chroot /mnt/root useradd -m -u 1000 -U -s /bin/bash -G sudo,adm,systemd-journal naomi
fi
chroot /mnt/root passwd -l root
chroot /mnt/root passwd -l naomi
mkdir -p /mnt/root/home/naomi/.ssh
chown 1000:1000 /mnt/root/home/naomi /mnt/root/home/naomi/.ssh
chmod 0750 /mnt/root/home/naomi
chmod 0700 /mnt/root/home/naomi/.ssh

# Create dedicated unprivileged buffyboard system user & group for /dev/uinput isolation
chroot /mnt/root groupadd -r buffyboard 2>/dev/null || true
if ! chroot /mnt/root id buffyboard >/dev/null 2>&1; then
    chroot /mnt/root useradd -r -g buffyboard -G video -s /usr/sbin/nologin -d /nonexistent buffyboard
fi

# Remove any build-time SSH host keys & empty /etc/machine-id for per-device first-boot generation
rm -f /mnt/root/etc/ssh/ssh_host_*_key /mnt/root/etc/ssh/ssh_host_*_key.pub
: > /mnt/root/etc/machine-id
chmod 0444 /mnt/root/etc/machine-id

mkdir -p /mnt/root/var/log/journal
chroot /mnt/root systemd-tmpfiles --create /usr/lib/tmpfiles.d/systemd.conf 2>/dev/null || true

# Enable required security & hardware services (default-deny nftables BEFORE networking)
chroot /mnt/root systemctl set-default multi-user.target
chroot /mnt/root systemctl enable nftables.service
chroot /mnt/root systemctl enable systemd-networkd.service
chroot /mnt/root systemctl enable systemd-timesyncd.service
chroot /mnt/root systemctl enable ssh.service
chroot /mnt/root systemctl enable naomi-firstboot.service
chroot /mnt/root systemctl enable naomi-usb-gadget.service
chroot /mnt/root systemctl enable naomi-ttygs0.service
chroot /mnt/root systemctl enable naomi-display.service
chroot /mnt/root systemctl enable naomi-onboarding.service
chroot /mnt/root systemctl enable naomi-oled.service
chroot /mnt/root systemctl enable naomi-powerkeyd.service
chroot /mnt/root systemctl enable naomi-buffyboard.service
chroot /mnt/root systemctl enable naomi-health.timer
# Mask stock serial-getty@ttyGS0 so battery-only boot can NEVER block waiting for USB host
chroot /mnt/root systemctl mask serial-getty@ttyGS0.service 2>/dev/null || true
chroot /mnt/root systemctl disable systemd-networkd-wait-online.service 2>/dev/null || true
chroot /mnt/root systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target 2>/dev/null || true

cat > /mnt/root/etc/naomi-rootfs-ready <<MARKEOF
NAOMI_EDITION=public
NAOMI_DEBIAN_SUITE=trixie
NAOMI_ARCH=arm64
NAOMI_KERNEL_RELEASE=\${KREL}
MARKEOF
chmod 0644 /mnt/root/etc/naomi-rootfs-ready

echo "[vm] [5/6] Validating sshd, nftables ruleset, and adaptive MOTD inside ARM64 chroot..."
chroot /mnt/root sh -eu -c '
    ssh-keygen -q -t ed25519 -N "" -f /tmp/test_host_key
    sshd -t -o HostKey=/tmp/test_host_key
    rm -f /tmp/test_host_key /tmp/test_host_key.pub
    nft -c -f /etc/nftables.conf
    /usr/local/bin/naomi-motd --mono --width 42 >/dev/null
    /usr/local/sbin/naomi-display-ctl --status >/dev/null
'
echo "[vm] sshd -t, nft -c, naomi-motd, and naomi-display-ctl PASS."

echo "[vm] [6/6] Exporting reproducible compressed rootfs tarball..."
umount /mnt/root/dev/pts /mnt/root/dev /mnt/root/sys /mnt/root/proc
mkdir -p /mnt/root/mnt-out-export
mount --bind /mnt/out /mnt/root/mnt-out-export
chroot /mnt/root /bin/sh -eu -c '
    tar --sort=name --numeric-owner --xattrs --acls --one-file-system \
        --exclude=./mnt-out-export --exclude=./lost+found --exclude=./proc/* --exclude=./sys/* --exclude=./dev/* --exclude=./run/* --exclude=./tmp/* \
        -C / -cf - . | zstd -T0 -6 -o /mnt-out-export/naomi-linux-debian13-arm64-rootfs.tar.zst
'
umount /mnt/root/mnt-out-export
rmdir /mnt/root/mnt-out-export

sync
umount /mnt/root
umount /mnt/out
trap - EXIT
echo "=== NAOMI_ROOTFS_BUILD_STATUS: PASS ==="
sync
/usr/sbin/poweroff
VMEOF
chmod 0755 "$WORK/stage/vm-build.sh"

echo "[rootfs] [3/6] Creating sparse ext4 build images (target 1792M, stage 512M, export 512M)..."
ROOTFS_EXT4="$OUT_DIR/naomi-linux-debian13-arm64.ext4"
rm -f "$ROOTFS_EXT4"
truncate -s 1792M "$ROOTFS_EXT4"
mke2fs -q -t ext4 -L naomi-root -m 1 "$ROOTFS_EXT4"

truncate -s 512M "$WORK/stage.ext4"
mke2fs -q -t ext4 -L naomi-stage -d "$WORK/stage" "$WORK/stage.ext4"

truncate -s 512M "$WORK/out.ext4"
mke2fs -q -t ext4 -L naomi-out "$WORK/out.ext4"

echo "[rootfs] [4/6] Running native ARM64 Debian 13 build in qemu-system-aarch64..."
BUILD_LOG="$OUT_DIR/rootfs-build-qemu.log"
timeout 900 qemu-system-aarch64 \
    -M virt -cpu cortex-a57 -smp 4 -m 1536 \
    -display none -serial stdio -monitor none -no-reboot \
    -kernel "$KERNEL_IMAGE" \
    -initrd "$WORK/builder-initrd.cpio" \
    -append "console=ttyAMA0,115200 earlycon=pl011,0x09000000 loglevel=4 rdinit=/init panic=1" \
    -drive "file=$WORK/out.ext4,if=none,format=raw,id=hd0" \
    -device virtio-blk-device,drive=hd0 \
    -drive "file=$WORK/stage.ext4,if=none,format=raw,id=hd1,readonly=on" \
    -device virtio-blk-device,drive=hd1 \
    -drive "file=$ROOTFS_EXT4,if=none,format=raw,id=hd2" \
    -device virtio-blk-device,drive=hd2 \
    </dev/null > "$BUILD_LOG" 2>&1

grep -q "NAOMI_ROOTFS_BUILD_STATUS: PASS" "$BUILD_LOG" || { tail -n 60 "$BUILD_LOG" >&2; exit 1; }

echo "[rootfs] [5/6] Extracting tarball and package manifest from export disk..."
debugfs -R "dump naomi-linux-debian13-arm64-rootfs.tar.zst $OUT_DIR/naomi-linux-debian13-arm64-rootfs.tar.zst" "$WORK/out.ext4" >/dev/null
debugfs -R "dump installed-packages.tsv $OUT_DIR/installed-packages.tsv" "$WORK/out.ext4" >/dev/null

echo "[rootfs] [6/6] Running e2fsck on generated ext4 image..."
e2fsck -f -n "$ROOTFS_EXT4"
ls -lh "$ROOTFS_EXT4" "$OUT_DIR/naomi-linux-debian13-arm64-rootfs.tar.zst" "$OUT_DIR/installed-packages.tsv"
echo "ROOTFS_BUILD_OK"
