#!/usr/bin/env python3
"""Build a clean, key-free ARM64 USB recovery initramfs (cpio) from verified Debian 13 .debs.

Includes:
  - Minimal Debian 13 ARM64 userspace (dash, mount, blkid, mkfs.ext4, tar, zstd, sha256sum, ip, bash)
  - Recovery USB gadget setup helper & /usr/local/sbin/naomi-recovery-attest
  - Zero pre-baked private keys or personal credentials (recovery SSH host/attestation keys
    are injected only at signed production release assembly by the administrator).
"""
from __future__ import annotations

import argparse
import gzip
import io
import lzma
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

RECOVERY_PKGS = [
    "libc6",
    "libblkid1",
    "libmount1",
    "libsmartcols1",
    "libselinux1",
    "libpcre2-8-0",
    "libcap2",
    "libacl1",
    "libattr1",
    "libgmp10",
    "libcrypt1",
    "libtinfo6",
    "libext2fs2t64",
    "libcom-err2",
    "libe2p2",
    "libuuid1",
    "libzstd1",
    "libmnl0",
    "libelf1t64",
    "libbpf1",
    "dash",
    "bash",
    "mount",
    "util-linux",
    "coreutils",
    "e2fsprogs",
    "tar",
    "zstd",
    "iproute2",
    "grep",
    "sed",
    "mawk",
]

BIN_KEEP = {
    "dash", "bash", "mount", "umount", "blkid", "mkfs.ext4", "mke2fs", "e2fsck",
    "tar", "zstd", "ip", "grep", "sed", "mawk", "awk", "sha256sum", "base64",
    "cat", "mkdir", "sleep", "head", "printf", "sync", "ls", "cp", "rm", "mv",
    "ln", "chmod", "chown", "touch", "rmdir", "env", "tee", "wc", "chroot", "install",
}

RECOVERY_INIT = """#!/bin/sh
# Naomi Linux Public Edition — Clean USB Recovery Initramfs
# Zero pre-baked personal keys; configures USB gadget recovery & emergency console.
set -eu
export PATH=/usr/sbin:/usr/bin:/sbin:/bin

mount -t proc proc /proc 2>/dev/null || true
mount -t sysfs sysfs /sys 2>/dev/null || true
mount -t devtmpfs devtmpfs /dev 2>/dev/null || true
mkdir -p /dev/pts /run /tmp /mnt/naomi
mount -t devpts devpts /dev/pts 2>/dev/null || true

printf '\\n=== NAOMI LINUX USB RECOVERY ENVIRONMENT ===\\n'
if [ -x /usr/local/sbin/naomi-usb-gadget.sh ]; then
    /usr/local/sbin/naomi-usb-gadget.sh start || true
fi
if [ -d /sys/class/net/usb0 ]; then
    ip link set usb0 up 2>/dev/null || true
    ip addr add 172.16.42.1/24 dev usb0 2>/dev/null || true
fi
printf 'Recovery ready. USB interface usb0=172.16.42.1/24 (when UDC attached).\\n'
exec /bin/sh
"""


def find_deb(pool: Path, pkg: str) -> Path | None:
    matches = sorted(pool.glob(f"{pkg}_*_arm64.deb"))
    if not matches:
        matches = sorted(pool.glob(f"{pkg}_*_all.deb"))
    return matches[0] if matches else None


def extract_deb_data(deb: Path) -> bytes:
    members = subprocess.check_output(["ar", "t", str(deb)]).decode().splitlines()
    for name in members:
        if name == "data.tar.xz":
            return lzma.decompress(subprocess.check_output(["ar", "p", str(deb), name]))
        if name == "data.tar.zst":
            return subprocess.check_output(["zstd", "-dc"], input=subprocess.check_output(["ar", "p", str(deb), name]))
    raise RuntimeError(f"Unsupported data.tar in {deb}: {members}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Build clean ARM64 USB recovery initramfs")
    ap.add_argument("--debian-pool", required=True, type=Path)
    ap.add_argument("--attest-script", required=True, type=Path)
    ap.add_argument("--usb-gadget-script", required=True, type=Path)
    ap.add_argument("--version", required=True)
    ap.add_argument("--output", required=True, type=Path)
    args = ap.parse_args()

    with tempfile.TemporaryDirectory(prefix="naomi-rec-initramfs.") as td:
        stage = Path(td) / "root"
        (stage / "usr/bin").mkdir(parents=True)
        (stage / "usr/sbin").mkdir(parents=True)
        (stage / "usr/lib/aarch64-linux-gnu").mkdir(parents=True)
        (stage / "usr/local/sbin").mkdir(parents=True)
        (stage / "etc/naomi-recovery").mkdir(parents=True)
        for link, tgt in (("bin", "usr/bin"), ("sbin", "usr/sbin"), ("lib", "usr/lib")):
            (stage / link).symlink_to(tgt)

        for pkg in RECOVERY_PKGS:
            deb = find_deb(args.debian_pool, pkg)
            if deb is None:
                continue
            data = extract_deb_data(deb)
            with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as tf:
                for m in tf.getmembers():
                    name = m.name.lstrip("./")
                    if not name:
                        continue
                    for pfx in ("lib/", "bin/", "sbin/"):
                        if name.startswith(pfx):
                            name = "usr/" + name
                            break
                    if "/gconv/" in name or "/audit/" in name or name.endswith((".a", ".o")):
                        continue
                    keep = (
                        name.startswith("usr/lib/aarch64-linux-gnu/")
                        or name.startswith("usr/lib/ld-linux")
                        or (name.startswith(("usr/bin/", "usr/sbin/")) and Path(name).name in BIN_KEEP)
                    )
                    if not keep:
                        continue
                    dst = stage / name
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    if dst.exists() or dst.is_symlink():
                        dst.unlink()
                    if m.issym():
                        dst.symlink_to(m.linkname)
                    elif m.isfile():
                        f = tf.extractfile(m)
                        if f is not None:
                            dst.write_bytes(f.read())
                            dst.chmod(m.mode & 0o777)

        sh_link = stage / "usr/bin/sh"
        if sh_link.exists() or sh_link.is_symlink():
            sh_link.unlink()
        sh_link.symlink_to("dash")

        # Install recovery helper scripts (zero keys)
        att_dst = stage / "usr/local/sbin/naomi-recovery-attest"
        att_dst.write_bytes(args.attest_script.read_bytes())
        att_dst.chmod(0o755)
        usb_dst = stage / "usr/local/sbin/naomi-usb-gadget.sh"
        usb_dst.write_bytes(args.usb_gadget_script.read_bytes())
        usb_dst.chmod(0o755)
        (stage / "etc/naomi-recovery/version").write_text(args.version + "\n", encoding="utf-8")

        init_p = stage / "init"
        init_p.write_text(RECOVERY_INIT, encoding="utf-8")
        init_p.chmod(0o755)

        for d in ("dev", "proc", "sys", "mnt/naomi", "run", "tmp"):
            (stage / d).mkdir(parents=True, exist_ok=True)

        files = sorted(str(p.relative_to(stage)) for p in stage.rglob("*"))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        proc = subprocess.run(
            ["cpio", "-o", "-H", "newc", "--owner", "0:0", "--reproducible"],
            cwd=str(stage),
            input=("\n".join(files) + "\n").encode(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
        )
        args.output.write_bytes(gzip.compress(proc.stdout, compresslevel=9, mtime=0))

    print(f"Built clean recovery initramfs: {args.output} ({args.output.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
