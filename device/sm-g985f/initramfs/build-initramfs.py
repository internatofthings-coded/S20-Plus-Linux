#!/usr/bin/env python3
"""Build a clean, reproducible ARM64 initramfs (cpio) from verified Debian 13 .deb packages.

Zero proprietary blobs, zero personal keys, zero host root privileges required.
"""
from __future__ import annotations

import argparse
import gzip
import io
import lzma
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

PKGS_NEEDED = [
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
    "dash",
    "mount",
    "util-linux",
    "coreutils",
]

BIN_KEEP = {
    "dash", "mount", "umount", "blkid", "switch_root",
    "cat", "mkdir", "sleep", "head", "printf", "sync",
    "ls", "cp", "rm", "mv", "ln", "chmod", "chown", "touch", "rmdir", "env", "tee", "wc", "chroot",
}


def find_deb(pool: Path, pkg: str) -> Path:
    matches = sorted(pool.glob(f"{pkg}_*_arm64.deb"))
    if not matches:
        matches = sorted(pool.glob(f"{pkg}_*_all.deb"))
    if not matches:
        raise FileNotFoundError(f"Package '{pkg}' not found in {pool}")
    return matches[0]


def extract_deb_data(deb: Path) -> bytes:
    members = subprocess.check_output(["ar", "t", str(deb)]).decode().splitlines()
    for name in members:
        if name == "data.tar.xz":
            raw = subprocess.check_output(["ar", "p", str(deb), name])
            return lzma.decompress(raw)
        if name == "data.tar.zst":
            raw = subprocess.check_output(["ar", "p", str(deb), name])
            return subprocess.check_output(["zstd", "-dc"], input=raw)
    raise RuntimeError(f"Unsupported data.tar format in {deb}: {members}")


def populate_tree(pool: Path, out_dir: Path, init_script: Path, extra_pkgs: list[str] | None = None) -> None:
    (out_dir / "usr" / "bin").mkdir(parents=True, exist_ok=True)
    (out_dir / "usr" / "sbin").mkdir(parents=True, exist_ok=True)
    (out_dir / "usr" / "lib" / "aarch64-linux-gnu").mkdir(parents=True, exist_ok=True)
    for link, target in (("bin", "usr/bin"), ("sbin", "usr/sbin"), ("lib", "usr/lib")):
        p = out_dir / link
        if not p.exists() and not p.is_symlink():
            p.symlink_to(target)

    pkgs = list(PKGS_NEEDED)
    if extra_pkgs:
        pkgs.extend(extra_pkgs)

    for pkg in pkgs:
        deb = find_deb(pool, pkg)
        data = extract_deb_data(deb)
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as tf:
            for m in tf.getmembers():
                name = m.name.lstrip("./")
                if not name:
                    continue
                if name.startswith("lib/"):
                    name = "usr/" + name
                elif name.startswith("bin/"):
                    name = "usr/" + name
                elif name.startswith("sbin/"):
                    name = "usr/" + name

                if "/gconv/" in name or "/audit/" in name or name.endswith((".a", ".o")):
                    continue
                keep = False
                if name.startswith("usr/lib/aarch64-linux-gnu/") or name.startswith("usr/lib/ld-linux"):
                    keep = True
                elif name.startswith(("usr/bin/", "usr/sbin/")) and Path(name).name in BIN_KEEP:
                    keep = True
                elif extra_pkgs and name.startswith(("usr/bin/", "usr/sbin/")) and Path(name).name in {"tar", "grep", "sed", "gzip", "gunzip"}:
                    keep = True

                if not keep:
                    continue
                dst = out_dir / name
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

    # Symlink /usr/bin/sh -> dash
    sh_link = out_dir / "usr" / "bin" / "sh"
    if sh_link.exists() or sh_link.is_symlink():
        sh_link.unlink()
    sh_link.symlink_to("dash")

    # Install /init
    dst_init = out_dir / "init"
    dst_init.write_bytes(init_script.read_bytes())
    dst_init.chmod(0o755)

    for d in ("dev", "proc", "sys", "mnt/root", "mnt/stage", "mnt/out", "run", "tmp"):
        (out_dir / d).mkdir(parents=True, exist_ok=True)


def build_cpio(stage_dir: Path, out_cpio: Path) -> None:
    files = sorted(
        str(p.relative_to(stage_dir))
        for p in stage_dir.rglob("*")
    )
    filelist = "\n".join(files) + "\n"
    out_cpio.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        ["cpio", "-o", "-H", "newc", "--owner", "0:0", "--reproducible"],
        cwd=str(stage_dir),
        input=filelist.encode(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=True,
    )
    out_cpio.write_bytes(gzip.compress(proc.stdout, compresslevel=9, mtime=0))


def main() -> int:
    ap = argparse.ArgumentParser(description="Build clean ARM64 initramfs from Debian 13 .deb pool")
    ap.add_argument("--debian-pool", required=True, type=Path)
    ap.add_argument("--init-script", required=True, type=Path)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--for-qemu-builder", action="store_true", help="Include tar/grep/sed and static poweroff helper")
    args = ap.parse_args()

    with tempfile.TemporaryDirectory(prefix="naomi-initramfs.") as tmp:
        stage = Path(tmp) / "root"
        stage.mkdir()
        extra = ["tar", "grep", "sed", "gzip"] if args.for_qemu_builder else None
        populate_tree(args.debian_pool, stage, args.init_script, extra_pkgs=extra)

        if args.for_qemu_builder:
            # Compile freestanding ARM64 poweroff binary (no cross-libc sysroot required):
            # calls AArch64 syscalls sync(81), reboot(142, MAGIC1, MAGIC2, POWER_OFF, 0), exit(93).
            src = Path(tmp) / "poweroff.S"
            src.write_text(
                ".global _start\n"
                ".text\n"
                "_start:\n"
                "    mov x8, #81\n"            # __NR_sync
                "    svc #0\n"
                "    ldr x0, =0xfee1dead\n"    # LINUX_REBOOT_MAGIC1
                "    ldr x1, =0x28121969\n"    # LINUX_REBOOT_MAGIC2
                "    ldr x2, =0x4321fedc\n"    # LINUX_REBOOT_CMD_POWER_OFF
                "    mov x3, #0\n"
                "    mov x8, #142\n"           # __NR_reboot
                "    svc #0\n"
                "    mov x0, #0\n"
                "    mov x8, #93\n"            # __NR_exit
                "    svc #0\n",
                encoding="utf-8",
            )
            subprocess.run(
                [
                    "aarch64-linux-gnu-gcc",
                    "-nostdlib",
                    "-static",
                    "-Wl,-e,_start",
                    "-o",
                    str(stage / "usr" / "sbin" / "poweroff"),
                    str(src),
                ],
                check=True,
            )

        build_cpio(stage, args.output)
    print(f"Built clean initramfs: {args.output} ({args.output.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
