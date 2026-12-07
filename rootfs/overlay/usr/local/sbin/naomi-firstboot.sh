#!/bin/sh
# Naomi Linux First-Boot Initialization
# Generates unique per-device SSH host keys and applies any staged user SSH public key.
set -eu

mkdir -p /var/lib/naomi /etc/ssh
chmod 0755 /var/lib/naomi

# 1. Generate unique per-device SSH host keys if missing
if [ ! -f /etc/ssh/ssh_host_ed25519_key ]; then
    ssh-keygen -q -t ed25519 -N "" -f /etc/ssh/ssh_host_ed25519_key
    chmod 0600 /etc/ssh/ssh_host_ed25519_key
    chmod 0644 /etc/ssh/ssh_host_ed25519_key.pub
fi

# 2. Apply staged SSH public key if provided by installer or user
if [ -f /etc/naomi-firstboot-pubkey ]; then
    TARGET_USER="naomi"
    if [ -r /etc/naomi-firstboot-user ]; then
        u="$(tr -d '\r\n' < /etc/naomi-firstboot-user)"
        case "$u" in
            ''|root|*[!a-z0-9_-]*) ;;
            *) TARGET_USER="$u" ;;
        esac
    fi
    /usr/local/sbin/naomi-enroll-key "$TARGET_USER" /etc/naomi-firstboot-pubkey
    rm -f /etc/naomi-firstboot-pubkey /etc/naomi-firstboot-user
fi

# 3. Apply sysctl hardening immediately
sysctl --system >/dev/null 2>&1 || true

# 4. Mark first boot complete
date -u +"%Y-%m-%dT%H:%M:%SZ" > /var/lib/naomi/firstboot-done
chmod 0644 /var/lib/naomi/firstboot-done
