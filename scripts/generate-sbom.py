#!/usr/bin/env python3
"""Generate CycloneDX 1.5 SBOM and build provenance metadata for Naomi Linux."""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import sys
import uuid
from pathlib import Path


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate CycloneDX 1.5 SBOM for Naomi Linux release")
    ap.add_argument("--version", required=True)
    ap.add_argument("--kernel-release", required=True)
    ap.add_argument("--installed-packages", required=True, type=Path)
    ap.add_argument("--release-dir", required=True, type=Path)
    ap.add_argument("--output-sbom", required=True, type=Path)
    ap.add_argument("--output-provenance", required=True, type=Path)
    args = ap.parse_args()

    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    components = [
        {
            "type": "operating-system",
            "name": "linux-kernel",
            "version": args.kernel_release,
            "licenses": [{"license": {"id": "GPL-2.0-only"}}],
            "purl": f"pkg:generic/linux-kernel@{args.kernel_release}",
            "description": "Linux 6.12.119 LTS with Naomi Linux SM-G985F (Exynos 990) hardware and security patch series",
        },
        {
            "type": "library",
            "name": "boros_oled",
            "version": args.version,
            "licenses": [{"license": {"id": "GPL-2.0-only"}}],
            "description": "Out-of-tree Exynos 990 DSIM_0 MIPI DCS OLED power control module",
        },
        {
            "type": "firmware",
            "name": "uniLoader",
            "version": "0bd1dd1+y2s",
            "licenses": [{"license": {"id": "GPL-2.0-only"}}],
            "purl": "pkg:github/ivoszbg/uniLoader@0bd1dd1",
            "description": "ARM64 chain-loader packaging kernel Image, DTB, and initramfs",
        },
        {
            "type": "library",
            "name": "naomi-uinput-filter",
            "version": args.version,
            "licenses": [{"license": {"id": "MIT"}}],
            "description": "Userspace N-005 /dev/uinput OSK capability compatibility shim (libnaomi_uinput_filter.so)",
        },
    ]

    for line in args.installed_packages.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        pkg, ver, arch = parts[0], parts[1], parts[2]
        components.append({
            "type": "library",
            "name": pkg,
            "version": ver,
            "purl": f"pkg:deb/debian/{pkg}@{ver}?arch={arch}&distro=debian-13",
        })

    sbom = {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "serialNumber": f"urn:uuid:{uuid.uuid4()}",
        "version": 1,
        "metadata": {
            "timestamp": ts,
            "component": {
                "type": "operating-system",
                "name": "Naomi-Linux",
                "version": args.version,
                "description": "Naomi Linux Public Distribution Edition for Samsung Galaxy S20+ (SM-G985F, Exynos 990)",
            },
        },
        "components": components,
    }
    args.output_sbom.write_text(json.dumps(sbom, indent=2) + "\n", encoding="utf-8")

    subjects = []
    for p in sorted(args.release_dir.iterdir()):
        if p.is_file() and p.name not in {args.output_provenance.name, "SHA256SUMS.txt"}:
            subjects.append({
                "name": p.name,
                "size_bytes": p.stat().st_size,
                "digest": {"sha256": sha256_file(p)},
            })

    provenance = {
        "_type": "https://in-toto.io/Statement/v1",
        "predicateType": "https://slsa.dev/provenance/v1",
        "subject": subjects,
        "predicate": {
            "buildDefinition": {
                "buildType": "https://naomi-linux.org/reproducible-build/v1",
                "externalParameters": {
                    "target_device": "SM-G985F (Exynos 990 / y2s)",
                    "debian_suite": "trixie (Debian 13 ARM64)",
                    "kernel_release": args.kernel_release,
                    "release_version": args.version,
                },
            },
            "runDetails": {
                "metadata": {
                    "finishedOn": ts,
                },
            },
        },
    }
    args.output_provenance.write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
    print(f"SBOM_OK: {len(components)} components -> {args.output_sbom}")
    print(f"PROVENANCE_OK: {len(subjects)} artifacts -> {args.output_provenance}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
