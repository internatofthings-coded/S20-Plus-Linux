#!/usr/bin/env python3
"""Resolve, download, and SHA-256 verify official Debian 13 (trixie) ARM64 packages.

Chains package SHA-256 verification directly to Debian's Release metadata,
generates canonical allowlists (debian-trixie-base.sha256, debian-trixie-wifi.sha256),
constructs a clean bootstrap-stage1.tar from verified essential/base .debs, and
optionally extracts a minimal ARM64 libc sysroot for cross-compiling userspace shims.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import lzma
import os
import re
import subprocess
import sys
import tarfile
import urllib.request
from pathlib import Path

BASE_SEEDS = [
    # Debian 13 essential + required base
    "base-files",
    "base-passwd",
    "bash",
    "bsdutils",
    "coreutils",
    "dash",
    "debconf",
    "debianutils",
    "diffutils",
    "dpkg",
    "findutils",
    "grep",
    "gzip",
    "hostname",
    "init-system-helpers",
    "libc-bin",
    "login",
    "mawk",
    "mount",
    "ncurses-base",
    "ncurses-bin",
    "passwd",
    "perl-base",
    "sed",
    "sysvinit-utils",
    "tar",
    "util-linux",
    "zstd",
    "xz-utils",
    # Systemd, udev, storage, APT, networking, security
    "systemd",
    "systemd-sysv",
    "systemd-timesyncd",
    "udev",
    "dbus",
    "kmod",
    "e2fsprogs",
    "apt",
    "ca-certificates",
    "debian-archive-keyring",
    "adduser",
    "sudo",
    "openssh-server",
    "openssh-client",
    "iproute2",
    "iputils-ping",
    "netbase",
    "nftables",
    "procps",
    "less",
    "nano",
    "python3-minimal",
    "python3",
    # Phase D terminal/display & USB recovery utilities
    "kbd",
    "console-setup-linux",
    "fbset",
    "usbutils",
]

WIFI_SEEDS = [
    "wpasupplicant",
    "iw",
    "rfkill",
    "wireless-regdb",
]

SYSROOT_SEEDS = [
    "libc6",
    "libc6-dev",
    "linux-libc-dev",
    "libgcc-s1",
]

# Preferred concrete providers for common virtual/alternative packages
ALT_PREFERENCE = {
    "awk": "mawk",
    "debconf-2.0": "debconf",
    "default-dbus-system-bus": "dbus",
    "dbus-system-bus": "dbus",
    "default-logind": "systemd",
    "logind": "systemd",
    "linux-initramfs-tool": "",
    "mail-transport-agent": "",
    "cron-daemon": "",
    "polkitd": "",
    "systemd-resolved": "",
    "pinentry": "",
    "editor": "nano",
    "pager": "less",
    "kbd": "kbd",
    "console-tools": "kbd",
    "udev": "udev",
    "makedev": "udev",
    "libncursesw6": "libncursesw6",
    "libtinfo6": "libtinfo6",
    "openssh-client": "openssh-client",
    "libc6": "libc6",
    "zlib1g": "zlib1g",
    "libz1": "zlib1g",
    "libssl3t64": "libssl3t64",
    "libcrypt1": "libcrypt1",
    "libpam-runtime": "libpam-runtime",
    "libpam-modules": "libpam-modules",
    "python3": "python3",
    "python3:any": "python3",
    "perl:any": "perl-base",
    "sensible-utils": "sensible-utils",
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def parse_release_sha256(release_path: Path) -> dict[str, str]:
    sums: dict[str, str] = {}
    in_sha256 = False
    for line in release_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("SHA256:"):
            in_sha256 = True
            continue
        if in_sha256:
            if not line.startswith(" "):
                break
            parts = line.split()
            if len(parts) == 3:
                sums[parts[2]] = parts[0]
    return sums


def parse_ver_key(ver: str) -> tuple:
    """Best-effort dpkg version comparator using dpkg --compare-versions fallback."""
    return (ver,)


def ver_gt(v1: str, v2: str) -> bool:
    if v1 == v2:
        return False
    r = subprocess.run(["dpkg", "--compare-versions", v1, "gt", v2])
    return r.returncode == 0


def load_indices(meta_dir: Path) -> tuple[dict[str, dict], dict[str, list[str]]]:
    sources = [
        ("Release", "Packages.xz", "main/binary-arm64/Packages.xz", "https://deb.debian.org/debian"),
        ("Release", "Packages-all.xz", "main/binary-all/Packages.xz", "https://deb.debian.org/debian"),
        ("Updates-Release", "Updates-Packages.xz", "main/binary-arm64/Packages.xz", "https://deb.debian.org/debian"),
        ("Updates-Release", "Updates-Packages-all.xz", "main/binary-all/Packages.xz", "https://deb.debian.org/debian"),
        ("Security-Release", "Security-Packages.xz", "main/binary-arm64/Packages.xz", "https://security.debian.org/debian-security"),
        ("Security-Release", "Security-Packages-all.xz", "main/binary-all/Packages.xz", "https://security.debian.org/debian-security"),
    ]
    pkgs: dict[str, dict] = {}
    provides_map: dict[str, list[str]] = {}

    for rel_name, pkg_file, rel_key, base_url in sources:
        rel_path = meta_dir / rel_name
        p_path = meta_dir / pkg_file
        if not rel_path.is_file() or not p_path.is_file():
            sys.exit(f"Missing Debian metadata file: {rel_path} or {p_path}")
        rel_sums = parse_release_sha256(rel_path)
        expected = rel_sums.get(rel_key)
        actual = sha256_file(p_path)
        if not expected or actual != expected:
            sys.exit(f"SHA-256 verification FAILED for {pkg_file} against {rel_name}: got {actual}, expected {expected}")

        raw = lzma.decompress(p_path.read_bytes()).decode("utf-8", errors="replace")
        for stanza in raw.strip().split("\n\n"):
            d: dict[str, str] = {}
            for line in stanza.splitlines():
                if ": " in line and not line[0].isspace():
                    k, v = line.split(": ", 1)
                    d[k] = v
            name = d.get("Package")
            if not name:
                continue
            d["_base_url"] = base_url
            if name not in pkgs or ver_gt(d.get("Version", "0"), pkgs[name].get("Version", "0")):
                pkgs[name] = d
            for prov in d.get("Provides", "").split(","):
                toks = prov.strip().split()
                if not toks:
                    continue
                pname = toks[0].split(":")[0]
                if pname:
                    provides_map.setdefault(pname, [])
                    if name not in provides_map[pname]:
                        provides_map[pname].append(name)

    return pkgs, provides_map


def parse_dep_groups(dep_str: str) -> list[list[str]]:
    groups: list[list[str]] = []
    if not dep_str.strip():
        return groups
    for raw_grp in dep_str.split(","):
        alts: list[str] = []
        for raw_alt in raw_grp.split("|"):
            tok = raw_alt.strip()
            if not tok:
                continue
            name = tok.split()[0].split(":")[0]
            if name:
                alts.append(name)
        if alts:
            groups.append(alts)
    return groups


def resolve_closure(seeds: list[str], pkgs: dict[str, dict], provides_map: dict[str, list[str]]) -> set[str]:
    resolved: set[str] = set()
    queue = list(seeds)

    while queue:
        pkg = queue.pop(0)
        if pkg in resolved:
            continue
        if pkg not in pkgs:
            sys.exit(f"Package not found in verified Debian 13 indices: {pkg}")
        resolved.add(pkg)
        meta = pkgs[pkg]
        for field in ("Pre-Depends", "Depends"):
            for alts in parse_dep_groups(meta.get(field, "")):
                # Already satisfied?
                satisfied = False
                for a in alts:
                    if a in resolved:
                        satisfied = True
                        break
                    for provider in provides_map.get(a, []):
                        if provider in resolved:
                            satisfied = True
                            break
                    if satisfied:
                        break
                if satisfied:
                    continue

                chosen = None
                for a in alts:
                    pref = ALT_PREFERENCE.get(a)
                    if pref and pref in pkgs:
                        chosen = pref
                        break
                if not chosen:
                    for a in alts:
                        if a in pkgs:
                            chosen = a
                            break
                if not chosen:
                    for a in alts:
                        provs = provides_map.get(a, [])
                        if provs:
                            chosen = provs[0]
                            break
                if not chosen:
                    sys.exit(f"Could not resolve dependency {alts} for {pkg}")
                if chosen not in resolved:
                    queue.append(chosen)

    return resolved


def download_and_verify(pkg_names: set[str], pkgs: dict[str, dict], out_dir: Path) -> list[tuple[str, str]]:
    out_dir.mkdir(parents=True, exist_ok=True)
    entries: list[tuple[str, str]] = []
    for name in sorted(pkg_names):
        meta = pkgs[name]
        rel_fn = meta["Filename"]
        fname = Path(rel_fn).name
        exp_sha = meta["SHA256"]
        url = f"{meta['_base_url']}/{rel_fn}"
        dst = out_dir / fname
        if dst.is_file() and sha256_file(dst) == exp_sha:
            entries.append((exp_sha, fname))
            continue
        tmp = dst.with_suffix(".deb.tmp")
        urllib.request.urlretrieve(url, tmp)
        got_sha = sha256_file(tmp)
        if got_sha != exp_sha:
            tmp.unlink(missing_ok=True)
            sys.exit(f"SHA-256 mismatch downloading {url}: got {got_sha}, expected {exp_sha}")
        tmp.replace(dst)
        entries.append((exp_sha, fname))
    entries.sort(key=lambda x: x[1])
    return entries


def extract_deb_data(deb: Path) -> bytes:
    members = subprocess.check_output(["ar", "t", str(deb)]).decode().splitlines()
    for name in members:
        if name == "data.tar.xz":
            return lzma.decompress(subprocess.check_output(["ar", "p", str(deb), name]))
        if name == "data.tar.zst":
            return subprocess.check_output(["zstd", "-dc"], input=subprocess.check_output(["ar", "p", str(deb), name]))
        if name == "data.tar.gz":
            import gzip
            return gzip.decompress(subprocess.check_output(["ar", "p", str(deb), name]))
    raise RuntimeError(f"Unsupported data.tar in {deb}: {members}")


def build_stage1_tar(pool_dir: Path, base_entries: list[tuple[str, str]], out_tar: Path) -> None:
    """Construct a clean Debian 13 usrmerged stage-1 bootstrap tarball from verified .debs."""
    out_tar.parent.mkdir(parents=True, exist_ok=True)
    seen_paths: set[str] = set()
    with tarfile.open(out_tar, "w") as out_tf:
        # Ensure usrmerge directory structure and root symlinks exist first
        for d in ("usr", "usr/bin", "usr/sbin", "usr/lib", "etc", "var", "run", "tmp", "proc", "sys", "dev"):
            ti = tarfile.TarInfo(name=d)
            ti.type = tarfile.DIRTYPE
            ti.mode = 0o1777 if d == "tmp" else 0o755
            ti.uid = 0
            ti.gid = 0
            out_tf.addfile(ti)
            seen_paths.add(d)
        for link_name, target in (("bin", "usr/bin"), ("sbin", "usr/sbin"), ("lib", "usr/lib")):
            ti = tarfile.TarInfo(name=link_name)
            ti.type = tarfile.SYMTYPE
            ti.linkname = target
            ti.mode = 0o777
            ti.uid = 0
            ti.gid = 0
            out_tf.addfile(ti)
            seen_paths.add(link_name)

        # Unpack core tools needed to run `chroot /mnt/root dpkg --unpack && --configure -a`
        stage1_prefixes = (
            "base-files_", "base-passwd_", "bash_", "coreutils_", "dash_",
            "debianutils_", "diffutils_", "dpkg_", "findutils_", "grep_",
            "gzip_", "libc-bin_", "libc6_", "libacl1_", "libattr1_",
            "libaudit", "libblkid1_", "libbz2-", "libcap2_", "libcrypt1_",
            "libdb5.3", "libgcc-s1_", "libgmp10_", "liblzma5_", "libmd0_",
            "libmount1_", "libncurses", "libpam", "libpcre2-8-0_",
            "libselinux1_", "libsepol2_", "libsmartcols1_", "libsystemd0_",
            "libtinfo6_", "libudev1_", "libuuid1_", "libzstd1_", "mawk_",
            "mount_", "ncurses-", "perl-base_", "sed_", "tar_", "util-linux_",
            "xz-utils_", "zlib1g_", "zstd_",
        )
        for _, fname in base_entries:
            if not fname.startswith(stage1_prefixes):
                continue
            raw_tar = extract_deb_data(pool_dir / fname)
            with tarfile.open(fileobj=io.BytesIO(raw_tar), mode="r:") as src_tf:
                for m in src_tf.getmembers():
                    norm = m.name.lstrip("./")
                    if not norm or norm in ("bin", "sbin", "lib"):
                        continue
                    for pfx in ("bin/", "sbin/", "lib/"):
                        if norm.startswith(pfx):
                            norm = "usr/" + norm
                            break
                    if m.isdir() and norm in seen_paths:
                        continue
                    # Avoid duplicate non-directory entries
                    if norm in seen_paths:
                        continue
                    seen_paths.add(norm)
                    new_m = tarfile.TarInfo(name=norm)
                    new_m.mode = m.mode
                    new_m.uid = 0
                    new_m.gid = 0
                    new_m.size = m.size if m.isfile() else 0
                    new_m.type = m.type
                    new_m.linkname = m.linkname
                    if m.isfile():
                        fobj = src_tf.extractfile(m)
                        if fobj is not None:
                            out_tf.addfile(new_m, fobj)
                    elif m.isdir() or m.issym() or m.islnk():
                        out_tf.addfile(new_m)

        # Ensure /usr/bin/sh -> dash exists for chroot scripts
        if "usr/bin/sh" not in seen_paths:
            ti = tarfile.TarInfo(name="usr/bin/sh")
            ti.type = tarfile.SYMTYPE
            ti.linkname = "dash"
            ti.mode = 0o777
            out_tf.addfile(ti)

    print(f"[debian-pool] Built clean stage-1 bootstrap tarball: {out_tar} ({out_tar.stat().st_size} bytes)")


def build_arm64_sysroot(pool_dir: Path, sysroot_entries: list[tuple[str, str]], out_sysroot: Path) -> None:
    out_sysroot.mkdir(parents=True, exist_ok=True)
    for _, fname in sysroot_entries:
        raw_tar = extract_deb_data(pool_dir / fname)
        with tarfile.open(fileobj=io.BytesIO(raw_tar), mode="r:") as tf:
            for m in tf.getmembers():
                norm = m.name.lstrip("./")
                if not norm:
                    continue
                dst = out_sysroot / norm
                if m.isdir():
                    dst.mkdir(parents=True, exist_ok=True)
                elif m.issym():
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    if dst.exists() or dst.is_symlink():
                        dst.unlink()
                    dst.symlink_to(m.linkname)
                elif m.isfile():
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    fobj = tf.extractfile(m)
                    if fobj is not None:
                        dst.write_bytes(fobj.read())
                        dst.chmod(m.mode & 0o777)
    # Fix absolute linker script paths inside usr/lib/aarch64-linux-gnu/libc.so for --sysroot
    for ld_script in (out_sysroot / "usr/lib/aarch64-linux-gnu/libc.so",):
        if ld_script.is_file():
            txt = ld_script.read_text(encoding="utf-8", errors="ignore")
            if "GROUP (" in txt:
                txt = txt.replace("/lib/aarch64-linux-gnu/", "/usr/lib/aarch64-linux-gnu/")
                ld_script.write_text(txt, encoding="utf-8")
    print(f"[debian-pool] Built ARM64 cross-compile sysroot: {out_sysroot}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Resolve & download verified Debian 13 ARM64 package pool")
    ap.add_argument("--meta-dir", required=True, type=Path)
    ap.add_argument("--pool-dir", required=True, type=Path)
    ap.add_argument("--base-sha256", required=True, type=Path)
    ap.add_argument("--wifi-sha256", required=True, type=Path)
    ap.add_argument("--bootstrap-tar", required=True, type=Path)
    ap.add_argument("--sysroot-dir", type=Path, default=None)
    ap.add_argument("--resolve-only", action="store_true")
    args = ap.parse_args()

    pkgs, provides_map = load_indices(args.meta_dir)
    base_set = resolve_closure(BASE_SEEDS, pkgs, provides_map)
    full_wifi_set = resolve_closure(BASE_SEEDS + WIFI_SEEDS, pkgs, provides_map)
    wifi_only_set = full_wifi_set - base_set
    sysroot_set = resolve_closure(SYSROOT_SEEDS, pkgs, provides_map) if args.sysroot_dir else set()

    print(f"[debian-pool] Verified Debian 13 metadata; resolved {len(base_set)} base + {len(wifi_only_set)} wifi packages.")
    if args.resolve_only:
        print("Base:", ", ".join(sorted(base_set)))
        print("Wi-Fi:", ", ".join(sorted(wifi_only_set)))
        return 0

    base_entries = download_and_verify(base_set, pkgs, args.pool_dir)
    wifi_entries = download_and_verify(wifi_only_set, pkgs, args.pool_dir)

    args.base_sha256.write_text("".join(f"{h}  {fn}\n" for h, fn in base_entries), encoding="utf-8")
    args.wifi_sha256.write_text("".join(f"{h}  {fn}\n" for h, fn in wifi_entries), encoding="utf-8")
    print(f"[debian-pool] Wrote {args.base_sha256} ({len(base_entries)} pkgs) and {args.wifi_sha256} ({len(wifi_entries)} pkgs)")

    build_stage1_tar(args.pool_dir, base_entries, args.bootstrap_tar)

    if args.sysroot_dir:
        sysroot_pool = args.pool_dir.parent / "arm64-sysroot-debs"
        sysroot_entries = download_and_verify(sysroot_set, pkgs, sysroot_pool)
        build_arm64_sysroot(sysroot_pool, sysroot_entries, args.sysroot_dir)

    return 0


if __name__ == "__main__":
    sys.exit(main())
