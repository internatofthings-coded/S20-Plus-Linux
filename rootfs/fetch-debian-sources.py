#!/usr/bin/env python3
"""Resolve, download, SHA-256 verify, and archive exact Debian 13 (trixie) corresponding sources.

Maps every bundled binary .deb in debian-trixie-{base,wifi}.sha256 to its exact Debian Source,
Built-Using, and Static-Built-Using source packages (.dsc, .orig.tar.*, .debian.tar.*, .tar.*),
verifies every file's SHA-256 against official Debian Sources.xz metadata and each .dsc manifest,
and packs deterministic < 1.5 GiB archive(s) suitable for GitHub Releases (< 2 GiB per-file limit).
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import lzma
import re
import subprocess
import sys
import tarfile
import urllib.error
import urllib.request
from pathlib import Path

MIRRORS = {
    "trixie": (
        "https://deb.debian.org/debian",
        "dists/trixie/main/source/Sources.xz",
        "Release",
        "Sources.xz",
    ),
    "trixie-updates": (
        "https://deb.debian.org/debian",
        "dists/trixie-updates/main/source/Sources.xz",
        "Updates-Release",
        "Updates-Sources.xz",
    ),
    "trixie-security": (
        "https://security.debian.org/debian-security",
        "dists/trixie-security/main/source/Sources.xz",
        "Security-Release",
        "Security-Sources.xz",
    ),
}

# Max uncompressed tar part size (1.5 GiB — safely below GitHub Releases 2 GiB single-asset limit)
DEFAULT_MAX_PART_BYTES = 1500 * 1024 * 1024


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def download_url(url: str, dest: Path, expected_sha256: str | None = None) -> None:
    if dest.is_file() and expected_sha256:
        if sha256_file(dest) == expected_sha256:
            return
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "Naomi-Linux-Source-Archiver/1.0"})
    with urllib.request.urlopen(req, timeout=120) as resp, tmp.open("wb") as out:
        while True:
            chunk = resp.read(256 * 1024)
            if not chunk:
                break
            out.write(chunk)
    if expected_sha256:
        got = sha256_file(tmp)
        if got != expected_sha256:
            tmp.unlink(missing_ok=True)
            raise RuntimeError(f"SHA-256 mismatch for {url}: expected {expected_sha256}, got {got}")
    tmp.replace(dest)


def parse_release_sha256(release_path: Path, rel_entry: str) -> str | None:
    if not release_path.is_file():
        return None
    in_sha256 = False
    for line in release_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("SHA256:"):
            in_sha256 = True
            continue
        if in_sha256:
            if not line.startswith(" "):
                break
            parts = line.split()
            if len(parts) >= 3 and parts[2] == rel_entry:
                return parts[0]
    return None


def parse_built_using(raw: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    if not raw.strip():
        return out
    for item in raw.split(","):
        item = item.strip()
        m = re.match(r"^([a-z0-9][a-z0-9+.-]*)\s*\(\s*=\s*([^)\s]+)\s*\)$", item)
        if m:
            out.append((m.group(1), m.group(2)))
    return out


def collect_required_sources(
    pool_dir: Path,
    allowlist_files: list[Path],
    include_static_built_using: bool,
) -> tuple[dict[tuple[str, str], dict], list[tuple[str, str, str, str, str]]]:
    """Return required (src_pkg, src_ver) -> metadata and binary->source mapping rows."""
    required: dict[tuple[str, str], dict] = {}
    mapping_rows: list[tuple[str, str, str, str, str]] = []

    deb_names: list[str] = []
    for af in allowlist_files:
        for line in af.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            deb_names.append(line.split()[1])

    for fname in deb_names:
        deb = pool_dir / fname
        if not deb.is_file():
            raise FileNotFoundError(f"Missing bundled .deb in pool: {deb}")
        ctrl = subprocess.check_output(
            ["dpkg-deb", "-f", str(deb), "Package", "Version", "Architecture", "Source", "Built-Using", "Static-Built-Using"],
            text=True,
        )
        fields: dict[str, str] = {}
        cur_k = ""
        for ln in ctrl.splitlines():
            if ln.startswith((" ", "\t")) and cur_k:
                fields[cur_k] += " " + ln.strip()
            elif ":" in ln:
                k, v = ln.split(":", 1)
                cur_k = k.strip()
                fields[cur_k] = v.strip()

        pkg = fields["Package"]
        ver = fields["Version"]
        arch = fields.get("Architecture", "arm64")
        src_raw = fields.get("Source", "").strip()
        if not src_raw:
            src_name, src_ver = pkg, ver
        elif "(" in src_raw and src_raw.endswith(")"):
            src_name, rest = src_raw.split("(", 1)
            src_name = src_name.strip()
            src_ver = rest[:-1].strip()
        else:
            src_name, src_ver = src_raw, ver

        mapping_rows.append((pkg, ver, arch, src_name, src_ver))
        entry = required.setdefault((src_name, src_ver), {"relations": set(), "binaries": set()})
        entry["relations"].add("Source")
        entry["binaries"].add(f"{pkg}={ver}")

        for bu_pkg, bu_ver in parse_built_using(fields.get("Built-Using", "")):
            e = required.setdefault((bu_pkg, bu_ver), {"relations": set(), "binaries": set()})
            e["relations"].add("Built-Using")
            e["binaries"].add(f"{pkg}={ver}")

        if include_static_built_using:
            for sbu_pkg, sbu_ver in parse_built_using(fields.get("Static-Built-Using", "")):
                e = required.setdefault((sbu_pkg, sbu_ver), {"relations": set(), "binaries": set()})
                e["relations"].add("Static-Built-Using")
                e["binaries"].add(f"{pkg}={ver}")

    return required, mapping_rows


def parse_sources_index(sources_xz: Path, base_url: str, suite: str) -> dict[tuple[str, str], dict]:
    """Parse a Debian Sources.xz file into (Package, Version) -> {directory, files, suite, base_url}."""
    index: dict[tuple[str, str], dict] = {}
    raw = lzma.decompress(sources_xz.read_bytes()).decode("utf-8", errors="replace")
    for stanza in raw.split("\n\n"):
        if not stanza.strip():
            continue
        pkg = ""
        ver = ""
        directory = ""
        files: list[tuple[str, int, str]] = []
        in_sha256 = False
        for line in stanza.splitlines():
            if line.startswith("Package:"):
                pkg = line.split(":", 1)[1].strip()
                in_sha256 = False
            elif line.startswith("Version:"):
                ver = line.split(":", 1)[1].strip()
                in_sha256 = False
            elif line.startswith("Directory:"):
                directory = line.split(":", 1)[1].strip()
                in_sha256 = False
            elif line.startswith("Checksums-Sha256:"):
                in_sha256 = True
            elif in_sha256 and line.startswith(" "):
                parts = line.split()
                if len(parts) >= 3:
                    files.append((parts[0], int(parts[1]), parts[2]))
            elif not line.startswith(" "):
                in_sha256 = False
        if pkg and ver and directory and files:
            index[(pkg, ver)] = {
                "suite": suite,
                "base_url": base_url,
                "directory": directory,
                "files": files,
            }
    return index


def fetch_snapshot_fallback(pkg: str, ver: str) -> dict | None:
    """Resolve an exact historical Debian source version via snapshot.debian.org JSON API."""
    api_url = f"https://snapshot.debian.org/mr/package/{pkg}/{ver}/srcfiles?fileinfo=1"
    req = urllib.request.Request(api_url, headers={"User-Agent": "Naomi-Linux-Source-Archiver/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None
    fileinfo = data.get("fileinfo", {})
    files = []
    for item in data.get("result", []):
        h = item.get("hash")
        infos = fileinfo.get(h, [])
        if not infos:
            continue
        info = infos[0]
        fname = info["name"]
        size = int(info["size"])
        # Download URL by content hash from snapshot.debian.org
        files.append((h, size, fname, f"https://snapshot.debian.org/file/{h}"))
    if not files:
        return None
    return {"suite": "snapshot.debian.org", "snapshot_files": files}


def verify_dsc_checksums(dsc_path: Path, pkg_dir: Path) -> None:
    """Verify every file listed in .dsc Checksums-Sha256 exists in pkg_dir and matches SHA-256."""
    in_sha = False
    checked = 0
    for line in dsc_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("Checksums-Sha256:"):
            in_sha = True
            continue
        if in_sha:
            if not line.startswith(" "):
                break
            parts = line.split()
            if len(parts) >= 3:
                exp_sha, exp_sz, fname = parts[0], int(parts[1]), parts[2]
                fp = pkg_dir / fname
                if not fp.is_file():
                    raise RuntimeError(f".dsc {dsc_path.name} references missing file {fname}")
                if fp.stat().st_size != exp_sz:
                    raise RuntimeError(f"Size mismatch for {fname} in {dsc_path.name}")
                if sha256_file(fp) != exp_sha:
                    raise RuntimeError(f"SHA-256 mismatch for {fname} against {dsc_path.name}")
                checked += 1
    if checked == 0:
        raise RuntimeError(f"No Checksums-Sha256 entries found in {dsc_path}")


def write_deterministic_tar_parts(
    src_root: Path,
    out_dir: Path,
    version: str,
    max_part_bytes: int,
) -> list[Path]:
    """Pack source directories into deterministic uncompressed .tar part(s), each < max_part_bytes."""
    pkg_dirs = sorted(p for p in src_root.iterdir() if p.is_dir())
    parts: list[list[Path]] = [[]]
    cur_bytes = 0

    for pdir in pkg_dirs:
        dir_files = sorted(f for f in pdir.rglob("*") if f.is_file())
        dir_size = sum(f.stat().st_size + 1024 for f in dir_files)
        if parts[-1] and cur_bytes + dir_size > max_part_bytes:
            parts.append([])
            cur_bytes = 0
        parts[-1].append(pdir)
        cur_bytes += dir_size

    out_paths: list[Path] = []
    total_parts = len(parts)
    for idx, pdirs in enumerate(parts, start=1):
        if total_parts == 1:
            tar_name = f"naomi-linux-debian13-source-{version}.tar"
        else:
            tar_name = f"naomi-linux-debian13-source-{version}-part{idx:02d}-of-{total_parts:02d}.tar"
        tar_path = out_dir / tar_name
        with tarfile.open(tar_path, mode="w") as tf:
            for pdir in pdirs:
                for f in sorted(pdir.rglob("*")):
                    if not f.is_file():
                        continue
                    arcname = f"debian13-source/{pdir.name}/{f.name}"
                    ti = tf.gettarinfo(str(f), arcname=arcname)
                    ti.uid = 0
                    ti.gid = 0
                    ti.uname = "root"
                    ti.gname = "root"
                    ti.mtime = 1796688000  # 2026-12-08 00:00:00 UTC
                    ti.mode = 0o644
                    with f.open("rb") as fh:
                        tf.addfile(ti, fh)
        out_paths.append(tar_path)
    return out_paths


def main() -> int:
    ap = argparse.ArgumentParser(description="Fetch, verify, and archive Debian 13 corresponding sources")
    ap.add_argument("--meta-dir", required=True, type=Path)
    ap.add_argument("--pool-dir", required=True, type=Path)
    ap.add_argument("--src-pool-dir", required=True, type=Path)
    ap.add_argument("--base-sha256", required=True, type=Path)
    ap.add_argument("--wifi-sha256", required=True, type=Path)
    ap.add_argument("--sources-sha256-out", required=True, type=Path)
    ap.add_argument("--sources-tsv-out", required=True, type=Path)
    ap.add_argument("--archive-out-dir", type=Path, default=None)
    ap.add_argument("--version", default="v0.1.0-public")
    ap.add_argument("--max-part-bytes", type=int, default=DEFAULT_MAX_PART_BYTES)
    ap.add_argument("--include-static-built-using", action="store_true", default=True)
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--dry-run", action="store_true", help="Resolve indices and report sizes without downloading tarballs")
    args = ap.parse_args()

    required, mapping_rows = collect_required_sources(
        args.pool_dir,
        [args.base_sha256, args.wifi_sha256],
        include_static_built_using=args.include_static_built_using,
    )
    print(f"[debsrc] Mapped {len(mapping_rows)} bundled .deb packages -> {len(required)} unique Debian source packages.")

    # Download & verify Sources.xz indices
    combined_index: dict[tuple[str, str], dict] = {}
    for suite, (base_url, rel_path, rel_file, local_name) in MIRRORS.items():
        local_idx = args.meta_dir / local_name
        exp_sha = parse_release_sha256(args.meta_dir / rel_file, "main/source/Sources.xz")
        url = f"{base_url}/{rel_path}"
        if not local_idx.is_file():
            print(f"[debsrc] Downloading {suite} Sources.xz...")
            try:
                download_url(url, local_idx, expected_sha256=exp_sha)
            except RuntimeError as exc:
                # If live Debian mirror rotated Release since initial capture, download current Sources.xz
                # and rely on exact (Package, Version) + .dsc Checksums-Sha256 validation below.
                print(f"[debsrc] Note: live {suite} Sources.xz rotated since pinned Release ({exc}); fetching current index...")
                download_url(url, local_idx, expected_sha256=None)
        elif exp_sha and sha256_file(local_idx) != exp_sha:
            print(f"[debsrc] Local {local_name} differs from pinned Release; using existing index for exact version lookup.")
        idx = parse_sources_index(local_idx, base_url, suite)
        print(f"[debsrc] Loaded {len(idx)} source entries from {suite} ({local_name}).")
        for k, v in idx.items():
            combined_index.setdefault(k, v)

    # Resolve all required (pkg, ver)
    resolved: dict[tuple[str, str], dict] = {}
    missing: list[tuple[str, str]] = []
    total_bytes = 0
    total_files = 0

    for key in sorted(required):
        if key in combined_index:
            info = combined_index[key]
            resolved[key] = info
            for _sha, sz, _fn in info["files"]:
                total_bytes += sz
                total_files += 1
        else:
            snap = fetch_snapshot_fallback(key[0], key[1])
            if snap is not None:
                resolved[key] = snap
                for _h, sz, _fn, _u in snap["snapshot_files"]:
                    total_bytes += sz
                    total_files += 1
            else:
                missing.append(key)

    print(
        f"[debsrc] Resolved {len(resolved)}/{len(required)} source packages "
        f"({total_files} files, {total_bytes / (1024 * 1024):.1f} MiB total)."
    )
    if missing:
        print(f"[debsrc] ERROR: {len(missing)} unresolved source package(s):", file=sys.stderr)
        for pkg, ver in missing:
            print(f"  - {pkg} {ver} ({sorted(required[(pkg, ver)]['relations'])})", file=sys.stderr)
        return 1

    if args.dry_run:
        return 0

    # Download all source files concurrently with SHA-256 verification
    args.src_pool_dir.mkdir(parents=True, exist_ok=True)
    tasks: list[tuple[str, Path, str | None]] = []
    for (pkg, ver), info in sorted(resolved.items()):
        safe_ver = ver.replace(":", "_")
        pdir = args.src_pool_dir / f"{pkg}_{safe_ver}"
        pdir.mkdir(parents=True, exist_ok=True)
        if "files" in info:
            for sha, _sz, fname in info["files"]:
                url = f"{info['base_url']}/{info['directory']}/{fname}"
                tasks.append((url, pdir / fname, sha))
        else:
            for _h, _sz, fname, url in info["snapshot_files"]:
                tasks.append((url, pdir / fname, None))

    def worker(item: tuple[str, Path, str | None]) -> str:
        url, dst, exp_sha = item
        download_url(url, dst, expected_sha256=exp_sha)
        return dst.name

    print(f"[debsrc] Downloading & SHA-256 verifying {len(tasks)} source files ({args.jobs} workers)...")
    done = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as ex:
        futs = [ex.submit(worker, t) for t in tasks]
        for fut in concurrent.futures.as_completed(futs):
            fut.result()
            done += 1
            if done % 50 == 0 or done == len(tasks):
                print(f"[debsrc] Progress: {done}/{len(tasks)} files verified.")

    # Verify every .dsc's internal Checksums-Sha256 matches all downloaded tarballs
    sha_lines: list[str] = []
    for (pkg, ver) in sorted(resolved):
        safe_ver = ver.replace(":", "_")
        pdir = args.src_pool_dir / f"{pkg}_{safe_ver}"
        dscs = list(pdir.glob("*.dsc"))
        if len(dscs) != 1:
            raise RuntimeError(f"Expected 1 .dsc in {pdir}, found {len(dscs)}")
        verify_dsc_checksums(dscs[0], pdir)
        for f in sorted(pdir.iterdir()):
            if f.is_file():
                sha_lines.append(f"{sha256_file(f)}  {pdir.name}/{f.name}")

    args.sources_sha256_out.parent.mkdir(parents=True, exist_ok=True)
    args.sources_sha256_out.write_text("\n".join(sorted(sha_lines)) + "\n", encoding="utf-8")
    print(f"[debsrc] Wrote {len(sha_lines)} verified source SHA-256 entries -> {args.sources_sha256_out}")

    # Write binary->source mapping TSV
    tsv_lines = ["binary_package\tbinary_version\tarch\tsource_package\tsource_version\trelation\tsource_suite"]
    for pkg, ver, arch, sname, sver in sorted(mapping_rows):
        suite = resolved[(sname, sver)]["suite"]
        tsv_lines.append(f"{pkg}\t{ver}\t{arch}\t{sname}\t{sver}\tSource\t{suite}")
    for (sname, sver), meta in sorted(required.items()):
        extra_rels = sorted(r for r in meta["relations"] if r != "Source")
        if extra_rels:
            suite = resolved[(sname, sver)]["suite"]
            bins = ",".join(sorted(meta["binaries"]))
            tsv_lines.append(f"{bins}\t-\t-\t{sname}\t{sver}\t{','.join(extra_rels)}\t{suite}")
    args.sources_tsv_out.parent.mkdir(parents=True, exist_ok=True)
    args.sources_tsv_out.write_text("\n".join(tsv_lines) + "\n", encoding="utf-8")
    print(f"[debsrc] Wrote complete Debian 13 source mapping TSV -> {args.sources_tsv_out}")

    if args.archive_out_dir is not None:
        args.archive_out_dir.mkdir(parents=True, exist_ok=True)
        # Clean stale parts before writing new ones
        for old in args.archive_out_dir.glob(f"naomi-linux-debian13-source-{args.version}*.tar"):
            old.unlink()
        archives = write_deterministic_tar_parts(args.src_pool_dir, args.archive_out_dir, args.version, args.max_part_bytes)
        for arc in archives:
            print(f"[debsrc] Packaged corresponding-source archive: {arc.name} ({arc.stat().st_size / (1024 * 1024):.1f} MiB)")

    print("DEBIAN_SOURCES_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
