#!/bin/sh
# Naomi Linux USB Composite Gadget Setup (ECM Ethernet usb0 + ACM Serial ttyGS0)
# Safe on battery-only boot and non-gadget environments (e.g., QEMU); never blocks boot.
set -eu

GADGET_ROOT="/sys/kernel/config/usb_gadget"
GADGET_DIR="${GADGET_ROOT}/naomi"
MACHINE_ID_FILE="/etc/machine-id"

log() {
    printf 'naomi-usb-gadget: %s\n' "$*"
}

derive_mac() {
    # Derive deterministic locally-administered unicast MAC (02:xx:xx:xx:xx:xx)
    # from this device's unique /etc/machine-id + salt (never ships a shared personal MAC).
    salt="$1"
    seed="naomi-default-seed"
    if [ -r "$MACHINE_ID_FILE" ]; then
        mid="$(tr -d '\r\n' < "$MACHINE_ID_FILE")"
        if [ -n "$mid" ]; then
            seed="$mid"
        fi
    fi
    hex="$(printf '%s:%s' "$seed" "$salt" | sha256sum | cut -c1-10)"
    b1="$(printf '%s' "$hex" | cut -c1-2)"
    b2="$(printf '%s' "$hex" | cut -c3-4)"
    b3="$(printf '%s' "$hex" | cut -c5-6)"
    b4="$(printf '%s' "$hex" | cut -c7-8)"
    b5="$(printf '%s' "$hex" | cut -c9-10)"
    printf '02:%s:%s:%s:%s:%s' "$b1" "$b2" "$b3" "$b4" "$b5"
}

find_udc() {
    for u in /sys/class/udc/*; do
        [ -e "$u" ] || continue
        basename "$u"
        return 0
    done
    return 1
}

start_gadget() {
    modprobe libcomposite 2>/dev/null || true
    modprobe usb_f_ecm 2>/dev/null || true
    modprobe usb_f_acm 2>/dev/null || true

    if [ ! -d "$GADGET_ROOT" ]; then
        mount -t configfs none /sys/kernel/config 2>/dev/null || true
    fi
    if [ ! -d "$GADGET_ROOT" ]; then
        log "configfs usb_gadget unavailable; skipping gadget setup"
        return 0
    fi

    UDC="$(find_udc || true)"
    if [ -z "$UDC" ]; then
        log "no UDC controller present; skipping gadget setup"
        return 0
    fi

    if [ -f "${GADGET_DIR}/UDC" ] && [ "$(cat "${GADGET_DIR}/UDC" 2>/dev/null || true)" = "$UDC" ]; then
        log "composite gadget already bound to ${UDC}"
        return 0
    fi

    mkdir -p "$GADGET_DIR"
    printf '0x1d6b\n' > "${GADGET_DIR}/idVendor"
    printf '0x0104\n' > "${GADGET_DIR}/idProduct"
    printf '0x0100\n' > "${GADGET_DIR}/bcdDevice"
    printf '0x0200\n' > "${GADGET_DIR}/bcdUSB"
    printf '0xEF\n'   > "${GADGET_DIR}/bDeviceClass"
    printf '0x02\n'   > "${GADGET_DIR}/bDeviceSubClass"
    printf '0x01\n'   > "${GADGET_DIR}/bDeviceProtocol"

    mkdir -p "${GADGET_DIR}/strings/0x409"
    serial="naomi-sm-g985f"
    if [ -r "$MACHINE_ID_FILE" ]; then
        mid="$(cut -c1-12 < "$MACHINE_ID_FILE" | tr -d '\r\n')"
        [ -n "$mid" ] && serial="naomi-${mid}"
    fi
    printf '%s\n' "$serial"              > "${GADGET_DIR}/strings/0x409/serialnumber"
    printf 'Naomi Linux\n'               > "${GADGET_DIR}/strings/0x409/manufacturer"
    printf 'Naomi Linux (SM-G985F)\n'    > "${GADGET_DIR}/strings/0x409/product"

    mkdir -p "${GADGET_DIR}/configs/c.1/strings/0x409"
    printf 'ECM Ethernet + ACM Serial\n' > "${GADGET_DIR}/configs/c.1/strings/0x409/configuration"
    printf '250\n'                        > "${GADGET_DIR}/configs/c.1/MaxPower"

    # Function 1: CDC ECM USB Ethernet (usb0)
    mkdir -p "${GADGET_DIR}/functions/ecm.usb0"
    derive_mac "host" > "${GADGET_DIR}/functions/ecm.usb0/host_addr"
    derive_mac "dev"  > "${GADGET_DIR}/functions/ecm.usb0/dev_addr"
    [ -L "${GADGET_DIR}/configs/c.1/ecm.usb0" ] || ln -s "${GADGET_DIR}/functions/ecm.usb0" "${GADGET_DIR}/configs/c.1/ecm.usb0"

    # Function 2: CDC ACM USB Serial (ttyGS0)
    mkdir -p "${GADGET_DIR}/functions/acm.GS0"
    [ -L "${GADGET_DIR}/configs/c.1/acm.GS0" ] || ln -s "${GADGET_DIR}/functions/acm.GS0" "${GADGET_DIR}/configs/c.1/acm.GS0"

    printf '%s\n' "$UDC" > "${GADGET_DIR}/UDC"
    log "bound composite gadget (ecm.usb0 + acm.GS0) to UDC=${UDC}"
}

stop_gadget() {
    if [ -f "${GADGET_DIR}/UDC" ]; then
        printf '\n' > "${GADGET_DIR}/UDC" 2>/dev/null || true
    fi
    log "unbound composite gadget"
}

case "${1:-start}" in
    start) start_gadget ;;
    stop)  stop_gadget ;;
    status)
        if [ -f "${GADGET_DIR}/UDC" ]; then
            printf 'UDC=%s\n' "$(cat "${GADGET_DIR}/UDC" 2>/dev/null || true)"
        else
            printf 'UDC=unconfigured\n'
        fi
        ;;
    *)
        echo "Usage: $0 {start|stop|status}" >&2
        exit 2
        ;;
esac
