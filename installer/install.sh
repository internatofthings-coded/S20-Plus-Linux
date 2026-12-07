#!/usr/bin/env bash
# NAOMI (S20-Plus-Linux) Automated Installer & Disaster Recovery
# Target: Samsung Galaxy S20+ SM-G985F (Exynos 990 / y2s) in LK3rd fastboot mode
# License: MIT (see LICENSE and THIRD-PARTY-NOTICES.md). NO WARRANTY.
set -euo pipefail

INSTALLER_VERSION="0.4.0"
NAOMI_VERSION="${NAOMI_VERSION:-v0.1.0-public}"
NAOMI_REPO="${NAOMI_REPO:-internatofthings-coded/S20-Plus-Linux}"
NAOMI_RELEASE_URL="${NAOMI_RELEASE_URL:-https://github.com/${NAOMI_REPO}/releases/download/${NAOMI_VERSION}}"
NAOMI_RELEASE_DIR="${NAOMI_RELEASE_DIR:-}"
NAOMI_WORK_DIR_BASE="${NAOMI_WORK_DIR:-}"
NAOMI_WORK_DIR=""
NAOMI_MIN_FREE_MB="${NAOMI_MIN_FREE_MB:-1024}"

# Pinned Naomi Linux Public Edition release signing trust root (Ed25519 SPKI SHA-256 + PEM).
# Production builds MUST enroll the dedicated offline public-edition release public key
# and its exact DER-SPKI SHA-256 fingerprint before distribution.
# Default fails closed until enrolled; ambient user GPG keyrings are never consulted.
NAOMI_PINNED_RELEASE_PUBKEY_SHA256="UNCONFIGURED_ENROLL_PRODUCTION_RELEASE_KEY"
NAOMI_PINNED_RELEASE_PUBKEY_PEM=""

# Immutable separation of synthetic qualification from production signing.
# Production install.sh ALWAYS enforces release_channel="production" and ignores
# environment overrides. Only isolated synthetic test copies toggle this literal.
NAOMI_ALLOW_SYNTHETIC_QUALIFICATION=0

# Tool overrides (also used for offline simulation and fault-injection testing)
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FASTBOOT="${NAOMI_FASTBOOT_BIN:-fastboot}"
FASTBOOT_GUARD="${NAOMI_FASTBOOT_GUARD_BIN:-${SCRIPT_DIR}/fastboot-guard.sh}"
CURL="${NAOMI_CURL_BIN:-curl}"
SSH="${NAOMI_SSH_BIN:-ssh}"
SCP="${NAOMI_SCP_BIN:-scp}"
OPENSSL="${NAOMI_OPENSSL_BIN:-openssl}"
SYSFS_ROOT="${NAOMI_SYSFS_ROOT:-/sys}"

# Verified SM-G985F (y2s) UFS geometry & PARTUUID constants
EXPECTED_MODEL_REGEX='^(y2s|SM-G985F|exynos990)$'
EXPECTED_USERDATA_PARTUUID="52444e41-494f-2044-7573-657264617461"
EXPECTED_BLOCK_SIZE=4096
EXPECTED_DISK_SECTORS=249872384
EXPECTED_USERDATA_START=22802432
EXPECTED_USERDATA_SIZE=227057664
RECOVERY_DEV_IP="172.16.42.1"

MODE=""
DRY_RUN=0
REQUIRE_SIG=1
TARGET_USER="${NAOMI_TARGET_USER:-naomi}"
TARGET_SSH_PUBKEY="${NAOMI_SSH_PUBKEY:-}"
RECOVERY_IDENTITY="${NAOMI_RECOVERY_IDENTITY:-}"
MANIFEST_BOOT_IMG=""
MANIFEST_ROLLBACK_IMG=""
MANIFEST_RECOVERY_IMG=""
MANIFEST_ROOTFS_ARCHIVE=""
MANIFEST_COMPONENTS_ARCHIVE=""
MANIFEST_KERNEL_RELEASE=""
MANIFEST_RECOVERY_HOST_PUBKEY=""
MANIFEST_RECOVERY_ATTEST_PEM=""
MANIFEST_ROOTFS_SHA256=""
MANIFEST_COMPONENTS_SHA256=""
MANIFEST_RELEASE_CHANNEL=""

log()  { printf '[naomi] %s\n' "$*"; }
warn() { printf '[naomi] WARNING: %s\n' "$*" >&2; }
die()  {
    printf '[naomi] ERROR: %s\n' "$*" >&2
    printf '[naomi] RECOVERY: No protected bootloader/EFS partitions are modified by this installer. See docs/RECOVERY.md if device repair is needed.\n' >&2
    exit 1
}

run_fastboot_ro() {
    if [ -x "$FASTBOOT_GUARD" ]; then
        "$FASTBOOT_GUARD" --mode read-only --fastboot "$FASTBOOT" -- "$@"
    else
        # Built-in fallback read-only guard when standalone script is absent
        local args=("$@") idx=0 subcmd
        [ "${args[0]:-}" = "-s" ] && idx=2
        subcmd="${args[$idx]:-}"
        case "$subcmd" in
            devices|getvar) "$FASTBOOT" "$@" ;;
            *) die "Read-only fastboot guard blocked subcommand '${subcmd}'" ;;
        esac
    fi
}

run_fastboot_safe_write() {
    [ "$DRY_RUN" -eq 0 ] || die "Internal safety violation: write fastboot called during --dry-run"
    if [ -x "$FASTBOOT_GUARD" ]; then
        "$FASTBOOT_GUARD" --mode safe-flash --fastboot "$FASTBOOT" -- "$@"
    else
        local args=("$@") idx=0 subcmd part
        [ "${args[0]:-}" = "-s" ] && idx=2
        subcmd="${args[$idx]:-}"
        case "$subcmd" in
            flash)
                part="${args[$((idx + 1))]:-}"
                [ "$part" = "boot" ] || die "Fastboot guard blocked write to non-boot partition '${part}'"
                "$FASTBOOT" "$@"
                ;;
            boot|reboot) "$FASTBOOT" "$@" ;;
            *) die "Fastboot guard blocked disallowed subcommand '${subcmd}'" ;;
        esac
    fi
}

usage() {
    cat <<EOF
NAOMI Automated Installer & Disaster Recovery (${NAOMI_VERSION})
Target: Samsung Galaxy S20+ SM-G985F (Exynos 990 / y2s)

Usage:
  install.sh [MODE] [OPTIONS]

Modes (choose one):
  --help           Show this help and exit
  --check          Verify host OS, dependencies, storage, and connected LK3rd device (read-only)
  --install        Fresh installation (Boot-056 + USB recovery + Debian 13 ARM64 + Naomi Linux)
  --repair-boot    Reflash boot partition only without touching Debian rootfs or user data
  --reinstall      Clean reinstall of Debian 13 + Naomi Linux on verified userdata partition
  --rollback       Flash manifest-approved fallback boot image (with compatibility checks)

Options:
  --dry-run                Show full plan and run non-destructive checks only
  --version <tag>          Pin release version (default: ${NAOMI_VERSION})
  --release-dir <dir>      Use local release artifact directory (offline/airgapped)
  --release-url <url>      Override release base URL
  --require-signature      Mandatory by default (kept for compatibility; unsigned installs are rejected)
  --user <name>            Non-root Linux user to create on device (default: naomi)
  --ssh-pubkey <file>      SSH public key file to validate and enroll for the created user
  --recovery-identity <f>  SSH client private key (0600) for authenticated recovery provisioning

Safe inspect-before-run:
  curl -fsSL https://raw.githubusercontent.com/${NAOMI_REPO}/main/install.sh -o install.sh
  less install.sh
  bash install.sh --check
EOF
}

parse_args() {
    while [ "$#" -gt 0 ]; do
        case "$1" in
            --help|-h)        usage; exit 0 ;;
            --check)          MODE="check" ;;
            --install)        MODE="install" ;;
            --repair-boot)    MODE="repair-boot" ;;
            --reinstall)      MODE="reinstall" ;;
            --rollback)       MODE="rollback" ;;
            --dry-run)        DRY_RUN=1 ;;
            --require-signature) REQUIRE_SIG=1 ;;
            --version)        shift; [ "$#" -gt 0 ] || die "--version requires a value"; NAOMI_VERSION="$1"; [ -n "${NAOMI_RELEASE_URL_EXPLICIT:-}" ] || NAOMI_RELEASE_URL="https://github.com/${NAOMI_REPO}/releases/download/${NAOMI_VERSION}" ;;
            --release-dir)    shift; [ "$#" -gt 0 ] || die "--release-dir requires a value"; NAOMI_RELEASE_DIR="$1" ;;
            --release-url)    shift; [ "$#" -gt 0 ] || die "--release-url requires a value"; NAOMI_RELEASE_URL="$1"; NAOMI_RELEASE_URL_EXPLICIT=1 ;;
            --user)              shift; [ "$#" -gt 0 ] || die "--user requires a value"; TARGET_USER="$1" ;;
            --ssh-pubkey)        shift; [ "$#" -gt 0 ] || die "--ssh-pubkey requires a value"; TARGET_SSH_PUBKEY="$1" ;;
            --recovery-identity) shift; [ "$#" -gt 0 ] || die "--recovery-identity requires a value"; RECOVERY_IDENTITY="$1" ;;
            *)                die "Unknown argument: $1 (try --help)" ;;
        esac
        shift
    done
    [ -n "$MODE" ] || { [ "$DRY_RUN" -eq 1 ] && MODE="install" || { usage; exit 2; }; }
    case "$TARGET_USER" in
        root|""|*[!a-z0-9_-]*) die "Invalid target username: '$TARGET_USER' (use lowercase [a-z0-9_-], not root)" ;;
    esac
}

cleanup_staging() {
    if [ -n "${NAOMI_WORK_DIR:-}" ] && [ -d "$NAOMI_WORK_DIR" ]; then
        chmod -R u+w "$NAOMI_WORK_DIR" 2>/dev/null || true
        rm -rf "$NAOMI_WORK_DIR"
    fi
}

init_private_staging() {
    umask 077
    local base_dir
    if [ -n "$NAOMI_WORK_DIR_BASE" ]; then
        base_dir="$(python3 - "$NAOMI_WORK_DIR_BASE" <<'PY'
import os, stat, sys
p = sys.argv[1]
if not p or p == "/":
    sys.exit("Refusing unsafe NAOMI_WORK_DIR")
cur = "/" if os.path.isabs(p) else os.getcwd()
parts = [x for x in p.split("/") if x and x != "."]
if ".." in parts:
    sys.exit("NAOMI_WORK_DIR must not contain '..'")
for i, part in enumerate(parts):
    cur = os.path.join(cur, part)
    is_last = (i == len(parts) - 1)
    if os.path.lexists(cur):
        st = os.lstat(cur)
        if stat.S_ISLNK(st.st_mode):
            sys.exit(f"Refusing symlink component in NAOMI_WORK_DIR: {cur}")
        if not stat.S_ISDIR(st.st_mode):
            sys.exit(f"Non-directory component in NAOMI_WORK_DIR: {cur}")
        if is_last:
            if st.st_uid != os.getuid():
                sys.exit(f"NAOMI_WORK_DIR not owned by current user: {cur}")
            if (st.st_mode & 0o077) != 0:
                sys.exit(f"NAOMI_WORK_DIR has unsafe permissions ({oct(st.st_mode & 0o777)}); require 0700: {cur}")
    else:
        if not is_last:
            sys.exit(f"Parent directory of NAOMI_WORK_DIR does not exist: {cur}")
        os.mkdir(cur, 0o700)
print(cur)
PY
)" || die "Unsafe NAOMI_WORK_DIR '${NAOMI_WORK_DIR_BASE}'"
    else
        base_dir="${TMPDIR:-/tmp}"
        [ -d "$base_dir" ] && [ ! -L "$base_dir" ] || die "Invalid TMPDIR base: ${base_dir}"
    fi
    NAOMI_WORK_DIR="$(mktemp -d "${base_dir}/naomi-installer.XXXXXXXXXX")" \
        || die "Failed to create private staging directory under ${base_dir}"
    chmod 0700 "$NAOMI_WORK_DIR"
    trap cleanup_staging EXIT INT TERM
}

# 1. Host OS, dependencies, and free disk space check
check_host() {
    local os missing=() cmd avail_mb
    os="$(uname -s)"
    [ "$os" = "Linux" ] || die "Unsupported host OS: $os (Linux host required)"

    for cmd in "$FASTBOOT" "$CURL" "$OPENSSL" sha256sum tar zstd python3 "$SSH" "$SCP"; do
        command -v "$cmd" >/dev/null 2>&1 || missing+=("$cmd")
    done
    if [ "${#missing[@]}" -gt 0 ]; then
        die "Missing required host dependencies: ${missing[*]}"
    fi

    init_private_staging
    avail_mb="$(df -Pm "$NAOMI_WORK_DIR" | awk 'NR==2 {print $4}')"
    if [ -z "$avail_mb" ] || [ "$avail_mb" -lt "$NAOMI_MIN_FREE_MB" ]; then
        die "Insufficient host storage in $NAOMI_WORK_DIR: ${avail_mb:-0} MiB free, need >= ${NAOMI_MIN_FREE_MB} MiB"
    fi
    log "Host check OK: Linux ($(uname -m)), ${avail_mb} MiB free in private staging ${NAOMI_WORK_DIR}"
}

# 2, 3, 4. Detect single LK3rd fastboot device and verify SM-G985F (y2s)
detect_and_verify_device() {
    local devices count serial product bootloader
    devices="$(run_fastboot_ro devices 2>/dev/null | awk 'NF >= 2 {print $1}')"
    count="$(printf '%s\n' "$devices" | awk 'NF {c++} END {print c+0}')"
    if [ "$count" -eq 0 ]; then
        die "No fastboot device detected. Boot S20+ into LK3rd fastboot mode and connect USB."
    elif [ "$count" -gt 1 ]; then
        die "Multiple fastboot devices detected ($count). Disconnect other devices so target is unambiguous."
    fi
    serial="$(printf '%s\n' "$devices" | head -n 1)"

    product="$(run_fastboot_ro -s "$serial" getvar product 2>&1 | awk -F': ' '/product:/ {print $2; exit}' | tr -d '\r')"
    bootloader="$(run_fastboot_ro -s "$serial" getvar version-bootloader 2>&1 | awk -F': ' '/version-bootloader:/ {print $2; exit}' | tr -d '\r')"

    if ! printf '%s' "$product" | grep -Eq "$EXPECTED_MODEL_REGEX"; then
        die "Unsupported or ambiguous device product '${product:-unknown}' (expected SM-G985F / y2s)"
    fi
    case "$bootloader" in
        *lk3rd*|*LK3RD*|*uniLoader*) ;;
        *) die "Unsupported bootloader '${bootloader:-unknown}' (LK3rd fastboot required)" ;;
    esac

    DEVICE_SERIAL="$serial"
    DEVICE_PRODUCT="$product"
    log "Verified target device: serial=${DEVICE_SERIAL}, product=${product}, bootloader=${bootloader}"
}

# Verify UFS partition layout (run locally on simulated sysfs or inside USB recovery)
verify_ufs_layout() {
    local root="${1:-$SYSFS_ROOT}"
    python3 - "$root" "$EXPECTED_USERDATA_PARTUUID" "$EXPECTED_BLOCK_SIZE" \
        "$EXPECTED_DISK_SECTORS" "$EXPECTED_USERDATA_START" "$EXPECTED_USERDATA_SIZE" <<'PY'
import glob, os, sys

root, exp_uuid, exp_bs, exp_disk, exp_start, exp_size = (
    sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]), int(sys.argv[6])
)

def read_uevent(part):
    p = os.path.join(root, "class/block", part, "uevent")
    if not os.path.isfile(p):
        sys.exit(f"BLOCKED: Missing {p}")
    kv = {}
    with open(p, encoding="utf-8") as f:
        for line in f:
            if "=" in line:
                k, v = line.strip().split("=", 1)
                kv[k] = v
    return kv

def read_int(rel):
    p = os.path.join(root, rel)
    if not os.path.isfile(p):
        sys.exit(f"BLOCKED: Missing {p}")
    return int(open(p, encoding="utf-8").read().strip())

for part, expected_name in (("sda13", "lk3rd"), ("sda32", "userdata"), ("sda33", "boot")):
    kv = read_uevent(part)
    if kv.get("PARTNAME") != expected_name:
        sys.exit(f"BLOCKED: {part} PARTNAME={kv.get('PARTNAME')!r}, expected {expected_name!r}")

ud = read_uevent("sda32")
if ud.get("PARTUUID") != exp_uuid or ud.get("PARTN") != "32":
    sys.exit(f"BLOCKED: sda32 PARTUUID/PARTN mismatch ({ud.get('PARTUUID')}, {ud.get('PARTN')})")

bs = read_int("class/block/sda/queue/logical_block_size")
disk = read_int("class/block/sda/size")
start = read_int("class/block/sda32/start")
size = read_int("class/block/sda32/size")
if (bs, disk, start, size) != (exp_bs, exp_disk, exp_start, exp_size):
    sys.exit(f"BLOCKED: UFS geometry mismatch: bs={bs} disk={disk} start={start} size={size}")

matches = 0
for uev in glob.glob(os.path.join(root, "class/block/sd[a-e][0-9]*/uevent")):
    txt = open(uev, encoding="utf-8").read()
    if f"PARTUUID={exp_uuid}" in txt:
        matches += 1
if matches != 1:
    sys.exit(f"BLOCKED: Expected 1 userdata PARTUUID match, found {matches}")

print("UFS_PREFLIGHT_OK")
PY
}

# 5 & 6. Fetch and verify version-pinned release artifacts into private 0700 staging
fetch_artifact() {
    local name="$1"
    case "$name" in
        ""|"."|".."|*/*|*\\*) die "Refusing unsafe artifact name: '${name}'" ;;
    esac
    local dst="${NAOMI_WORK_DIR}/${name}"
    if [ -e "$dst" ] || [ -L "$dst" ]; then
        die "Refusing to overwrite existing staged path: ${dst}"
    fi
    if [ -n "$NAOMI_RELEASE_DIR" ]; then
        python3 - "$NAOMI_RELEASE_DIR" "$name" "$dst" <<'PY' \
            || die "Refused unsafe local release artifact: ${NAOMI_RELEASE_DIR}/${name}"
import errno, os, stat, sys
rel_dir, name, dst = sys.argv[1:4]
st_dir = os.lstat(rel_dir)
if stat.S_ISLNK(st_dir.st_mode) or not stat.S_ISDIR(st_dir.st_mode):
    sys.exit("Release directory must be a real non-symlink directory")
src = os.path.join(rel_dir, name)
try:
    sfd = os.open(src, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
except OSError as e:
    sys.exit(f"Cannot safely open {src}: {e}")
try:
    sst = os.fstat(sfd)
    if not stat.S_ISREG(sst.st_mode):
        sys.exit(f"Source artifact is not a regular file: {src}")
    if sst.st_nlink != 1:
        sys.exit(f"Refusing hard-linked source artifact (nlink={sst.st_nlink}): {src}")
    dfd = os.open(dst, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        while True:
            buf = os.read(sfd, 65536)
            if not buf:
                break
            view = memoryview(buf)
            while view:
                written = os.write(dfd, view)
                view = view[written:]
    finally:
        os.close(dfd)
finally:
    os.close(sfd)
PY
    else
        log "Downloading ${name}..."
        local tmp_dl
        tmp_dl="$(mktemp "${NAOMI_WORK_DIR}/.dl.XXXXXXXXXX")"
        chmod 0600 "$tmp_dl"
        if ! "$CURL" -fL --retry 3 --retry-delay 2 -o "$tmp_dl" "${NAOMI_RELEASE_URL}/${name}"; then
            rm -f "$tmp_dl"
            die "Download failed for ${name}"
        fi
        python3 - "$tmp_dl" "$dst" <<'PY' || { rm -f "$tmp_dl"; die "Unsafe downloaded file for ${name}"; }
import os, stat, sys
src, dst = sys.argv[1:3]
st = os.lstat(src)
if stat.S_ISLNK(st.st_mode) or not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_uid != os.getuid():
    sys.exit("Downloaded temp file failed integrity checks")
if os.path.lexists(dst):
    sys.exit("Destination already exists")
os.rename(src, dst)
PY
    fi
}

verify_pinned_release_key() {
    local pubkey_file="$1"
    if [ -z "$NAOMI_PINNED_RELEASE_PUBKEY_PEM" ] \
        || [ -z "$NAOMI_PINNED_RELEASE_PUBKEY_SHA256" ] \
        || [ "$NAOMI_PINNED_RELEASE_PUBKEY_SHA256" = "UNCONFIGURED_ENROLL_PRODUCTION_RELEASE_KEY" ]; then
        die "Release signing trust root is not enrolled. Pin NAOMI_PINNED_RELEASE_PUBKEY_PEM and NAOMI_PINNED_RELEASE_PUBKEY_SHA256 before running."
    fi
    umask 077
    printf '%s\n' "$NAOMI_PINNED_RELEASE_PUBKEY_PEM" > "$pubkey_file"
    local actual_fp
    actual_fp="$("$OPENSSL" pkey -pubin -in "$pubkey_file" -outform DER 2>/dev/null | sha256sum | awk '{print $1}')" \
        || die "Pinned release public key PEM is invalid"
    if [ "$actual_fp" != "$NAOMI_PINNED_RELEASE_PUBKEY_SHA256" ]; then
        die "Pinned release public key fingerprint mismatch: expected ${NAOMI_PINNED_RELEASE_PUBKEY_SHA256}, got ${actual_fp}"
    fi
}

verify_signed_manifest() {
    local pubkey_file="${NAOMI_WORK_DIR}/.pinned-release-pub.pem"
    verify_pinned_release_key "$pubkey_file"
    fetch_artifact "release-manifest.json"
    fetch_artifact "release-manifest.json.sig"

    if ! "$OPENSSL" pkeyutl -verify -pubin -inkey "$pubkey_file" \
        -rawin -in "${NAOMI_WORK_DIR}/release-manifest.json" \
        -sigfile "${NAOMI_WORK_DIR}/release-manifest.json.sig" >/dev/null 2>&1; then
        die "Manifest cryptographic signature verification FAILED (pinned signer mismatch or tampered manifest)"
    fi
    log "Verified pinned Ed25519 signature on release-manifest.json (key ${NAOMI_PINNED_RELEASE_PUBKEY_SHA256:0:16}...)"

    local parsed
    parsed="$(python3 - "${NAOMI_WORK_DIR}/release-manifest.json" "$NAOMI_VERSION" "$INSTALLER_VERSION" "${DEVICE_PRODUCT:-}" "$NAOMI_ALLOW_SYNTHETIC_QUALIFICATION" <<'PY'
import json, re, shlex, sys

manifest_path, expected_ver, inst_ver, dev_product, allow_synth = sys.argv[1:6]
with open(manifest_path, "r", encoding="utf-8") as f:
    m = json.load(f)

if not isinstance(m, dict) or m.get("schema_version") != 1:
    sys.exit("Invalid manifest schema_version (expected 1)")
channel = m.get("release_channel", "production")
if channel not in ("production", "synthetic-qualification"):
    sys.exit(f"Invalid manifest release_channel: {channel!r}")
if channel != "production" and allow_synth != "1":
    sys.exit(f"Refusing non-production release_channel {channel!r} in production installer")
if m.get("release_version") != expected_ver:
    sys.exit(f"Manifest release_version mismatch: got {m.get('release_version')!r}, expected {expected_ver!r}")

def parse_ver(v):
    parts = [int(x) for x in re.findall(r'\d+', str(v))]
    return tuple(parts[:3] + [0] * max(0, 3 - len(parts)))

min_ver = m.get("installer_min_version", "")
if not min_ver or parse_ver(inst_ver) < parse_ver(min_ver):
    sys.exit(f"Installer version {inst_ver} is older than manifest minimum {min_ver!r}")

if m.get("target_model") != "SM-G985F":
    sys.exit(f"Manifest target_model mismatch: {m.get('target_model')!r}")
prod_re = m.get("target_product_regex", "")
if dev_product and (not prod_re or not re.search(prod_re, dev_product)):
    sys.exit(f"Device product {dev_product!r} does not satisfy manifest target_product_regex {prod_re!r}")

rb = m.get("rollback_policy")
if not isinstance(rb, dict) or not isinstance(rb.get("min_rollback_index"), int) or rb["min_rollback_index"] < 0:
    sys.exit("Invalid or missing manifest rollback_policy")

imgs = m.get("images")
arts = m.get("artifacts")
krel = m.get("kernel_release", "")
if not isinstance(imgs, dict) or not isinstance(arts, dict) or not krel:
    sys.exit("Manifest missing images, artifacts, or kernel_release")
if not re.fullmatch(r'[A-Za-z0-9._+-]+', krel):
    sys.exit(f"Invalid manifest kernel_release: {krel!r}")

for fname, meta in arts.items():
    if "/" in fname or "\\" in fname or fname in ("", ".", ".."):
        sys.exit(f"Unsafe artifact filename in manifest: {fname!r}")
    if not isinstance(meta, dict):
        sys.exit(f"Malformed artifact metadata for {fname!r}")
    sha = meta.get("sha256", "")
    sz = meta.get("size", -1)
    if not re.fullmatch(r'[0-9a-f]{64}', sha) or not isinstance(sz, int) or sz <= 0:
        sys.exit(f"Invalid sha256/size metadata for {fname!r}")

rssh = m.get("recovery_ssh", {})
if not isinstance(rssh, dict) or not rssh.get("host_pubkey") or not rssh.get("attestation_pubkey_pem"):
    sys.exit("Manifest missing recovery_ssh host_pubkey or attestation_pubkey_pem")

if rb.get("allowed_rollback_boot") != imgs.get("rollback_boot"):
    sys.exit("Manifest rollback_policy.allowed_rollback_boot mismatch")

for k, var in (
    ("boot", "MANIFEST_BOOT_IMG"),
    ("rollback_boot", "MANIFEST_ROLLBACK_IMG"),
    ("recovery_boot", "MANIFEST_RECOVERY_IMG"),
    ("rootfs", "MANIFEST_ROOTFS_ARCHIVE"),
    ("components", "MANIFEST_COMPONENTS_ARCHIVE"),
):
    val = imgs.get(k, "")
    if not val or "/" in val or "\\" in val or val in (".", ".."):
        sys.exit(f"Invalid manifest image name for {k}: {val!r}")
    print(f"{var}={shlex.quote(val)}")

print(f"MANIFEST_KERNEL_RELEASE={shlex.quote(krel)}")
print(f"MANIFEST_RELEASE_CHANNEL={shlex.quote(channel)}")
print(f"MANIFEST_RECOVERY_HOST_PUBKEY={shlex.quote(rssh['host_pubkey'].strip())}")
print(f"MANIFEST_RECOVERY_ATTEST_PEM={shlex.quote(rssh['attestation_pubkey_pem'].strip())}")
if imgs["rootfs"] in arts:
    print(f"MANIFEST_ROOTFS_SHA256={shlex.quote(arts[imgs['rootfs']]['sha256'])}")
if imgs["components"] in arts:
    print(f"MANIFEST_COMPONENTS_SHA256={shlex.quote(arts[imgs['components']]['sha256'])}")
PY
)" || die "Signed manifest policy validation FAILED"
    eval "$parsed"
    chmod 0400 "${NAOMI_WORK_DIR}/release-manifest.json" "${NAOMI_WORK_DIR}/release-manifest.json.sig" "$pubkey_file"
}

verify_staged_at_use() {
    local name="$1"
    local file_path="${NAOMI_WORK_DIR}/${name}"
    local pubkey_file="${NAOMI_WORK_DIR}/.pinned-release-pub.pem"

    # Re-verify pinned pubkey fingerprint & manifest signature at point of use (closes confirmation TOCTOU)
    local actual_fp
    actual_fp="$("$OPENSSL" pkey -pubin -in "$pubkey_file" -outform DER 2>/dev/null | sha256sum | awk '{print $1}')" \
        || die "Point-of-use pinned key check FAILED"
    [ "$actual_fp" = "$NAOMI_PINNED_RELEASE_PUBKEY_SHA256" ] \
        || die "Point-of-use pinned key fingerprint mismatch"
    "$OPENSSL" pkeyutl -verify -pubin -inkey "$pubkey_file" \
        -rawin -in "${NAOMI_WORK_DIR}/release-manifest.json" \
        -sigfile "${NAOMI_WORK_DIR}/release-manifest.json.sig" >/dev/null 2>&1 \
        || die "Point-of-use manifest signature verification FAILED"

    python3 - "${NAOMI_WORK_DIR}" "${NAOMI_WORK_DIR}/release-manifest.json" "$name" "$file_path" <<'PY' \
        || die "Point-of-use verification FAILED for ${name}"
import hashlib, json, os, stat, sys
work_dir, manifest_path, name, file_path = sys.argv[1:5]
dst_dir_st = os.lstat(work_dir)
if stat.S_ISLNK(dst_dir_st.st_mode) or not stat.S_ISDIR(dst_dir_st.st_mode) or dst_dir_st.st_uid != os.getuid() or (dst_dir_st.st_mode & 0o077) != 0:
    sys.exit("Private staging directory integrity compromised")
fd = os.open(file_path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
try:
    st = os.fstat(fd)
    if not stat.S_ISREG(st.st_mode):
        sys.exit(f"{name} is not a regular file")
    if st.st_uid != os.getuid():
        sys.exit(f"{name} owner changed")
    if (st.st_mode & 0o077) != 0:
        sys.exit(f"{name} permissions weakened ({oct(st.st_mode & 0o777)})")
    if st.st_nlink != 1:
        sys.exit(f"{name} has unexpected hard links (nlink={st.st_nlink})")
    m = json.load(open(manifest_path, "r", encoding="utf-8"))
    arts = m.get("artifacts", {})
    if name not in arts:
        sys.exit(f"Artifact {name!r} is not listed in signed release-manifest.json")
    exp_sha = arts[name]["sha256"]
    exp_size = arts[name]["size"]
    if st.st_size != exp_size:
        sys.exit(f"Size mismatch for {name}: expected {exp_size}, got {st.st_size}")
    h = hashlib.sha256()
    while True:
        chunk = os.read(fd, 65536)
        if not chunk:
            break
        h.update(chunk)
    if h.hexdigest() != exp_sha:
        sys.exit(f"Checksum mismatch for {name}: expected {exp_sha}, got {h.hexdigest()}")
finally:
    os.close(fd)
PY
}

verify_artifacts() {
    local files=("$@")
    local f
    for f in "${files[@]}"; do
        fetch_artifact "$f"
        verify_staged_at_use "$f"
        chmod 0400 "${NAOMI_WORK_DIR}/${f}"
        log "Verified signed manifest size + SHA-256: ${f}"
    done
}

# 7 & 8. Display plan and require explicit confirmation (works when piped via curl | bash)
confirm_destructive() {
    local prompt_msg="$1"
    local reply=""
    printf '\n=== DESTRUCTIVE OPERATION CONFIRMATION ===\n%s\n' "$prompt_msg"
    if [ "$DRY_RUN" -eq 1 ]; then
        log "[DRY-RUN] Skipping destructive execution."
        return 1
    fi
    if [ -r /dev/tty ]; then
        printf 'Type YES to proceed: ' >/dev/tty
        IFS= read -r reply </dev/tty || true
    elif [ -t 0 ]; then
        printf 'Type YES to proceed: '
        IFS= read -r reply || true
    else
        die "Interactive confirmation required, but no TTY (/dev/tty) is available."
    fi
    [ "$reply" = "YES" ] || die "Aborted by user (confirmation was '${reply:-empty}')."
}

show_plan() {
    local boot_label="${MANIFEST_BOOT_IMG:-<from-signed-manifest>}"
    [ "$MODE" = "rollback" ] && boot_label="${MANIFEST_ROLLBACK_IMG:-<from-signed-manifest>} (rollback)"
    cat <<EOF

=== NAOMI Execution Plan ===
  Mode:            ${MODE}
  Release Version: ${NAOMI_VERSION}
  Release Channel: ${MANIFEST_RELEASE_CHANNEL:-<not-loaded>}
  Target Device:   ${DEVICE_SERIAL:-<not-checked>} (SM-G985F / y2s)
  Target Boot:     ${boot_label}
  Kernel Release:  ${MANIFEST_KERNEL_RELEASE:-<from-signed-manifest>}
  Rootfs Target:   sda32 (PARTUUID=${EXPECTED_USERDATA_PARTUUID})
  AVB Policy:      Unsigned AVB hash footer (algorithm NONE; host signature != device verified boot)
  Dry-Run:         ${DRY_RUN}
EOF
}

# 9-15. Mode implementations
run_repair_boot() {
    verify_signed_manifest
    verify_artifacts "$MANIFEST_BOOT_IMG"
    show_plan
    confirm_destructive "This will flash 'boot' partition on ${DEVICE_SERIAL} with ${MANIFEST_BOOT_IMG}. Debian userdata will NOT be modified." || return 0
    verify_staged_at_use "$MANIFEST_BOOT_IMG"
    run_fastboot_safe_write -s "$DEVICE_SERIAL" flash boot "${NAOMI_WORK_DIR}/${MANIFEST_BOOT_IMG}"
    run_fastboot_safe_write -s "$DEVICE_SERIAL" reboot
    log "Boot repair complete. Device rebooting into ${MANIFEST_BOOT_IMG}."
}

run_rollback() {
    verify_signed_manifest
    warn "Rollback note: Flashing ${MANIFEST_ROLLBACK_IMG}; ensure matching rollback kernel modules are present on device."
    verify_artifacts "$MANIFEST_ROLLBACK_IMG"
    show_plan
    confirm_destructive "This will flash 'boot' partition on ${DEVICE_SERIAL} with fallback ${MANIFEST_ROLLBACK_IMG}. Debian userdata will NOT be modified." || return 0
    verify_staged_at_use "$MANIFEST_ROLLBACK_IMG"
    run_fastboot_safe_write -s "$DEVICE_SERIAL" flash boot "${NAOMI_WORK_DIR}/${MANIFEST_ROLLBACK_IMG}"
    run_fastboot_safe_write -s "$DEVICE_SERIAL" reboot
    log "Rollback complete. Device rebooting into ${MANIFEST_ROLLBACK_IMG}."
}

validate_target_ssh_pubkey() {
    [ -n "$TARGET_SSH_PUBKEY" ] || return 0
    python3 - "$TARGET_SSH_PUBKEY" <<'PY' || die "Invalid --ssh-pubkey file: ${TARGET_SSH_PUBKEY}"
import os, stat, sys
p = sys.argv[1]
fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
try:
    st = os.fstat(fd)
    if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
        sys.exit("SSH public key must be a regular non-hardlinked file")
    lines = [ln.strip() for ln in os.read(fd, 16384).decode("utf-8").splitlines() if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) != 1:
        sys.exit(f"Expected exactly 1 SSH public key line, found {len(lines)}")
    parts = lines[0].split()
    if len(parts) < 2 or not parts[0].startswith(("ssh-", "ecdsa-sha2-", "sk-ssh-", "sk-ecdsa-")):
        sys.exit("Unsupported or malformed SSH public key format")
finally:
    os.close(fd)
PY
    if command -v ssh-keygen >/dev/null 2>&1; then
        ssh-keygen -lf "$TARGET_SSH_PUBKEY" >/dev/null 2>&1 \
            || die "ssh-keygen rejected --ssh-pubkey file: ${TARGET_SSH_PUBKEY}"
    fi
}

prepare_recovery_ssh() {
    [ -n "$RECOVERY_IDENTITY" ] || die "Recovery SSH requires an explicit client identity key (--recovery-identity or NAOMI_RECOVERY_IDENTITY); password authentication is disabled."
    python3 - "$RECOVERY_IDENTITY" <<'PY' || die "Unsafe --recovery-identity key: ${RECOVERY_IDENTITY}"
import os, stat, sys
p = sys.argv[1]
fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
try:
    st = os.fstat(fd)
    if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
        sys.exit("Recovery identity must be a regular non-hardlinked file")
    if st.st_uid != os.getuid():
        sys.exit("Recovery identity must be owned by invoking user")
    if (st.st_mode & 0o077) != 0:
        sys.exit(f"Recovery identity permissions too open ({oct(st.st_mode & 0o777)}); require 0600 or 0400")
finally:
    os.close(fd)
PY
    local kh="${NAOMI_WORK_DIR}/.known_hosts"
    local attest_pub="${NAOMI_WORK_DIR}/.recovery-attest-pub.pem"
    umask 077
    printf '%s %s\n' "$RECOVERY_DEV_IP" "$MANIFEST_RECOVERY_HOST_PUBKEY" > "$kh"
    chmod 0400 "$kh"
    printf '%s\n' "$MANIFEST_RECOVERY_ATTEST_PEM" > "$attest_pub"
    chmod 0400 "$attest_pub"
    RECOVERY_KNOWN_HOSTS="$kh"
    RECOVERY_ATTEST_PUB="$attest_pub"
    SSH_OPTS=(
        -o StrictHostKeyChecking=yes
        -o "UserKnownHostsFile=${RECOVERY_KNOWN_HOSTS}"
        -o GlobalKnownHostsFile=/dev/null
        -o BatchMode=yes
        -o PasswordAuthentication=no
        -o KbdInteractiveAuthentication=no
        -o ChallengeResponseAuthentication=no
        -o IdentitiesOnly=yes
        -i "$RECOVERY_IDENTITY"
        -o ConnectTimeout=10
    )
}

verify_recovery_session_attestation() {
    local nonce attest_b64 msg_file sig_file
    nonce="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
    log "Verifying cryptographic recovery session binding for serial=${DEVICE_SERIAL}..."
    attest_b64="$("$SSH" "${SSH_OPTS[@]}" "root@${RECOVERY_DEV_IP}" \
        "/usr/local/sbin/naomi-recovery-attest" "--serial" "$DEVICE_SERIAL" "--nonce" "$nonce" 2>/dev/null)" \
        || die "Recovery SSH connection or attestation failed (wrong host key, rejected key auth, or untrusted endpoint)"
    [ -n "$attest_b64" ] || die "Empty recovery session attestation response"

    msg_file="${NAOMI_WORK_DIR}/.attest-msg"
    sig_file="${NAOMI_WORK_DIR}/.attest-sig"
    umask 077
    printf 'naomi-recovery-attest-v1\nserial=%s\nnonce=%s\nversion=%s\n' \
        "$DEVICE_SERIAL" "$nonce" "$NAOMI_VERSION" > "$msg_file"
    python3 - "$attest_b64" "$sig_file" <<'PY' || die "Malformed base64 recovery attestation signature"
import base64, sys
raw = base64.b64decode(sys.argv[1].strip(), validate=True)
if len(raw) != 64:
    sys.exit(f"Expected 64-byte Ed25519 signature, got {len(raw)}")
with open(sys.argv[2], "wb") as f:
    f.write(raw)
PY
    if ! "$OPENSSL" pkeyutl -verify -pubin -inkey "$RECOVERY_ATTEST_PUB" \
        -rawin -in "$msg_file" -sigfile "$sig_file" >/dev/null 2>&1; then
        die "Recovery session attestation FAILED: endpoint is not bound to fastboot device ${DEVICE_SERIAL} and fresh session nonce"
    fi
    rm -f "$msg_file" "$sig_file"
    log "Verified cryptographic recovery session binding (serial=${DEVICE_SERIAL}, fresh nonce)."
}

verify_remote_ufs_geometry() {
    log "Running full remote UFS geometry & PARTUUID verification over authenticated SSH..."
    "$SSH" "${SSH_OPTS[@]}" "root@${RECOVERY_DEV_IP}" sh -s -- \
        "$EXPECTED_USERDATA_PARTUUID" "$EXPECTED_BLOCK_SIZE" \
        "$EXPECTED_DISK_SECTORS" "$EXPECTED_USERDATA_START" "$EXPECTED_USERDATA_SIZE" <<'REMOTE_UFS' \
        || die "Remote UFS geometry verification FAILED; aborting before any destructive operation"
set -eu
EXP_UUID="$1"; EXP_BS="$2"; EXP_DISK="$3"; EXP_START="$4"; EXP_SIZE="$5"
SYS="${NAOMI_REMOTE_SYSFS_ROOT:-/sys}"
check_partname() {
    p="$1"; exp="$2"; f="${SYS}/class/block/${p}/uevent"
    [ -f "$f" ] || { echo "BLOCKED: Missing $f" >&2; exit 1; }
    got="$(awk -F= '$1=="PARTNAME"{print $2; exit}' "$f")"
    [ "$got" = "$exp" ] || { echo "BLOCKED: ${p} PARTNAME=${got}, expected ${exp}" >&2; exit 1; }
}
check_partname sda13 lk3rd
check_partname sda32 userdata
check_partname sda33 boot
got_uuid="$(awk -F= '$1=="PARTUUID"{print $2; exit}' "${SYS}/class/block/sda32/uevent")"
got_partn="$(awk -F= '$1=="PARTN"{print $2; exit}' "${SYS}/class/block/sda32/uevent")"
[ "$got_uuid" = "$EXP_UUID" ] && [ "$got_partn" = "32" ] \
    || { echo "BLOCKED: sda32 PARTUUID/PARTN mismatch (${got_uuid}, ${got_partn})" >&2; exit 1; }
bs="$(cat "${SYS}/class/block/sda/queue/logical_block_size")"
disk="$(cat "${SYS}/class/block/sda/size")"
start="$(cat "${SYS}/class/block/sda32/start")"
size="$(cat "${SYS}/class/block/sda32/size")"
if [ "$bs" != "$EXP_BS" ] || [ "$disk" != "$EXP_DISK" ] || [ "$start" != "$EXP_START" ] || [ "$size" != "$EXP_SIZE" ]; then
    echo "BLOCKED: UFS geometry mismatch: bs=${bs} disk=${disk} start=${start} size=${size}" >&2
    exit 1
fi
matches=0
for uev in "${SYS}"/class/block/sd[a-e][0-9]*/uevent; do
    [ -f "$uev" ] || continue
    if grep -Fxq "PARTUUID=${EXP_UUID}" "$uev"; then
        matches=$((matches + 1))
    fi
done
[ "$matches" -eq 1 ] || { echo "BLOCKED: Expected 1 userdata PARTUUID match, found ${matches}" >&2; exit 1; }
[ -b "/dev/disk/by-partuuid/${EXP_UUID}" ] || { echo "BLOCKED: Missing /dev/disk/by-partuuid/${EXP_UUID}" >&2; exit 1; }
echo "REMOTE_UFS_GEOMETRY_OK"
REMOTE_UFS
}

run_full_provision() {
    local action_label="$1"
    validate_target_ssh_pubkey
    verify_signed_manifest
    verify_artifacts \
        "$MANIFEST_BOOT_IMG" \
        "$MANIFEST_RECOVERY_IMG" \
        "$MANIFEST_ROOTFS_ARCHIVE" \
        "$MANIFEST_COMPONENTS_ARCHIVE"
    show_plan
    confirm_destructive "${action_label} will ERASE and format userdata (sda32, PARTUUID=${EXPECTED_USERDATA_PARTUUID}) on ${DEVICE_SERIAL} and flash ${MANIFEST_BOOT_IMG}." || return 0

    prepare_recovery_ssh

    # Step 10: Boot USB recovery environment (LK3rd cannot directly provision Debian rootfs)
    verify_staged_at_use "$MANIFEST_RECOVERY_IMG"
    log "Booting USB recovery environment via fastboot..."
    run_fastboot_safe_write -s "$DEVICE_SERIAL" boot "${NAOMI_WORK_DIR}/${MANIFEST_RECOVERY_IMG}"

    # Step 11: Cryptographically bind authenticated SSH endpoint to fastboot device + verify full UFS geometry
    verify_recovery_session_attestation
    verify_remote_ufs_geometry

    # Step 12: Re-verify staged archives immediately before authenticated SCP
    verify_staged_at_use "$MANIFEST_ROOTFS_ARCHIVE"
    verify_staged_at_use "$MANIFEST_COMPONENTS_ARCHIVE"
    log "Streaming Debian 13 ARM64 rootfs and NAOMI components over authenticated SSH..."
    "$SCP" "${SSH_OPTS[@]}" \
        "${NAOMI_WORK_DIR}/${MANIFEST_ROOTFS_ARCHIVE}" \
        "${NAOMI_WORK_DIR}/${MANIFEST_COMPONENTS_ARCHIVE}" \
        "root@${RECOVERY_DEV_IP}:/tmp/"

    local pubkey_b64=""
    if [ -n "$TARGET_SSH_PUBKEY" ]; then
        validate_target_ssh_pubkey
        pubkey_b64="$(python3 -c 'import base64,sys; print(base64.b64encode(open(sys.argv[1],"rb").read().strip()+b"\n").decode())' "$TARGET_SSH_PUBKEY")"
    else
        warn "No --ssh-pubkey supplied; target user '${TARGET_USER}' will be created without pre-enrolled SSH authorized_keys."
    fi

    # Step 13-14: Re-verify UFS geometry & archive hashes remotely immediately before mkfs.ext4 & extract
    "$SSH" "${SSH_OPTS[@]}" "root@${RECOVERY_DEV_IP}" bash -s -- \
        "$EXPECTED_USERDATA_PARTUUID" "$EXPECTED_BLOCK_SIZE" \
        "$EXPECTED_DISK_SECTORS" "$EXPECTED_USERDATA_START" "$EXPECTED_USERDATA_SIZE" \
        "$TARGET_USER" "$MANIFEST_ROOTFS_ARCHIVE" "$MANIFEST_ROOTFS_SHA256" \
        "$MANIFEST_COMPONENTS_ARCHIVE" "$MANIFEST_COMPONENTS_SHA256" \
        "$MANIFEST_KERNEL_RELEASE" "$pubkey_b64" <<'REMOTE'
set -euo pipefail
PARTUUID="$1"; EXP_BS="$2"; EXP_DISK="$3"; EXP_START="$4"; EXP_SIZE="$5"
TARGET_USER="$6"; ROOTFS_ARC="$7"; ROOTFS_SHA="$8"
COMP_ARC="$9"; COMP_SHA="${10}"; KREL="${11}"; PUBKEY_B64="${12}"
SYS="${NAOMI_REMOTE_SYSFS_ROOT:-/sys}"

# Final in-session UFS geometry & PARTUUID uniqueness gate immediately before mkfs.ext4
check_partname() {
    local p="$1" exp="$2" f="${SYS}/class/block/${1}/uevent"
    [ -f "$f" ] || { echo "BLOCKED: Missing $f" >&2; exit 1; }
    local got
    got="$(awk -F= '$1=="PARTNAME"{print $2; exit}' "$f")"
    [ "$got" = "$exp" ] || { echo "BLOCKED: ${p} PARTNAME=${got}, expected ${exp}" >&2; exit 1; }
}
check_partname sda13 lk3rd
check_partname sda32 userdata
check_partname sda33 boot
got_uuid="$(awk -F= '$1=="PARTUUID"{print $2; exit}' "${SYS}/class/block/sda32/uevent")"
got_partn="$(awk -F= '$1=="PARTN"{print $2; exit}' "${SYS}/class/block/sda32/uevent")"
[ "$got_uuid" = "$PARTUUID" ] && [ "$got_partn" = "32" ] || { echo "BLOCKED: sda32 PARTUUID/PARTN mismatch" >&2; exit 1; }
[ "$(cat "${SYS}/class/block/sda/queue/logical_block_size")" = "$EXP_BS" ] \
    && [ "$(cat "${SYS}/class/block/sda/size")" = "$EXP_DISK" ] \
    && [ "$(cat "${SYS}/class/block/sda32/start")" = "$EXP_START" ] \
    && [ "$(cat "${SYS}/class/block/sda32/size")" = "$EXP_SIZE" ] \
    || { echo "BLOCKED: UFS geometry mismatch" >&2; exit 1; }
matches=0
for uev in "${SYS}"/class/block/sd[a-e][0-9]*/uevent; do
    [ -f "$uev" ] || continue
    grep -Fxq "PARTUUID=${PARTUUID}" "$uev" && matches=$((matches + 1))
done
[ "$matches" -eq 1 ] || { echo "BLOCKED: Duplicate or missing userdata PARTUUID (${matches})" >&2; exit 1; }

DEV="/dev/disk/by-partuuid/${PARTUUID}"
[ -b "$DEV" ] || { echo "Missing $DEV" >&2; exit 1; }

# Verify transferred archives match signed manifest SHA-256 before formatting/extracting
[ "$(sha256sum "/tmp/${ROOTFS_ARC}" | awk '{print $1}')" = "$ROOTFS_SHA" ] \
    || { echo "BLOCKED: Remote rootfs SHA-256 mismatch" >&2; exit 1; }
[ "$(sha256sum "/tmp/${COMP_ARC}" | awk '{print $1}')" = "$COMP_SHA" ] \
    || { echo "BLOCKED: Remote components SHA-256 mismatch" >&2; exit 1; }

mkfs.ext4 -F -L naomi-root "$DEV"
mkdir -p /mnt/naomi
mount "$DEV" /mnt/naomi
tar --zstd -xpf "/tmp/${ROOTFS_ARC}" -C /mnt/naomi
tar --zstd -xpf "/tmp/${COMP_ARC}" -C /mnt/naomi/tmp
# Configure PARTUUID in /etc/fstab (preserving hardened /tmp tmpfs)
printf 'PARTUUID=%s / ext4 defaults,noatime,errors=remount-ro 0 1\ntmpfs /tmp tmpfs defaults,nosuid,nodev,mode=1777 0 0\n' "$PARTUUID" > /mnt/naomi/etc/fstab
# Install kernel modules and NAOMI userspace components
mkdir -p "/mnt/naomi/lib/modules/${KREL}"
if [ -d "/mnt/naomi/tmp/naomi-components/modules/${KREL}" ]; then
    cp -a "/mnt/naomi/tmp/naomi-components/modules/${KREL}/." \
        "/mnt/naomi/lib/modules/${KREL}/"
fi
rm -rf /mnt/naomi/tmp/naomi-components
# Generate unique machine-id, SSH host keys, and non-root user
: > /mnt/naomi/etc/machine-id
rm -f /mnt/naomi/etc/ssh/ssh_host_*
chroot /mnt/naomi /bin/bash -c "
    systemd-machine-id-setup
    ssh-keygen -A
    depmod -a '${KREL}' || true
    if ! id -u '${TARGET_USER}' >/dev/null 2>&1; then
        useradd -m -s /bin/bash -G sudo,adm,systemd-journal '${TARGET_USER}'
        passwd -l '${TARGET_USER}' >/dev/null
    fi
"
if [ -n "$PUBKEY_B64" ]; then
    install -d -m 0700 "/mnt/naomi/home/${TARGET_USER}/.ssh"
    printf '%s' "$PUBKEY_B64" | base64 -d > "/mnt/naomi/home/${TARGET_USER}/.ssh/authorized_keys"
    chmod 0600 "/mnt/naomi/home/${TARGET_USER}/.ssh/authorized_keys"
    chroot /mnt/naomi chown -R "${TARGET_USER}:${TARGET_USER}" "/home/${TARGET_USER}/.ssh"
fi
sync
umount /mnt/naomi
echo "PROVISION_OK"
REMOTE

    # Step 9 & 15: Flash signed boot image and reboot
    verify_staged_at_use "$MANIFEST_BOOT_IMG"
    log "Flashing ${MANIFEST_BOOT_IMG}..."
    run_fastboot_safe_write -s "$DEVICE_SERIAL" flash boot "${NAOMI_WORK_DIR}/${MANIFEST_BOOT_IMG}"
    run_fastboot_safe_write -s "$DEVICE_SERIAL" reboot
    log "${action_label} complete. Device rebooting into NAOMI (${MANIFEST_BOOT_IMG})."
}

main() {
    parse_args "$@"
    check_host
    detect_and_verify_device

    case "$MODE" in
        check)
            if [ -d "${SYSFS_ROOT}/class/block/sda32" ]; then
                verify_ufs_layout "$SYSFS_ROOT"
            else
                log "UFS sysfs check deferred to device recovery environment"
            fi
            show_plan
            log "Pre-flight check passed."
            ;;
        repair-boot) run_repair_boot ;;
        rollback)    run_rollback ;;
        install)     run_full_provision "Fresh installation" ;;
        reinstall)   run_full_provision "Clean reinstall" ;;
    esac
}

main "$@"
