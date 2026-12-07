#!/usr/bin/env bash
# Naomi Linux Independent Fastboot Guard
# Enforces read-only fastboot invocation in --check/--dry-run modes and strict
# partition allowlisting in live flash modes. Never permits writes to sboot,
# PIT, EFS, sec_efs, modem, lk3rd, vbmeta, dtbo, or other protected partitions.
set -euo pipefail

MODE="read-only"
FASTBOOT_BIN="${NAOMI_FASTBOOT_BIN:-fastboot}"

usage() {
    cat <<'EOF' >&2
Usage: fastboot-guard.sh [--mode read-only|safe-flash] [--fastboot <bin>] -- <fastboot args...>
EOF
    exit 2
}

while [ "$#" -gt 0 ]; do
    case "$1" in
        --mode)
            shift
            [ "$#" -gt 0 ] || usage
            MODE="$1"
            ;;
        --fastboot)
            shift
            [ "$#" -gt 0 ] || usage
            FASTBOOT_BIN="$1"
            ;;
        --)
            shift
            break
            ;;
        --help|-h)
            usage
            ;;
        *)
            echo "[fastboot-guard] ERROR: Unknown option '$1' (missing '--'?)" >&2
            exit 2
            ;;
    esac
    shift
done

[ "$#" -gt 0 ] || { echo "[fastboot-guard] ERROR: No fastboot arguments provided" >&2; exit 2; }

case "$MODE" in
    read-only|safe-flash) ;;
    *) echo "[fastboot-guard] ERROR: Unsupported guard mode '$MODE'" >&2; exit 2 ;;
esac

ARGS=("$@")
IDX=0

# Allow optional leading -s <serial>
if [ "${ARGS[$IDX]:-}" = "-s" ]; then
    IDX=$((IDX + 1))
    SERIAL="${ARGS[$IDX]:-}"
    if [ -z "$SERIAL" ] || [[ "$SERIAL" == -* ]]; then
        echo "[fastboot-guard] BLOCKED: Invalid -s serial argument" >&2
        exit 1
    fi
    IDX=$((IDX + 1))
fi

SUBCMD="${ARGS[$IDX]:-}"
[ -n "$SUBCMD" ] || { echo "[fastboot-guard] BLOCKED: Missing fastboot subcommand" >&2; exit 1; }

# Reject any global write/slot/unlock flags anywhere in argument list
for a in "${ARGS[@]}"; do
    case "$a" in
        --set-active*|--slot*|--wipe*|-w|--disable-verity|--disable-verification|--force)
            echo "[fastboot-guard] BLOCKED: Forbidden fastboot flag '$a'" >&2
            exit 1
            ;;
    esac
done

case "$SUBCMD" in
    devices)
        [ "$((IDX + 1))" -eq "${#ARGS[@]}" ] || {
            echo "[fastboot-guard] BLOCKED: Unexpected extra arguments to 'devices'" >&2
            exit 1
        }
        ;;
    getvar)
        VAR_NAME="${ARGS[$((IDX + 1))]:-}"
        if [ -z "$VAR_NAME" ] || [ "$((IDX + 2))" -ne "${#ARGS[@]}" ]; then
            echo "[fastboot-guard] BLOCKED: Invalid 'getvar' arguments" >&2
            exit 1
        fi
        case "$VAR_NAME" in
            product|version-bootloader|serialno|max-download-size|partition-size:boot|partition-type:boot|unlocked|is-userspace|all)
                ;;
            *)
                echo "[fastboot-guard] BLOCKED: Disallowed getvar variable '$VAR_NAME'" >&2
                exit 1
                ;;
        esac
        ;;
    flash)
        if [ "$MODE" = "read-only" ]; then
            echo "[fastboot-guard] BLOCKED: 'flash' denied in read-only mode" >&2
            exit 1
        fi
        PART="${ARGS[$((IDX + 1))]:-}"
        IMG="${ARGS[$((IDX + 2))]:-}"
        if [ "$PART" != "boot" ] || [ -z "$IMG" ] || [ "$((IDX + 3))" -ne "${#ARGS[@]}" ]; then
            echo "[fastboot-guard] BLOCKED: Only 'flash boot <image>' is permitted (got partition='${PART}')" >&2
            exit 1
        fi
        [ -f "$IMG" ] && [ ! -L "$IMG" ] || {
            echo "[fastboot-guard] BLOCKED: Flash image must be a regular non-symlink file: '$IMG'" >&2
            exit 1
        }
        ;;
    boot)
        if [ "$MODE" = "read-only" ]; then
            echo "[fastboot-guard] BLOCKED: 'boot' denied in read-only mode" >&2
            exit 1
        fi
        IMG="${ARGS[$((IDX + 1))]:-}"
        if [ -z "$IMG" ] || [ "$((IDX + 2))" -ne "${#ARGS[@]}" ]; then
            echo "[fastboot-guard] BLOCKED: Only 'boot <image>' is permitted" >&2
            exit 1
        fi
        [ -f "$IMG" ] && [ ! -L "$IMG" ] || {
            echo "[fastboot-guard] BLOCKED: Boot image must be a regular non-symlink file: '$IMG'" >&2
            exit 1
        }
        ;;
    reboot)
        if [ "$MODE" = "read-only" ]; then
            echo "[fastboot-guard] BLOCKED: 'reboot' denied in read-only mode" >&2
            exit 1
        fi
        if [ "$((IDX + 1))" -ne "${#ARGS[@]}" ]; then
            echo "[fastboot-guard] BLOCKED: Only plain 'reboot' is permitted" >&2
            exit 1
        fi
        ;;
    *)
        echo "[fastboot-guard] BLOCKED: Disallowed fastboot subcommand '${SUBCMD}' in mode '${MODE}'" >&2
        exit 1
        ;;
esac

exec "$FASTBOOT_BIN" "${ARGS[@]}"
