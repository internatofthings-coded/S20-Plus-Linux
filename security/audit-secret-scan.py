#!/usr/bin/env python3
"""Recursive secret, credential, and private-infrastructure scanner for Naomi-Linux."""
from __future__ import annotations

import argparse
import io
import os
import re
import subprocess
import sys
import tarfile
from pathlib import Path

PATTERNS = [
    ("ssh_private_key", re.compile(rb"-----BEGIN (?:OPENSSH|RSA|DSA|EC|ENCRYPTED) PRIVATE KEY-----")),
    ("pgp_private_key", re.compile(rb"-----BEGIN PGP PRIVATE KEY BLOCK-----")),
    ("aws_access_key", re.compile(rb"\bAKIA[0-9A-Z]{16}\b")),
    ("github_token", re.compile(rb"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36,}\b")),
    ("tailscale_key", re.compile(rb"\btskey-(?:auth|api|client)-[A-Za-z0-9_-]{16,}\b")),
    ("shadow_hash", re.compile(rb"\$(?:6|y|5|2[aby])\$[A-Za-z0-9./$]{20,}")),
    ("ssh_home_key_path", re.compile(rb"/home/[A-Za-z0-9._-]+/\.ssh/")),
    ("tailscale_cgnat_ip", re.compile(rb"\b100\.(?:6[4-9]|[7-9][0-9]|1[01][0-9]|12[0-7])\.\d{1,3}\.\d{1,3}\b")),
    ("rfc1918_192_168", re.compile(rb"\b192\.168\.\d{1,3}\.\d{1,3}\b")),
    ("ssh_pubkey_literal", re.compile(rb"\bssh-(?:ed25519|rsa)\s+AAAA[A-Za-z0-9+/=]{32,}")),
]

SKIP_DIRS = {".git", "__pycache__", "build-work", "build", "release-out"}
SKIP_SELF_NAMES = {"audit-secret-scan.py", "test-secret-scan.sh", "PRIVACY-AUDIT-REPORT.md"}
# Upstream Debian stock config files containing commented documentation RFC1918 examples
STOCK_COMMENT_ONLY_RFC1918 = {"etc/security/access.conf", "etc/ssl/openssl.cnf"}


def scan_bytes(label: str, data: bytes, findings: list[str], archive_rel: str = "") -> None:
    for name, rx in PATTERNS:
        if name == "rfc1918_192_168" and archive_rel in STOCK_COMMENT_ONLY_RFC1918:
            # Strip pure comment lines (#...) while still scanning all active config lines
            active = b"\n".join(ln for ln in data.splitlines() if not ln.lstrip().startswith(b"#"))
            target = active
        else:
            target = data
        for m in rx.finditer(target):
            snippet = m.group(0)[:60].decode("utf-8", errors="replace")
            findings.append(f"{label}: [{name}] matched {snippet!r}")


def scan_file(path: Path, findings: list[str]) -> None:
    if path.name in SKIP_SELF_NAMES:
        return
    if path.name.endswith(".tar"):
        # Uncompressed corresponding-source container (e.g., Debian 13 .dsc + .orig.tar.* archive):
        # verify archive structure and scan metadata/text members without regex-scanning hundreds of MiB of compressed upstream tarballs.
        try:
            with tarfile.open(path, mode="r:") as tf:
                for m in tf.getmembers():
                    if not m.isfile():
                        continue
                    norm = m.name.lstrip("./")
                    if norm.endswith((".dsc", ".txt", ".md", ".tsv", ".json", ".sh", ".py")) and m.size <= 4 * 1024 * 1024:
                        f = tf.extractfile(m)
                        if f is not None:
                            scan_bytes(f"{path}!{norm}", f.read(), findings, archive_rel=norm)
        except tarfile.TarError as exc:
            findings.append(f"{path}: [tar_error] {exc}")
        return

    try:
        raw = path.read_bytes()
    except OSError as exc:
        findings.append(f"{path}: [read_error] {exc}")
        return

    if path.name.endswith(".tar.gz") or path.name.endswith(".tgz"):
        try:
            with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as tf:
                for m in tf.getmembers():
                    if m.isfile() and m.size <= 4 * 1024 * 1024:
                        f = tf.extractfile(m)
                        if f is not None:
                            scan_bytes(f"{path}!{m.name}", f.read(), findings)
        except tarfile.TarError as exc:
            findings.append(f"{path}: [tar_error] {exc}")
        return

    if path.name.endswith(".tar.zst"):
        proc = subprocess.run(["zstd", "-dc", str(path)], capture_output=True)
        if proc.returncode != 0:
            findings.append(f"{path}: [zstd_error] rc={proc.returncode}")
            return
        with tarfile.open(fileobj=io.BytesIO(proc.stdout), mode="r:") as tf:
            for m in tf.getmembers():
                if not m.isfile():
                    continue
                # Skip large ELF binaries in rootfs (/usr/bin, /usr/lib) but scan all /etc, /root, /home, /var, /usr/local
                norm = m.name.lstrip("./")
                is_config_area = norm.startswith(("etc/", "root/", "home/", "var/", "usr/local/"))
                if is_config_area and m.size <= 4 * 1024 * 1024:
                    f = tf.extractfile(m)
                    if f is not None:
                        scan_bytes(f"{path}!{norm}", f.read(), findings, archive_rel=norm)
                if norm.startswith("etc/ssh/ssh_host_") and norm.endswith("_key"):
                    findings.append(f"{path}!{norm}: [prebaked_ssh_host_key] must not exist in image")
                if norm == "etc/machine-id" and m.size > 0:
                    findings.append(f"{path}!{norm}: [nonempty_machine_id] size={m.size}")
                if norm.startswith("usr/local/") and ("/__pycache__/" in norm or norm.endswith(".pyc")):
                    findings.append(f"{path}!{norm}: [host_pycache_leak] must not ship host bytecode in overlay")
        return

    scan_bytes(str(path), raw, findings)


def scan_tree(root: Path, findings: list[str]) -> int:
    count = 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fname in sorted(filenames):
            p = Path(dirpath) / fname
            if p.is_symlink():
                continue
            count += 1
            scan_file(p, findings)
    return count


def load_extra_patterns(path: Path) -> None:
    """Optionally load local private-infrastructure regexes (one per line) without committing them."""
    for idx, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        PATTERNS.append((f"extra_pattern_{idx}", re.compile(line.encode("utf-8"))))


def main() -> int:
    ap = argparse.ArgumentParser(description="Recursive secret/privacy scanner for Naomi-Linux")
    ap.add_argument(
        "--extra-patterns-file",
        type=Path,
        default=Path(os.environ["NAOMI_EXTRA_SCAN_PATTERNS_FILE"])
        if os.environ.get("NAOMI_EXTRA_SCAN_PATTERNS_FILE")
        else None,
        help="Optional local file of extra regex patterns (one per line) to reject",
    )
    ap.add_argument("paths", nargs="+", type=Path, help="Files or directories to scan")
    args = ap.parse_args()

    if args.extra_patterns_file is not None:
        load_extra_patterns(args.extra_patterns_file)

    findings: list[str] = []
    scanned = 0
    for p in args.paths:
        if p.is_dir():
            scanned += scan_tree(p, findings)
        elif p.is_file():
            scanned += 1
            scan_file(p, findings)
        else:
            findings.append(f"{p}: [missing] path not found")

    if findings:
        print(f"SECRET_SCAN_FAIL: {len(findings)} finding(s) across {scanned} file(s):", file=sys.stderr)
        for item in findings[:100]:
            print(f"  - {item}", file=sys.stderr)
        return 1

    print(f"SECRET_SCAN_PASS: 0 findings across {scanned} file(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
