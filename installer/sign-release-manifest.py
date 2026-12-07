#!/usr/bin/env python3
"""Generate and sign a canonical Naomi Linux release-manifest.json (Ed25519 via OpenSSL)."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path


def sha256_file(path: Path) -> tuple[str, int]:
    h = hashlib.sha256()
    size = 0
    with path.open("rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
            size += len(chunk)
    return h.hexdigest(), size


def main() -> None:
    ap = argparse.ArgumentParser(description="Build and Ed25519-sign Naomi Linux release-manifest.json")
    ap.add_argument("--release-dir", required=True, type=Path)
    ap.add_argument("--private-key", required=True, type=Path)
    ap.add_argument("--version", required=True)
    ap.add_argument(
        "--release-channel",
        choices=("production", "synthetic-qualification"),
        default="production",
        help="Separate production release manifests from synthetic qualification fixtures",
    )
    ap.add_argument("--installer-min-version", default="0.4.0")
    ap.add_argument("--target-model", default="SM-G985F")
    ap.add_argument("--target-product-regex", default="^(y2s|SM-G985F|exynos990)$")
    ap.add_argument("--kernel-release", required=True)
    ap.add_argument("--boot-image", default="naomi-linux-sm-g985f-boot.img")
    ap.add_argument("--rollback-boot-image", default="naomi-linux-sm-g985f-boot.img")
    ap.add_argument("--recovery-boot-image", default="naomi-linux-sm-g985f-recovery.img")
    ap.add_argument("--rootfs-archive", default="naomi-linux-debian13-arm64-rootfs.tar.zst")
    ap.add_argument("--components-archive", default="")
    ap.add_argument("--min-rollback-index", type=int, default=0)
    ap.add_argument("--recovery-ssh-host-pubkey", required=True)
    ap.add_argument("--recovery-attest-pubkey-file", required=True, type=Path)
    ap.add_argument("artifacts", nargs="+", help="Artifact filenames inside --release-dir to include")
    args = ap.parse_args()

    rel_dir = args.release_dir.resolve()
    components = args.components_archive or f"naomi-linux-components-{args.version}.tar.zst"
    attest_pem = args.recovery_attest_pubkey_file.read_text(encoding="utf-8").strip() + "\n"

    artifact_map = {}
    for name in sorted(set(args.artifacts)):
        if "/" in name or "\\" in name or name in ("", ".", ".."):
            sys.exit(f"Invalid artifact filename: {name!r}")
        p = rel_dir / name
        if not p.is_file() or p.is_symlink():
            sys.exit(f"Artifact must be a regular non-symlink file: {p}")
        digest, size = sha256_file(p)
        artifact_map[name] = {"sha256": digest, "size": size}

    for req_name in (
        args.boot_image,
        args.rollback_boot_image,
        args.recovery_boot_image,
        args.rootfs_archive,
        components,
    ):
        if req_name not in artifact_map:
            sys.exit(f"Referenced image/archive {req_name!r} is missing from artifact list")

    manifest = {
        "schema_version": 1,
        "release_channel": args.release_channel,
        "release_version": args.version,
        "installer_min_version": args.installer_min_version,
        "target_model": args.target_model,
        "target_product_regex": args.target_product_regex,
        "kernel_release": args.kernel_release,
        "avb_policy": {
            "bootloader_avb_signed": False,
            "note": "Unsigned AVB hash footer (algorithm NONE, rollback index 0); host-side release signatures do not establish device-enforced verified boot.",
        },
        "images": {
            "boot": args.boot_image,
            "rollback_boot": args.rollback_boot_image,
            "recovery_boot": args.recovery_boot_image,
            "rootfs": args.rootfs_archive,
            "components": components,
        },
        "rollback_policy": {
            "min_rollback_index": args.min_rollback_index,
            "allowed_rollback_boot": args.rollback_boot_image,
        },
        "recovery_ssh": {
            "host_pubkey": args.recovery_ssh_host_pubkey.strip(),
            "attestation_pubkey_pem": attest_pem,
        },
        "artifacts": artifact_map,
    }

    manifest_path = rel_dir / "release-manifest.json"
    sig_path = rel_dir / "release-manifest.json.sig"
    canonical = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8") + b"\n"
    manifest_path.write_bytes(canonical)

    subprocess.run(
        [
            "openssl", "pkeyutl", "-sign",
            "-inkey", str(args.private_key),
            "-rawin",
            "-in", str(manifest_path),
            "-out", str(sig_path),
        ],
        check=True,
    )

    pub_pem = subprocess.check_output(
        ["openssl", "pkey", "-in", str(args.private_key), "-pubout"],
        text=True,
    )
    pub_der = subprocess.check_output(
        ["openssl", "pkey", "-in", str(args.private_key), "-pubout", "-outform", "DER"],
    )
    fp = hashlib.sha256(pub_der).hexdigest()
    print(f"Wrote {manifest_path} and {sig_path}")
    print(f"RELEASE_CHANNEL={args.release_channel}")
    print(f"PUBKEY_SPKI_SHA256={fp}")
    print(pub_pem.strip())


if __name__ == "__main__":
    main()
