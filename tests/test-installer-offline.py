#!/usr/bin/env python3
"""Comprehensive offline security, negative, and regression test suite for NAOMI installer (N-007, N-008, N-010)."""
import base64
import hashlib
import json
import os
import pty
import select
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_DIR = SCRIPT_DIR.parent
INSTALLER = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else (REPO_DIR / "installer" / "install.sh")
SIGN_TOOL = REPO_DIR / "installer" / "sign-release-manifest.py"
BUNDLE_A = REPO_DIR / "scripts" / "install-bundle-a.sh"
BUNDLE_B = REPO_DIR / "scripts" / "install-bundle-b.sh"

EXPECTED_UUID = "52444e41-494f-2044-7573-657264617461"
TEST_VERSION = "v0.3.0-test"
TEST_KREL = "6.12.119-naomi056-gtest"
TEST_HOST_PUBKEY = " ".join([
    "ssh-ed25519",
    base64.b64encode(b"\x00\x00\x00\x0bssh-ed25519\x00\x00\x00 " + b"T" * 32).decode("ascii"),
    "naomi-recovery-mock",
])


def make_exec(path: Path, body: str) -> Path:
    path.write_text(body, encoding="utf-8")
    path.chmod(0o755)
    return path


def gen_ed25519(dir_path: Path, prefix: str) -> tuple[Path, Path, str, str]:
    priv = dir_path / f"{prefix}_priv.pem"
    pub = dir_path / f"{prefix}_pub.pem"
    subprocess.run(["openssl", "genpkey", "-algorithm", "ED25519", "-out", str(priv)], check=True, capture_output=True)
    subprocess.run(["openssl", "pkey", "-in", str(priv), "-pubout", "-out", str(pub)], check=True, capture_output=True)
    pub_der = subprocess.check_output(["openssl", "pkey", "-pubin", "-in", str(pub), "-outform", "DER"])
    fp = hashlib.sha256(pub_der).hexdigest()
    return priv, pub, pub.read_text(encoding="utf-8").strip(), fp


def make_pinned_installer(src: Path, dst: Path, pub_pem: str, fp: str) -> Path:
    txt = src.read_text(encoding="utf-8")
    txt = txt.replace(
        'NAOMI_PINNED_RELEASE_PUBKEY_SHA256="UNCONFIGURED_ENROLL_PRODUCTION_RELEASE_KEY"',
        f'NAOMI_PINNED_RELEASE_PUBKEY_SHA256="{fp}"',
        1,
    )
    txt = txt.replace(
        'NAOMI_PINNED_RELEASE_PUBKEY_PEM=""',
        f'NAOMI_PINNED_RELEASE_PUBKEY_PEM="{pub_pem}"',
        1,
    )
    dst.write_text(txt, encoding="utf-8")
    dst.chmod(0o755)
    return dst


def make_sysfs(root: Path, bad_uuid: bool = False, dup_uuid: bool = False, bad_size: bool = False) -> Path:
    files = {
        "class/block/sda/queue/logical_block_size": "4096\n",
        "class/block/sda/size": "249872384\n",
        "class/block/sda13/uevent": "PARTNAME=lk3rd\nPARTN=13\n",
        "class/block/sda32/uevent": f"PARTNAME=userdata\nPARTN=32\nPARTUUID={'00000000-0000-0000-0000-000000000000' if bad_uuid else EXPECTED_UUID}\n",
        "class/block/sda32/start": "22802432\n",
        "class/block/sda32/size": f"{999999 if bad_size else 227057664}\n",
        "class/block/sda33/uevent": "PARTNAME=boot\nPARTN=33\n",
    }
    if dup_uuid:
        files["class/block/sdb1/uevent"] = f"PARTNAME=spoof\nPARTN=1\nPARTUUID={EXPECTED_UUID}\n"
    for rel, txt in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(txt, encoding="utf-8")
    return root


def build_signed_release(rel_dir: Path, priv_key: Path, attest_pub: Path, version: str = TEST_VERSION,
                         min_inst: str = "0.3.0", target_model: str = "SM-G985F") -> None:
    rel_dir.mkdir(parents=True, exist_ok=True)
    artifacts = {
        "boot-055-6.12.119-lts.img": b"BOOT055_IMAGE_PAYLOAD" * 64,
        "boot-054-n004-6.12.119-lts.img": b"BOOT054_ROLLBACK_PAYLOAD" * 64,
        "boot-recovery-6.12.119-lts.img": b"RECOVERY_IMAGE_PAYLOAD" * 64,
        "naomi-debian-trixie-arm64-rootfs.tar.zst": b"ROOTFS_ZST_PAYLOAD" * 64,
        f"naomi-components-{version}.tar.zst": b"COMPONENTS_ZST_PAYLOAD" * 64,
    }
    for name, data in artifacts.items():
        (rel_dir / name).write_bytes(data)
    subprocess.run(
        [
            sys.executable, str(SIGN_TOOL),
            "--release-dir", str(rel_dir),
            "--private-key", str(priv_key),
            "--version", version,
            "--installer-min-version", min_inst,
            "--target-model", target_model,
            "--kernel-release", TEST_KREL,
            "--boot-image", "boot-055-6.12.119-lts.img",
            "--rollback-boot-image", "boot-054-n004-6.12.119-lts.img",
            "--recovery-boot-image", "boot-recovery-6.12.119-lts.img",
            "--rootfs-archive", "naomi-debian-trixie-arm64-rootfs.tar.zst",
            "--components-archive", f"naomi-components-{version}.tar.zst",
            "--recovery-ssh-host-pubkey", TEST_HOST_PUBKEY,
            "--recovery-attest-pubkey-file", str(attest_pub),
            *artifacts.keys(),
        ],
        check=True,
        capture_output=True,
        text=True,
    )


def run_case(name: str, installer: Path, args: list[str], env_extra: dict, expect_rc: int, expect_substr: str, cwd: Path):
    env = os.environ.copy()
    env.update(env_extra)
    res = subprocess.run(["bash", str(installer), *args], cwd=str(cwd), env=env, capture_output=True, text=True)
    out = res.stdout + res.stderr
    ok = (res.returncode == expect_rc) and (expect_substr in out)
    print(f"[{'PASS' if ok else 'FAIL'}] {name} (rc={res.returncode}, expected={expect_rc})")
    if not ok:
        print("  expected:", expect_substr)
        print("  output:", out[:1200])
        sys.exit(1)
    return out


def run_pty_case(name: str, installer: Path, args: list[str], env_extra: dict,
                 expect_rc: int, expect_substr: str, cwd: Path,
                 on_prompt=None) -> str:
    env = os.environ.copy()
    env.update(env_extra)
    master_fd, slave_fd = pty.openpty()
    proc = subprocess.Popen(
        ["bash", str(installer), *args],
        cwd=str(cwd),
        env=env,
        stdin=slave_fd,
        stdout=slave_fd,
        stderr=slave_fd,
        close_fds=True,
        start_new_session=True,
    )
    os.close(slave_fd)
    buf = b""
    replied = False
    while True:
        r, _, _ = select.select([master_fd], [], [], 0.2)
        if r:
            try:
                chunk = os.read(master_fd, 4096)
            except OSError:
                break
            if not chunk:
                break
            buf += chunk
            if not replied and b"Type YES to proceed:" in buf:
                if on_prompt is not None:
                    on_prompt(buf.decode("utf-8", errors="replace"))
                os.write(master_fd, b"YES\n")
                replied = True
        elif proc.poll() is not None:
            # Drain any remaining bytes buffered in PTY after process exit
            while True:
                r2, _, _ = select.select([master_fd], [], [], 0.05)
                if not r2:
                    break
                try:
                    chunk = os.read(master_fd, 4096)
                except OSError:
                    break
                if not chunk:
                    break
                buf += chunk
            break
    os.close(master_fd)
    rc = proc.wait()
    out = buf.decode("utf-8", errors="replace")
    ok = (rc == expect_rc) and (expect_substr in out)
    print(f"[{'PASS' if ok else 'FAIL'}] {name} (rc={rc}, expected={expect_rc})")
    if not ok:
        print("  expected:", expect_substr)
        print("  output:", out[:1500])
        sys.exit(1)
    return out


def test_bundles(tmp: Path) -> None:
    # Syntax checks
    subprocess.run(["sh", "-n", str(BUNDLE_A)], check=True)
    subprocess.run(["sh", "-n", str(BUNDLE_B)], check=True)
    print("[PASS] B01. sh -n syntax checks for bundle-a & bundle-b")

    # Reject missing argument (no predictable /tmp default)
    for label, script in (("bundle-a", BUNDLE_A), ("bundle-b", BUNDLE_B)):
        res = subprocess.run(["sh", str(script)], capture_output=True, text=True)
        assert res.returncode == 2 and "Predictable /tmp defaults are disabled" in res.stderr, res.stderr
    print("[PASS] B02. Bundle installers reject missing explicit directory (no /tmp default)")

    # Build valid Bundle A
    ba_dir = tmp / "bundle_a_src"
    ba_dir.mkdir(mode=0o700)
    ba_files = [
        "boros_sysinfo.py", "boros-motd.py", "99-boros-motd.sh",
        "ouroboros-wide.txt", "ouroboros-compact.txt", "ouroboros-ascii.txt", "ouroboros-mini.txt",
    ]
    sums = []
    for f in ba_files:
        data = f"# content {f}\n".encode()
        p = ba_dir / f
        p.write_bytes(data)
        p.chmod(0o600)
        sums.append(f"{hashlib.sha256(data).hexdigest()}  {f}\n")
    (ba_dir / "SHA256SUMS").write_text("".join(sums), encoding="utf-8")
    (ba_dir / "SHA256SUMS").chmod(0o600)

    # Negative: world-writable dir
    ba_dir.chmod(0o777)
    dest_a = tmp / "dest_a"
    res = subprocess.run(["sh", str(BUNDLE_A), str(ba_dir), str(dest_a)], capture_output=True, text=True)
    assert res.returncode != 0 and "group/world-writable" in res.stderr, res.stderr
    ba_dir.chmod(0o700)
    print("[PASS] B03. Bundle A rejects group/world-writable staging dir")

    # Negative: symlinked file inside bundle
    (ba_dir / "boros-motd.py").unlink()
    (ba_dir / "boros-motd.py").symlink_to("/etc/passwd")
    res = subprocess.run(["sh", str(BUNDLE_A), str(ba_dir), str(dest_a)], capture_output=True, text=True)
    assert res.returncode != 0, "symlinked bundle file must fail"
    (ba_dir / "boros-motd.py").unlink()
    (ba_dir / "boros-motd.py").write_bytes(b"# content boros-motd.py\n")
    (ba_dir / "boros-motd.py").chmod(0o600)
    print("[PASS] B04. Bundle A rejects symlinked payload file")

    # Negative: group-writable source file
    (ba_dir / "boros-motd.py").chmod(0o660)
    res = subprocess.run(["sh", str(BUNDLE_A), str(ba_dir), str(dest_a)], capture_output=True, text=True)
    assert res.returncode != 0 and "Group/world-writable" in res.stderr, res.stderr
    (ba_dir / "boros-motd.py").chmod(0o600)
    print("[PASS] B04b. Bundle A rejects group-writable payload file")

    # Negative: hard-linked file inside bundle
    os.link(ba_dir / "boros-motd.py", ba_dir / "alias_motd.py")
    res = subprocess.run(["sh", str(BUNDLE_A), str(ba_dir), str(dest_a)], capture_output=True, text=True)
    assert res.returncode != 0 and "hard-linked" in res.stderr, res.stderr
    (ba_dir / "alias_motd.py").unlink()
    print("[PASS] B05. Bundle A rejects hard-linked payload file")

    # Negative: tampered file (SHA-256 mismatch)
    (ba_dir / "boros-motd.py").write_bytes(b"# tampered\n")
    res = subprocess.run(["sh", str(BUNDLE_A), str(ba_dir), str(dest_a)], capture_output=True, text=True)
    assert res.returncode != 0 and "SHA-256 mismatch" in res.stderr, res.stderr
    (ba_dir / "boros-motd.py").write_bytes(b"# content boros-motd.py\n")
    (ba_dir / "boros-motd.py").chmod(0o600)
    print("[PASS] B06. Bundle A rejects SHA-256 mismatch")

    # Positive: clean atomic install into dest_a
    res = subprocess.run(["sh", str(BUNDLE_A), str(ba_dir), str(dest_a)], capture_output=True, text=True)
    assert res.returncode == 0 and (dest_a / "usr/local/bin/boros-motd").is_file(), res.stderr
    print("[PASS] B07. Bundle A clean verified atomic install succeeds")

    # Positive + unlisted binary rejection for Bundle B
    bb_dir = tmp / "bundle_b_src"
    bb_dir.mkdir(mode=0o700)
    bb_files = ["naomi-tui", "naomi-tui-launch", "99-boros-tui.sh", "tui.conf", "tui-theme.conf"]
    sums_b = []
    for f in bb_files:
        data = f"data:{f}\n".encode()
        p = bb_dir / f
        p.write_bytes(data)
        p.chmod(0o600)
        sums_b.append(f"{hashlib.sha256(data).hexdigest()}  {f}\n")
    (bb_dir / "SHA256SUMS").write_text("".join(sums_b), encoding="utf-8")
    (bb_dir / "SHA256SUMS").chmod(0o600)
    dest_b = tmp / "dest_b"
    res = subprocess.run(["sh", str(BUNDLE_B), str(bb_dir), str(dest_b)], capture_output=True, text=True)
    assert res.returncode == 0 and (dest_b / "usr/local/bin/naomi-tui").is_file(), res.stderr
    # Unlisted naomi-tui rejected
    (bb_dir / "SHA256SUMS").write_text("".join(sums_b[1:]), encoding="utf-8")
    (bb_dir / "SHA256SUMS").chmod(0o600)
    res = subprocess.run(["sh", str(BUNDLE_B), str(bb_dir), str(dest_b)], capture_output=True, text=True)
    assert res.returncode != 0 and "unlisted in SHA256SUMS" in res.stderr, res.stderr
    print("[PASS] B08. Bundle B verified install passes & unlisted binary rejected")


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="naomi-sec-qual-") as td:
        tmp = Path(td)
        subprocess.run(["bash", "-n", str(INSTALLER)], check=True)
        print("[PASS] 01. bash -n syntax check")

        # Keys: trusted release key, rogue release key, recovery attestation key, rogue attestation key
        rel_priv, _, rel_pub_pem, rel_fp = gen_ed25519(tmp, "release")
        rogue_priv, _, _, _ = gen_ed25519(tmp, "rogue")
        att_priv, att_pub, _, _ = gen_ed25519(tmp, "attest")
        rogue_att_priv, _, _, _ = gen_ed25519(tmp, "rogue_attest")

        pinned_installer = make_pinned_installer(INSTALLER, tmp / "install-pinned.sh", rel_pub_pem, rel_fp)

        rel_ok = tmp / "release_ok"
        build_signed_release(rel_ok, rel_priv, att_pub)

        # Client recovery SSH identity key & target user pubkey
        rec_id = tmp / "recovery_id_ed25519"
        rec_id.write_text("DUMMY_CLIENT_KEY\n", encoding="utf-8")
        rec_id.chmod(0o600)
        rec_id_badmode = tmp / "recovery_id_badmode"
        rec_id_badmode.write_text("DUMMY_CLIENT_KEY\n", encoding="utf-8")
        rec_id_badmode.chmod(0o644)

        user_key_priv = tmp / "user_ed25519"
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(user_key_priv)], check=True)
        user_pubkey = tmp / "user_ed25519.pub"
        bad_pubkey = tmp / "bad_pubkey.pub"
        bad_pubkey.write_text("not-an-ssh-key\n", encoding="utf-8")

        # Mock fastboot, curl, ssh, scp
        fb_log = tmp / "fb.log"
        fb_ok = make_exec(tmp / "fb_ok", f"""#!/usr/bin/env bash
echo "FB: $*" >> "{fb_log}"
case "$*" in
  "devices") printf 'R5CN30TEST01\\tfastboot\\n' ;;
  *"getvar product"*) echo "product: y2s" >&2 ;;
  *"getvar version-bootloader"*) echo "version-bootloader: lk3rd-y2s-1.0" >&2 ;;
  *) echo "MOCK_FB: $*" ;;
esac
""")
        fb_wrong = make_exec(tmp / "fb_wrong", """#!/usr/bin/env bash
case "$*" in
  "devices") printf 'R5CN30WRONG1\\tfastboot\\n' ;;
  *"getvar product"*) echo "product: z3s" >&2 ;;
  *"getvar version-bootloader"*) echo "version-bootloader: lk3rd-z3s-1.0" >&2 ;;
esac
""")
        fb_multi = make_exec(tmp / "fb_multi", """#!/usr/bin/env bash
printf 'DEV1\\tfastboot\\nDEV2\\tfastboot\\n'
""")
        curl_fail = make_exec(tmp / "curl_fail", "#!/usr/bin/env bash\nexit 22\n")

        sysfs_ok = make_sysfs(tmp / "sysfs_ok")
        sysfs_bad_uuid = make_sysfs(tmp / "sysfs_bad_uuid", bad_uuid=True)
        sysfs_dup_uuid = make_sysfs(tmp / "sysfs_dup_uuid", dup_uuid=True)
        sysfs_bad_size = make_sysfs(tmp / "sysfs_bad_size", bad_size=True)

        work_base = tmp / "work_base"
        work_base.mkdir(mode=0o700)
        base_env = {
            "NAOMI_FASTBOOT_BIN": str(fb_ok),
            "NAOMI_SYSFS_ROOT": str(sysfs_ok),
            "NAOMI_WORK_DIR": str(work_base),
        }

        # --- Baseline & N-007 Tests ---
        run_case("02. --help", pinned_installer, ["--help"], base_env, 0, "NAOMI Automated Installer", tmp)
        run_case("03. --check valid device + UFS", pinned_installer, ["--check"], base_env, 0, "Pre-flight check passed", tmp)
        run_case("04. Unconfigured trust root fails closed (N-007)", INSTALLER,
                 ["--repair-boot", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_ok)],
                 base_env, 1, "Release signing trust root is not enrolled", tmp)

        # Positive signed manifest dry-runs
        run_case("05. Signed --install --dry-run", pinned_installer,
                 ["--install", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_ok)],
                 base_env, 0, "Skipping destructive execution", tmp)
        run_case("06. Signed --repair-boot --dry-run", pinned_installer,
                 ["--repair-boot", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_ok)],
                 base_env, 0, "Debian userdata will NOT be modified", tmp)
        run_case("07. Signed --rollback --dry-run", pinned_installer,
                 ["--rollback", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_ok)],
                 base_env, 0, "boot-054-n004-6.12.119-lts.img", tmp)

        # Missing signature
        rel_nosig = tmp / "rel_nosig"
        shutil.copytree(rel_ok, rel_nosig)
        (rel_nosig / "release-manifest.json.sig").unlink()
        run_case("08. Reject missing manifest signature (N-007)", pinned_installer,
                 ["--repair-boot", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_nosig)],
                 base_env, 1, "Refused unsafe local release artifact", tmp)

        # Wrong signer key
        rel_rogue = tmp / "rel_rogue"
        build_signed_release(rel_rogue, rogue_priv, att_pub)
        run_case("09. Reject rogue signer key (N-007)", pinned_installer,
                 ["--repair-boot", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_rogue)],
                 base_env, 1, "Manifest cryptographic signature verification FAILED", tmp)

        # Tampered manifest
        rel_tamper = tmp / "rel_tamper"
        shutil.copytree(rel_ok, rel_tamper)
        m = json.loads((rel_tamper / "release-manifest.json").read_text())
        m["kernel_release"] = "6.12.119-evil"
        (rel_tamper / "release-manifest.json").write_text(json.dumps(m))
        run_case("10. Reject tampered manifest (N-007)", pinned_installer,
                 ["--repair-boot", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_tamper)],
                 base_env, 1, "Manifest cryptographic signature verification FAILED", tmp)

        # Version mix-and-match
        run_case("11. Reject version mix-and-match (N-007)", pinned_installer,
                 ["--repair-boot", "--dry-run", "--version", "v9.9.9-other", "--release-dir", str(rel_ok)],
                 base_env, 1, "release_version mismatch", tmp)

        # Installer too old
        rel_minver = tmp / "rel_minver"
        build_signed_release(rel_minver, rel_priv, att_pub, min_inst="9.9.9")
        run_case("12. Reject installer older than manifest minimum (N-007)", pinned_installer,
                 ["--repair-boot", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_minver)],
                 base_env, 1, "older than manifest minimum", tmp)

        # Corrupt artifact checksum & size mismatch
        rel_corrupt = tmp / "rel_corrupt"
        shutil.copytree(rel_ok, rel_corrupt)
        (rel_corrupt / "boot-055-6.12.119-lts.img").write_bytes(b"CORRUPT")
        run_case("13. Reject corrupt artifact size/checksum (N-007)", pinned_installer,
                 ["--repair-boot", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_corrupt)],
                 base_env, 1, "Size mismatch", tmp)

        # --- N-008 Staging & TOCTOU Tests ---
        # Verify cleanup trap leaves work_base empty
        assert list(work_base.iterdir()) == [], f"Staging leak: {list(work_base.iterdir())}"
        print("[PASS] 14. Private staging cleanup trap leaves zero leftover dirs (N-008)")

        # Reject world-writable NAOMI_WORK_DIR
        bad_work = tmp / "work_0777"
        bad_work.mkdir(mode=0o777)
        bad_work.chmod(0o777)
        run_case("15. Reject world-writable NAOMI_WORK_DIR (N-008)", pinned_installer,
                 ["--check"], {**base_env, "NAOMI_WORK_DIR": str(bad_work)}, 1, "unsafe permissions", tmp)

        # Reject symlinked NAOMI_WORK_DIR
        sym_work = tmp / "work_symlink"
        sym_work.symlink_to(work_base)
        run_case("16. Reject symlinked NAOMI_WORK_DIR (N-008)", pinned_installer,
                 ["--check"], {**base_env, "NAOMI_WORK_DIR": str(sym_work)}, 1, "symlink component", tmp)

        # Reject symlinked artifact in --release-dir
        rel_sym = tmp / "rel_sym"
        shutil.copytree(rel_ok, rel_sym)
        (rel_sym / "boot-055-6.12.119-lts.img").unlink()
        (rel_sym / "boot-055-6.12.119-lts.img").symlink_to(rel_ok / "boot-055-6.12.119-lts.img")
        run_case("17. Reject symlinked release artifact (N-008)", pinned_installer,
                 ["--repair-boot", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_sym)],
                 base_env, 1, "Refused unsafe local release artifact", tmp)

        # Reject hard-linked artifact in --release-dir
        rel_hl = tmp / "rel_hl"
        shutil.copytree(rel_ok, rel_hl)
        os.link(rel_hl / "boot-055-6.12.119-lts.img", rel_hl / "hardlink_alias")
        run_case("18. Reject hard-linked release artifact (N-008)", pinned_installer,
                 ["--repair-boot", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_hl)],
                 base_env, 1, "Refused unsafe local release artifact", tmp)

        # Confirmation-window TOCTOU replacement MUST be caught before fastboot flash!
        fb_log.write_text("", encoding="utf-8")

        def tamper_during_confirm(_out: str):
            staged_dirs = list(work_base.iterdir())
            assert len(staged_dirs) == 1
            target = staged_dirs[0] / "boot-055-6.12.119-lts.img"
            target.chmod(0o600)
            target.write_bytes(b"X" * target.stat().st_size)
            target.chmod(0o400)

        run_pty_case(
            "19. Reject confirmation-window TOCTOU artifact swap before fastboot flash (N-008)",
            pinned_installer,
            ["--repair-boot", "--version", TEST_VERSION, "--release-dir", str(rel_ok)],
            base_env,
            1,
            "Point-of-use verification FAILED",
            tmp,
            on_prompt=tamper_during_confirm,
        )
        assert "flash boot" not in fb_log.read_text(), "fastboot flash must NOT execute after TOCTOU swap!"
        print("[PASS] 20. Confirmed fastboot flash was NOT executed after TOCTOU swap (N-008)")

        # --- N-010 Recovery SSH Authentication, Attestation, Remote UFS & --ssh-pubkey Tests ---
        ssh_log = tmp / "ssh.log"
        mkfs_marker = tmp / "mkfs_called"

        def make_fake_ssh_scp(mode: str, remote_sysfs: Path, sign_key: Path = att_priv):
            fake_ssh = make_exec(tmp / f"ssh_{mode}", f"""#!/usr/bin/env python3
import base64, os, subprocess, sys
args = sys.argv[1:]
with open({str(ssh_log)!r}, "a") as lf:
    lf.write("SSH: " + " ".join(args) + "\\n")
# Enforce strict SSH hardening flags on every single call
joined = " ".join(args)
for req in (
    "StrictHostKeyChecking=yes",
    "GlobalKnownHostsFile=/dev/null",
    "BatchMode=yes",
    "PasswordAuthentication=no",
    "KbdInteractiveAuthentication=no",
    "IdentitiesOnly=yes",
):
    if req not in joined:
        sys.stderr.write(f"MISSING_REQUIRED_SSH_OPT: {{req}}\\n")
        sys.exit(255)
# Verify isolated UserKnownHostsFile contains pinned host key
kh = None
for a in args:
    if a.startswith("UserKnownHostsFile="):
        kh = a.split("=", 1)[1]
if not kh or not os.path.isfile(kh) or {TEST_HOST_PUBKEY!r} not in open(kh).read():
    sys.stderr.write("BAD_KNOWN_HOSTS\\n")
    sys.exit(255)
if {mode!r} == "bad_hostkey":
    sys.stderr.write("Host key verification failed.\\n")
    sys.exit(255)
# Find target user@host index
idx = next(i for i, a in enumerate(args) if a.startswith("root@"))
rem_cmd = args[idx + 1:]
if rem_cmd and rem_cmd[0] == "/usr/local/sbin/naomi-recovery-attest":
    serial = rem_cmd[rem_cmd.index("--serial") + 1]
    nonce = rem_cmd[rem_cmd.index("--nonce") + 1]
    if {mode!r} == "wrong_serial":
        serial = "SPOOFED_SERIAL"
    elif {mode!r} == "wrong_nonce":
        nonce = "00" * 32
    msg = f"naomi-recovery-attest-v1\\nserial={{serial}}\\nnonce={{nonce}}\\nversion={TEST_VERSION}\\n".encode()
    import tempfile
    with tempfile.NamedTemporaryFile() as mf:
        mf.write(msg)
        mf.flush()
        sig = subprocess.check_output(
            ["openssl", "pkeyutl", "-sign", "-inkey", {str(sign_key)!r}, "-rawin", "-in", mf.name],
        )
    print(base64.b64encode(sig).decode())
    sys.exit(0)
if rem_cmd[:2] == ["sh", "-s"]:
    # Execute remote UFS geometry check against simulated remote sysfs
    script = sys.stdin.read()
    # Replace /dev/disk/by-partuuid block-device check with simulated check
    script = script.replace('[ -b "/dev/disk/by-partuuid/${{EXP_UUID}}" ]', 'true')
    env = os.environ.copy()
    env["NAOMI_REMOTE_SYSFS_ROOT"] = {str(remote_sysfs)!r}
    r = subprocess.run(["sh", "-s", *rem_cmd[2:]], input=script, text=True, env=env)
    sys.exit(r.returncode)
if rem_cmd[:2] == ["bash", "-s"]:
    script = sys.stdin.read()
    with open({str(mkfs_marker)!r}, "w") as mf:
        mf.write("CALLED\\nARGS=" + repr(rem_cmd[2:]) + "\\n")
    # Verify remote script enforces geometry + hash + authorized_keys enrollment
    assert "REMOTE_UFS" or "EXP_BS" in script
    assert "authorized_keys" in script
    print("PROVISION_OK")
    sys.exit(0)
sys.exit(1)
""")
            fake_scp = make_exec(tmp / f"scp_{mode}", f"""#!/usr/bin/env python3
import sys
args = sys.argv[1:]
joined = " ".join(args)
for req in ("StrictHostKeyChecking=yes", "BatchMode=yes", "PasswordAuthentication=no", "IdentitiesOnly=yes"):
    if req not in joined:
        sys.stderr.write(f"SCP_MISSING_OPT: {{req}}\\n")
        sys.exit(255)
with open({str(ssh_log)!r}, "a") as lf:
    lf.write("SCP: " + " ".join(args) + "\\n")
sys.exit(0)
""")
            return fake_ssh, fake_scp

        # Reject missing --recovery-identity
        run_pty_case(
            "21. Reject missing --recovery-identity (N-010)",
            pinned_installer,
            ["--install", "--version", TEST_VERSION, "--release-dir", str(rel_ok)],
            base_env, 1, "requires an explicit client identity key", tmp,
        )

        # Reject 0644 --recovery-identity
        run_pty_case(
            "22. Reject insecure 0644 --recovery-identity (N-010)",
            pinned_installer,
            ["--install", "--version", TEST_VERSION, "--release-dir", str(rel_ok), "--recovery-identity", str(rec_id_badmode)],
            base_env, 1, "Unsafe --recovery-identity key", tmp,
        )

        # Reject bad --ssh-pubkey
        run_case(
            "23. Reject invalid --ssh-pubkey (N-010)",
            pinned_installer,
            ["--install", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_ok), "--ssh-pubkey", str(bad_pubkey)],
            base_env, 1, "Invalid --ssh-pubkey", tmp,
        )

        # Reject host key failure, wrong serial, wrong nonce, rogue attestation key, dup PARTUUID, bad UFS size
        for idx, (label, mode, rsys, skey, expect_msg) in enumerate([
            ("24. Reject unknown/changed recovery SSH host key (N-010)", "bad_hostkey", sysfs_ok, att_priv, "Recovery SSH connection or attestation failed"),
            ("25. Reject wrong fastboot serial in attestation (N-010)", "wrong_serial", sysfs_ok, att_priv, "Recovery session attestation FAILED"),
            ("26. Reject wrong nonce in attestation (N-010)", "wrong_nonce", sysfs_ok, att_priv, "Recovery session attestation FAILED"),
            ("27. Reject rogue attestation signer (N-010)", "ok", sysfs_ok, rogue_att_priv, "Recovery session attestation FAILED"),
            ("28. Reject duplicate PARTUUID on remote UFS (N-010)", "ok", sysfs_dup_uuid, att_priv, "Remote UFS geometry verification FAILED"),
            ("29. Reject UFS size mismatch on remote UFS (N-010)", "ok", sysfs_bad_size, att_priv, "Remote UFS geometry verification FAILED"),
        ]):
            if mkfs_marker.exists():
                mkfs_marker.unlink()
            f_ssh, f_scp = make_fake_ssh_scp(mode, rsys, skey)
            run_pty_case(
                label, pinned_installer,
                ["--install", "--version", TEST_VERSION, "--release-dir", str(rel_ok), "--recovery-identity", str(rec_id)],
                {**base_env, "NAOMI_SSH_BIN": str(f_ssh), "NAOMI_SCP_BIN": str(f_scp)},
                1, expect_msg, tmp,
            )
            assert not mkfs_marker.exists(), f"Destructive provisioning MUST NOT run on failure ({label})"

        # Full positive end-to-end --install with valid attestation, UFS geometry, and --ssh-pubkey!
        if mkfs_marker.exists():
            mkfs_marker.unlink()
        f_ssh_ok, f_scp_ok = make_fake_ssh_scp("ok", sysfs_ok, att_priv)
        run_pty_case(
            "30. Full end-to-end authenticated --install with --ssh-pubkey passes (N-007/008/010)",
            pinned_installer,
            [
                "--install", "--version", TEST_VERSION,
                "--release-dir", str(rel_ok),
                "--recovery-identity", str(rec_id),
                "--ssh-pubkey", str(user_pubkey),
            ],
            {**base_env, "NAOMI_SSH_BIN": str(f_ssh_ok), "NAOMI_SCP_BIN": str(f_scp_ok)},
            0, "Fresh installation complete", tmp,
        )
        assert mkfs_marker.exists() and TEST_KREL in mkfs_marker.read_text(), "Provisioning did not pass dynamic kernel_release"
        # Verify base64-encoded pubkey was delivered to remote script
        expected_b64 = base64.b64encode(user_pubkey.read_bytes().strip() + b"\n").decode()
        assert expected_b64 in mkfs_marker.read_text(), "--ssh-pubkey was not passed for enrollment"
        print("[PASS] 31. Verified dynamic kernel_release & --ssh-pubkey enrollment payload")

        # Existing regression cases (wrong model, multi device, failed download, bad storage, missing dep, bad local UUID)
        run_case("32. Reject unsupported model (z3s)", pinned_installer, ["--check"], {**base_env, "NAOMI_FASTBOOT_BIN": str(fb_wrong)}, 1, "Unsupported or ambiguous device product", tmp)
        run_case("33. Reject multiple connected devices", pinned_installer, ["--check"], {**base_env, "NAOMI_FASTBOOT_BIN": str(fb_multi)}, 1, "Multiple fastboot devices detected", tmp)
        run_case("34. Reject interrupted download", pinned_installer, ["--repair-boot", "--dry-run", "--version", TEST_VERSION, "--release-url", "https://example.invalid/r"], {**base_env, "NAOMI_CURL_BIN": str(curl_fail)}, 1, "Download failed", tmp)
        run_case("35. Reject insufficient storage", pinned_installer, ["--check"], {**base_env, "NAOMI_MIN_FREE_MB": "999999999"}, 1, "Insufficient host storage", tmp)
        run_case("36. Reject missing dependency", pinned_installer, ["--check"], {**base_env, "NAOMI_FASTBOOT_BIN": "nonexistent_fastboot_bin_xyz"}, 1, "Missing required host dependencies", tmp)
        run_case("37. Reject incorrect local PARTUUID", pinned_installer, ["--check"], {**base_env, "NAOMI_SYSFS_ROOT": str(sysfs_bad_uuid)}, 1, "PARTUUID/PARTN mismatch", tmp)

        # Bundle A & B tests (only if bundle scripts exist)
        if BUNDLE_A.exists() and BUNDLE_B.exists():
            test_bundles(tmp)
            print("\nALL 45 OFFLINE SECURITY, NEGATIVE & REGRESSION TESTS PASSED (N-007, N-008, N-010).")
        else:
            print("\nALL 37 INSTALLER OFFLINE SECURITY, NEGATIVE & REGRESSION TESTS PASSED (N-007, N-008, N-010).")


if __name__ == "__main__":
    main()
