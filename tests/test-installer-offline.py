#!/usr/bin/env python3
"""Comprehensive 90-test offline security, negative, and regression test suite
for Naomi Linux M5 Installer (N-007, N-008, N-009, N-010, Fastboot Guard,
Synthetic vs Production Signing Separation, and Recovery Attestation).
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import pty
import select
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_DIR = SCRIPT_DIR.parent
INSTALLER = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else (REPO_DIR / "installer" / "install.sh")
GUARD = REPO_DIR / "installer" / "fastboot-guard.sh"
SIGN_TOOL = REPO_DIR / "installer" / "sign-release-manifest.py"
ATTEST_TOOL = REPO_DIR / "device" / "sm-g985f" / "recovery" / "naomi-recovery-attest"

EXPECTED_UUID = "52444e41-494f-2044-7573-657264617461"
TEST_VERSION = "v0.1.0-public-test"
TEST_KREL = "6.12.119-naomi056-public"
TEST_HOST_PUBKEY = " ".join([
    "ssh-ed25519",
    base64.b64encode(b"\x00\x00\x00\x0bssh-ed25519\x00\x00\x00 " + b"T" * 32).decode("ascii"),
    "naomi-recovery-mock",
])

PASS_COUNT = 0


def record_pass(name: str) -> None:
    global PASS_COUNT
    PASS_COUNT += 1
    print(f"[PASS {PASS_COUNT:02d}] {name}")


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


def make_pinned_installer(src: Path, dst: Path, pub_pem: str, fp: str, allow_synthetic: bool = False) -> Path:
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
    if allow_synthetic:
        txt = txt.replace(
            "NAOMI_ALLOW_SYNTHETIC_QUALIFICATION=0",
            "NAOMI_ALLOW_SYNTHETIC_QUALIFICATION=1",
            1,
        )
    dst.write_text(txt, encoding="utf-8")
    dst.chmod(0o755)
    return dst


def make_sysfs(
    root: Path,
    bad_uuid: bool = False,
    dup_uuid: bool = False,
    bad_size: bool = False,
    bad_lk3rd: bool = False,
    bad_boot_name: bool = False,
    bad_bs: bool = False,
) -> Path:
    files = {
        "class/block/sda/queue/logical_block_size": f"{512 if bad_bs else 4096}\n",
        "class/block/sda/size": "249872384\n",
        "class/block/sda13/uevent": f"PARTNAME={'other' if bad_lk3rd else 'lk3rd'}\nPARTN=13\n",
        "class/block/sda32/uevent": (
            f"PARTNAME=userdata\nPARTN=32\n"
            f"PARTUUID={'00000000-0000-0000-0000-000000000000' if bad_uuid else EXPECTED_UUID}\n"
        ),
        "class/block/sda32/start": "22802432\n",
        "class/block/sda32/size": f"{999999 if bad_size else 227057664}\n",
        "class/block/sda33/uevent": f"PARTNAME={'recovery' if bad_boot_name else 'boot'}\nPARTN=33\n",
    }
    if dup_uuid:
        files["class/block/sdb1/uevent"] = f"PARTNAME=spoof\nPARTN=1\nPARTUUID={EXPECTED_UUID}\n"
    for rel, txt in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(txt, encoding="utf-8")
    return root


def build_signed_release(
    rel_dir: Path,
    priv_key: Path,
    attest_pub: Path,
    version: str = TEST_VERSION,
    min_inst: str = "0.4.0",
    target_model: str = "SM-G985F",
    release_channel: str = "production",
) -> None:
    rel_dir.mkdir(parents=True, exist_ok=True)
    artifacts = {
        "naomi-linux-sm-g985f-boot.img": b"BOOT056_PUBLIC_PAYLOAD" * 64,
        "naomi-linux-sm-g985f-rollback.img": b"ROLLBACK_PUBLIC_PAYLOAD" * 64,
        "naomi-linux-sm-g985f-recovery.img": b"RECOVERY_PUBLIC_PAYLOAD" * 64,
        "naomi-linux-debian13-arm64-rootfs.tar.zst": b"ROOTFS_ZST_PAYLOAD" * 64,
        f"naomi-linux-components-{version}.tar.zst": b"COMPONENTS_ZST_PAYLOAD" * 64,
    }
    for name, data in artifacts.items():
        (rel_dir / name).write_bytes(data)
    subprocess.run(
        [
            sys.executable, str(SIGN_TOOL),
            "--release-dir", str(rel_dir),
            "--private-key", str(priv_key),
            "--version", version,
            "--release-channel", release_channel,
            "--installer-min-version", min_inst,
            "--target-model", target_model,
            "--kernel-release", TEST_KREL,
            "--boot-image", "naomi-linux-sm-g985f-boot.img",
            "--rollback-boot-image", "naomi-linux-sm-g985f-rollback.img",
            "--recovery-boot-image", "naomi-linux-sm-g985f-recovery.img",
            "--rootfs-archive", "naomi-linux-debian13-arm64-rootfs.tar.zst",
            "--components-archive", f"naomi-linux-components-{version}.tar.zst",
            "--recovery-ssh-host-pubkey", TEST_HOST_PUBKEY,
            "--recovery-attest-pubkey-file", str(attest_pub),
            *artifacts.keys(),
        ],
        check=True,
        capture_output=True,
        text=True,
    )


def sign_manifest_raw(rel_dir: Path, priv_key: Path, manifest: dict) -> None:
    mp = rel_dir / "release-manifest.json"
    sp = rel_dir / "release-manifest.json.sig"
    mp.write_bytes(json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8") + b"\n")
    subprocess.run(
        ["openssl", "pkeyutl", "-sign", "-inkey", str(priv_key), "-rawin", "-in", str(mp), "-out", str(sp)],
        check=True,
        capture_output=True,
    )


def run_case(name: str, installer: Path, args: list[str], env_extra: dict, expect_rc: int, expect_substr: str, cwd: Path) -> str:
    env = os.environ.copy()
    env.update(env_extra)
    res = subprocess.run(["bash", str(installer), *args], cwd=str(cwd), env=env, capture_output=True, text=True)
    out = res.stdout + res.stderr
    ok = (res.returncode == expect_rc) and (expect_substr in out)
    if not ok:
        print(f"[FAIL] {name} (rc={res.returncode}, expected={expect_rc})")
        print("  expected:", expect_substr)
        print("  output:", out[:1500])
        sys.exit(1)
    record_pass(name)
    return out


def run_pty_case(
    name: str,
    installer: Path,
    args: list[str],
    env_extra: dict,
    expect_rc: int,
    expect_substr: str,
    cwd: Path,
    reply_text: bytes = b"YES\n",
    on_prompt=None,
) -> str:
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
                os.write(master_fd, reply_text)
                replied = True
        elif proc.poll() is not None:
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
    if not ok:
        print(f"[FAIL] {name} (rc={rc}, expected={expect_rc})")
        print("  expected:", expect_substr)
        print("  output:", out[:1500])
        sys.exit(1)
    record_pass(name)
    return out


def run_guard_case(name: str, mode: str, fb_bin: Path, args: list[str], expect_rc: int, expect_substr: str) -> None:
    res = subprocess.run(
        ["bash", str(GUARD), "--mode", mode, "--fastboot", str(fb_bin), "--", *args],
        capture_output=True,
        text=True,
    )
    out = res.stdout + res.stderr
    ok = (res.returncode == expect_rc) and (expect_substr in out)
    if not ok:
        print(f"[FAIL] {name} (rc={res.returncode}, expected={expect_rc})")
        print("  expected:", expect_substr)
        print("  output:", out[:800])
        sys.exit(1)
    record_pass(name)


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="naomi-m5-tests-") as td:
        tmp = Path(td)

        # --- Syntax checks (01-04) ---
        subprocess.run(["bash", "-n", str(INSTALLER)], check=True)
        record_pass("Syntax: bash -n installer/install.sh")
        subprocess.run(["bash", "-n", str(GUARD)], check=True)
        record_pass("Syntax: bash -n installer/fastboot-guard.sh")
        subprocess.run([sys.executable, "-m", "py_compile", str(SIGN_TOOL)], check=True)
        record_pass("Syntax: py_compile installer/sign-release-manifest.py")
        subprocess.run([sys.executable, "-m", "py_compile", str(ATTEST_TOOL)], check=True)
        record_pass("Syntax: py_compile device/sm-g985f/recovery/naomi-recovery-attest")

        # Keys
        rel_priv, _, rel_pub_pem, rel_fp = gen_ed25519(tmp, "release")
        rogue_priv, _, _, _ = gen_ed25519(tmp, "rogue")
        att_priv, att_pub, _, _ = gen_ed25519(tmp, "attest")
        rogue_att_priv, _, _, _ = gen_ed25519(tmp, "rogue_attest")

        pinned_prod = make_pinned_installer(INSTALLER, tmp / "install-prod-pinned.sh", rel_pub_pem, rel_fp, allow_synthetic=False)
        pinned_synth = make_pinned_installer(INSTALLER, tmp / "install-synth-pinned.sh", rel_pub_pem, rel_fp, allow_synthetic=True)
        bad_fp_installer = make_pinned_installer(INSTALLER, tmp / "install-bad-fp.sh", rel_pub_pem, "0" * 64, allow_synthetic=False)

        rel_ok = tmp / "release_ok"
        build_signed_release(rel_ok, rel_priv, att_pub, release_channel="production")
        rel_synth = tmp / "release_synth"
        build_signed_release(rel_synth, rel_priv, att_pub, release_channel="synthetic-qualification")

        # Recovery identity & target user pubkey
        rec_id = tmp / "recovery_id_ed25519"
        rec_id.write_text("DUMMY_CLIENT_KEY\n", encoding="utf-8")
        rec_id.chmod(0o600)
        rec_id_0644 = tmp / "recovery_id_0644"
        rec_id_0644.write_text("DUMMY_CLIENT_KEY\n", encoding="utf-8")
        rec_id_0644.chmod(0o644)
        rec_id_0640 = tmp / "recovery_id_0640"
        rec_id_0640.write_text("DUMMY_CLIENT_KEY\n", encoding="utf-8")
        rec_id_0640.chmod(0o640)
        rec_id_sym = tmp / "recovery_id_sym"
        rec_id_sym.symlink_to(rec_id)
        rec_id_hl = tmp / "recovery_id_hl"
        rec_id_hl.write_text("DUMMY_CLIENT_KEY\n", encoding="utf-8")
        rec_id_hl.chmod(0o600)
        os.link(rec_id_hl, tmp / "recovery_id_hl_alias")

        user_key_priv = tmp / "user_ed25519"
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(user_key_priv)], check=True)
        user_pubkey = tmp / "user_ed25519.pub"
        bad_pubkey = tmp / "bad_pubkey.pub"
        bad_pubkey.write_text("not-an-ssh-key\n", encoding="utf-8")
        multi_pubkey = tmp / "multi_pubkey.pub"
        multi_pubkey.write_text(user_pubkey.read_text() + user_pubkey.read_text(), encoding="utf-8")
        sym_pubkey = tmp / "sym_pubkey.pub"
        sym_pubkey.symlink_to(user_pubkey)

        # Mock fastboot & curl
        fb_log = tmp / "fb.log"
        fb_ok = make_exec(tmp / "fb_ok", f"""#!/usr/bin/env bash
echo "FB: $*" >> "{fb_log}"
case "$*" in
  "devices") printf 'R5CN30TEST01\\tfastboot\\n' ;;
  *"getvar product"*) echo "product: y2s" >&2 ;;
  *"getvar version-bootloader"*) echo "version-bootloader: lk3rd-y2s-1.0" >&2 ;;
  *"getvar serialno"*) echo "serialno: R5CN30TEST01" >&2 ;;
  *) echo "MOCK_FB: $*" ;;
esac
""")
        fb_wrong_model = make_exec(tmp / "fb_wrong", """#!/usr/bin/env bash
case "$*" in
  "devices") printf 'R5CN30WRONG1\\tfastboot\\n' ;;
  *"getvar product"*) echo "product: z3s" >&2 ;;
  *"getvar version-bootloader"*) echo "version-bootloader: lk3rd-z3s-1.0" >&2 ;;
esac
""")
        fb_snapdragon = make_exec(tmp / "fb_snap", """#!/usr/bin/env bash
case "$*" in
  "devices") printf 'R5CN30SNAP01\\tfastboot\\n' ;;
  *"getvar product"*) echo "product: SM-G986U" >&2 ;;
  *"getvar version-bootloader"*) echo "version-bootloader: lk3rd-1.0" >&2 ;;
esac
""")
        fb_stock_bl = make_exec(tmp / "fb_stock_bl", """#!/usr/bin/env bash
case "$*" in
  "devices") printf 'R5CN30STOCK1\\tfastboot\\n' ;;
  *"getvar product"*) echo "product: y2s" >&2 ;;
  *"getvar version-bootloader"*) echo "version-bootloader: G985FXXSGHWD4" >&2 ;;
esac
""")
        fb_none = make_exec(tmp / "fb_none", "#!/usr/bin/env bash\nexit 0\n")
        fb_multi = make_exec(tmp / "fb_multi", "#!/usr/bin/env bash\nprintf 'DEV1\\tfastboot\\nDEV2\\tfastboot\\n'\n")
        curl_fail = make_exec(tmp / "curl_fail", "#!/usr/bin/env bash\nexit 22\n")

        sysfs_ok = make_sysfs(tmp / "sysfs_ok")
        sysfs_bad_uuid = make_sysfs(tmp / "sysfs_bad_uuid", bad_uuid=True)
        sysfs_dup_uuid = make_sysfs(tmp / "sysfs_dup_uuid", dup_uuid=True)
        sysfs_bad_size = make_sysfs(tmp / "sysfs_bad_size", bad_size=True)
        sysfs_bad_lk3rd = make_sysfs(tmp / "sysfs_bad_lk3rd", bad_lk3rd=True)
        sysfs_bad_boot = make_sysfs(tmp / "sysfs_bad_boot", bad_boot_name=True)
        sysfs_bad_bs = make_sysfs(tmp / "sysfs_bad_bs", bad_bs=True)

        work_base = tmp / "work_base"
        work_base.mkdir(mode=0o700)
        base_env = {
            "NAOMI_FASTBOOT_BIN": str(fb_ok),
            "NAOMI_FASTBOOT_GUARD_BIN": str(GUARD),
            "NAOMI_SYSFS_ROOT": str(sysfs_ok),
            "NAOMI_WORK_DIR": str(work_base),
        }

        # --- CLI & argument validation (05-09) ---
        run_case("CLI: --help prints usage", pinned_prod, ["--help"], base_env, 0, "NAOMI Automated Installer", tmp)
        run_case("CLI: no arguments exits rc=2", pinned_prod, [], base_env, 2, "Usage:", tmp)
        run_case("CLI: unknown argument rejected", pinned_prod, ["--bogus-flag"], base_env, 1, "Unknown argument", tmp)
        run_case("CLI: --user root rejected", pinned_prod, ["--check", "--user", "root"], base_env, 1, "Invalid target username", tmp)
        run_case("CLI: --user with shell metachars rejected", pinned_prod, ["--check", "--user", "bad;id"], base_env, 1, "Invalid target username", tmp)

        # --- Production signing trust-root fail-closed (10-14) ---
        for mode in ("--repair-boot", "--install", "--reinstall", "--rollback"):
            run_case(
                f"Trust root: unconfigured production key fails closed on {mode}",
                INSTALLER,
                [mode, "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_ok)],
                base_env,
                1,
                "Release signing trust root is not enrolled",
                tmp,
            )
        run_case(
            "Trust root: pinned pubkey SPKI SHA-256 mismatch fails closed",
            bad_fp_installer,
            ["--repair-boot", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_ok)],
            base_env,
            1,
            "Pinned release public key fingerprint mismatch",
            tmp,
        )

        # --- Synthetic qualification vs production signing separation (15-19) ---
        run_case(
            "Channel split: production installer rejects synthetic-qualification manifest",
            pinned_prod,
            ["--repair-boot", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_synth)],
            base_env,
            1,
            "Refusing non-production release_channel",
            tmp,
        )
        run_case(
            "Channel split: production installer ignores env NAOMI_ALLOW_SYNTHETIC_QUALIFICATION=1",
            pinned_prod,
            ["--repair-boot", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_synth)],
            {**base_env, "NAOMI_ALLOW_SYNTHETIC_QUALIFICATION": "1"},
            1,
            "Refusing non-production release_channel",
            tmp,
        )
        rel_bad_chan = tmp / "rel_bad_chan"
        shutil.copytree(rel_ok, rel_bad_chan)
        m_bad_chan = json.loads((rel_bad_chan / "release-manifest.json").read_text())
        m_bad_chan["release_channel"] = "staging"
        sign_manifest_raw(rel_bad_chan, rel_priv, m_bad_chan)
        run_case(
            "Channel split: unknown release_channel='staging' rejected",
            pinned_synth,
            ["--repair-boot", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_bad_chan)],
            base_env,
            1,
            "Invalid manifest release_channel",
            tmp,
        )
        run_case(
            "Channel split: synthetic test copy accepts synthetic-qualification manifest",
            pinned_synth,
            ["--repair-boot", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_synth)],
            base_env,
            0,
            "Release Channel: synthetic-qualification",
            tmp,
        )
        run_case(
            "Channel split: production installer accepts production manifest",
            pinned_prod,
            ["--repair-boot", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_ok)],
            base_env,
            0,
            "Release Channel: production",
            tmp,
        )

        # --- Positive dry-runs & N-007 manifest validation (20-38) ---
        run_case("Dry-run: --check valid device + UFS", pinned_prod, ["--check"], base_env, 0, "Pre-flight check passed", tmp)
        run_case("Dry-run: signed --install --dry-run", pinned_prod, ["--install", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_ok)], base_env, 0, "Skipping destructive execution", tmp)
        run_case("Dry-run: signed --reinstall --dry-run", pinned_prod, ["--reinstall", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_ok)], base_env, 0, "Skipping destructive execution", tmp)
        run_case("Dry-run: signed --rollback --dry-run", pinned_prod, ["--rollback", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_ok)], base_env, 0, "naomi-linux-sm-g985f-rollback.img", tmp)

        rel_noman = tmp / "rel_noman"
        shutil.copytree(rel_ok, rel_noman)
        (rel_noman / "release-manifest.json").unlink()
        run_case("N-007: reject missing release-manifest.json", pinned_prod, ["--repair-boot", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_noman)], base_env, 1, "Refused unsafe local release artifact", tmp)

        rel_nosig = tmp / "rel_nosig"
        shutil.copytree(rel_ok, rel_nosig)
        (rel_nosig / "release-manifest.json.sig").unlink()
        run_case("N-007: reject missing manifest signature", pinned_prod, ["--repair-boot", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_nosig)], base_env, 1, "Refused unsafe local release artifact", tmp)

        rel_rogue = tmp / "rel_rogue"
        build_signed_release(rel_rogue, rogue_priv, att_pub)
        run_case("N-007: reject rogue Ed25519 signer", pinned_prod, ["--repair-boot", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_rogue)], base_env, 1, "Manifest cryptographic signature verification FAILED", tmp)

        rel_tamper = tmp / "rel_tamper"
        shutil.copytree(rel_ok, rel_tamper)
        m = json.loads((rel_tamper / "release-manifest.json").read_text())
        m["kernel_release"] = "6.12.119-evil"
        (rel_tamper / "release-manifest.json").write_text(json.dumps(m))
        run_case("N-007: reject tampered manifest content", pinned_prod, ["--repair-boot", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_tamper)], base_env, 1, "Manifest cryptographic signature verification FAILED", tmp)

        run_case("N-007: reject version mix-and-match", pinned_prod, ["--repair-boot", "--dry-run", "--version", "v9.9.9-other", "--release-dir", str(rel_ok)], base_env, 1, "release_version mismatch", tmp)

        rel_minver = tmp / "rel_minver"
        build_signed_release(rel_minver, rel_priv, att_pub, min_inst="9.9.9")
        run_case("N-007: reject installer older than manifest minimum", pinned_prod, ["--repair-boot", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_minver)], base_env, 1, "older than manifest minimum", tmp)

        rel_badschema = tmp / "rel_badschema"
        shutil.copytree(rel_ok, rel_badschema)
        m_sc = json.loads((rel_badschema / "release-manifest.json").read_text())
        m_sc["schema_version"] = 2
        sign_manifest_raw(rel_badschema, rel_priv, m_sc)
        run_case("N-007: reject invalid schema_version=2", pinned_prod, ["--repair-boot", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_badschema)], base_env, 1, "Invalid manifest schema_version", tmp)

        rel_badmodel = tmp / "rel_badmodel"
        build_signed_release(rel_badmodel, rel_priv, att_pub, target_model="SM-G986U")
        run_case("N-007: reject wrong target_model in manifest", pinned_prod, ["--repair-boot", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_badmodel)], base_env, 1, "target_model mismatch", tmp)

        rel_badregex = tmp / "rel_badregex"
        shutil.copytree(rel_ok, rel_badregex)
        m_re = json.loads((rel_badregex / "release-manifest.json").read_text())
        m_re["target_product_regex"] = "^z3s$"
        sign_manifest_raw(rel_badregex, rel_priv, m_re)
        run_case("N-007: reject non-matching target_product_regex", pinned_prod, ["--repair-boot", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_badregex)], base_env, 1, "does not satisfy manifest target_product_regex", tmp)

        rel_negrb = tmp / "rel_negrb"
        shutil.copytree(rel_ok, rel_negrb)
        m_rb = json.loads((rel_negrb / "release-manifest.json").read_text())
        m_rb["rollback_policy"]["min_rollback_index"] = -1
        sign_manifest_raw(rel_negrb, rel_priv, m_rb)
        run_case("N-007: reject negative min_rollback_index", pinned_prod, ["--repair-boot", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_negrb)], base_env, 1, "Invalid or missing manifest rollback_policy", tmp)

        rel_rbmis = tmp / "rel_rbmis"
        shutil.copytree(rel_ok, rel_rbmis)
        m_rbm = json.loads((rel_rbmis / "release-manifest.json").read_text())
        m_rbm["rollback_policy"]["allowed_rollback_boot"] = "other.img"
        sign_manifest_raw(rel_rbmis, rel_priv, m_rbm)
        run_case("N-007: reject mismatched allowed_rollback_boot", pinned_prod, ["--repair-boot", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_rbmis)], base_env, 1, "allowed_rollback_boot mismatch", tmp)

        rel_trav = tmp / "rel_trav"
        shutil.copytree(rel_ok, rel_trav)
        m_tr = json.loads((rel_trav / "release-manifest.json").read_text())
        m_tr["artifacts"]["../evil.img"] = {"sha256": "0" * 64, "size": 10}
        sign_manifest_raw(rel_trav, rel_priv, m_tr)
        run_case("N-007: reject path-traversal filename in manifest", pinned_prod, ["--repair-boot", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_trav)], base_env, 1, "Unsafe artifact filename", tmp)

        rel_corrupt_sz = tmp / "rel_corrupt_sz"
        shutil.copytree(rel_ok, rel_corrupt_sz)
        (rel_corrupt_sz / "naomi-linux-sm-g985f-boot.img").write_bytes(b"CORRUPT")
        run_case("N-007: reject corrupt artifact size", pinned_prod, ["--repair-boot", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_corrupt_sz)], base_env, 1, "Size mismatch", tmp)

        rel_corrupt_sha = tmp / "rel_corrupt_sha"
        shutil.copytree(rel_ok, rel_corrupt_sha)
        orig_sz = (rel_corrupt_sha / "naomi-linux-sm-g985f-boot.img").stat().st_size
        (rel_corrupt_sha / "naomi-linux-sm-g985f-boot.img").write_bytes(b"Z" * orig_sz)
        run_case("N-007: reject same-size corrupted artifact SHA-256", pinned_prod, ["--repair-boot", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_corrupt_sha)], base_env, 1, "Checksum mismatch", tmp)

        # --- N-008 Private Staging & TOCTOU (39-50) ---
        assert list(work_base.iterdir()) == [], f"Staging leak: {list(work_base.iterdir())}"
        record_pass("N-008: private staging cleanup trap leaves zero leftover dirs")

        bad_work_777 = tmp / "work_0777"
        bad_work_777.mkdir(mode=0o777)
        bad_work_777.chmod(0o777)
        run_case("N-008: reject world-writable 0777 NAOMI_WORK_DIR", pinned_prod, ["--check"], {**base_env, "NAOMI_WORK_DIR": str(bad_work_777)}, 1, "unsafe permissions", tmp)

        bad_work_770 = tmp / "work_0770"
        bad_work_770.mkdir(mode=0o770)
        bad_work_770.chmod(0o770)
        run_case("N-008: reject group-writable 0770 NAOMI_WORK_DIR", pinned_prod, ["--check"], {**base_env, "NAOMI_WORK_DIR": str(bad_work_770)}, 1, "unsafe permissions", tmp)

        sym_work = tmp / "work_symlink"
        sym_work.symlink_to(work_base)
        run_case("N-008: reject symlinked NAOMI_WORK_DIR", pinned_prod, ["--check"], {**base_env, "NAOMI_WORK_DIR": str(sym_work)}, 1, "symlink component", tmp)

        run_case("N-008: reject '..' traversal in NAOMI_WORK_DIR", pinned_prod, ["--check"], {**base_env, "NAOMI_WORK_DIR": str(work_base / ".." / "work_base")}, 1, "Unsafe NAOMI_WORK_DIR", tmp)

        file_work = tmp / "work_file"
        file_work.write_text("not a dir\n", encoding="utf-8")
        run_case("N-008: reject non-directory NAOMI_WORK_DIR", pinned_prod, ["--check"], {**base_env, "NAOMI_WORK_DIR": str(file_work)}, 1, "Unsafe NAOMI_WORK_DIR", tmp)

        sym_rel = tmp / "rel_dir_symlink"
        sym_rel.symlink_to(rel_ok)
        run_case("N-008: reject symlinked --release-dir", pinned_prod, ["--repair-boot", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(sym_rel)], base_env, 1, "Refused unsafe local release artifact", tmp)

        rel_sym = tmp / "rel_sym"
        shutil.copytree(rel_ok, rel_sym)
        (rel_sym / "naomi-linux-sm-g985f-boot.img").unlink()
        (rel_sym / "naomi-linux-sm-g985f-boot.img").symlink_to(rel_ok / "naomi-linux-sm-g985f-boot.img")
        run_case("N-008: reject symlinked release artifact", pinned_prod, ["--repair-boot", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_sym)], base_env, 1, "Refused unsafe local release artifact", tmp)

        rel_hl = tmp / "rel_hl"
        shutil.copytree(rel_ok, rel_hl)
        os.link(rel_hl / "naomi-linux-sm-g985f-boot.img", rel_hl / "hardlink_alias")
        run_case("N-008: reject hard-linked release artifact", pinned_prod, ["--repair-boot", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_hl)], base_env, 1, "Refused unsafe local release artifact", tmp)

        rel_fifo = tmp / "rel_fifo"
        shutil.copytree(rel_ok, rel_fifo)
        (rel_fifo / "naomi-linux-sm-g985f-boot.img").unlink()
        os.mkfifo(rel_fifo / "naomi-linux-sm-g985f-boot.img")
        run_case("N-008: reject FIFO non-regular release artifact", pinned_prod, ["--repair-boot", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_fifo)], base_env, 1, "Refused unsafe local release artifact", tmp)

        fb_log.write_text("", encoding="utf-8")

        def tamper_boot(_out: str):
            staged = list(work_base.iterdir())[0] / "naomi-linux-sm-g985f-boot.img"
            staged.chmod(0o600)
            staged.write_bytes(b"X" * staged.stat().st_size)
            staged.chmod(0o400)

        run_pty_case(
            "N-008: reject confirmation-window TOCTOU swap before fastboot flash",
            pinned_prod,
            ["--repair-boot", "--version", TEST_VERSION, "--release-dir", str(rel_ok)],
            base_env,
            1,
            "Point-of-use verification FAILED",
            tmp,
            on_prompt=tamper_boot,
        )
        assert "flash boot" not in fb_log.read_text(), "fastboot flash MUST NOT execute after TOCTOU swap"
        record_pass("N-008: confirmed zero fastboot flash calls after TOCTOU swap")

        # --- Independent Fastboot Guard Tests (51-68) ---
        reg_img = tmp / "guard-boot.img"
        reg_img.write_bytes(b"IMG")
        sym_img = tmp / "guard-boot-sym.img"
        sym_img.symlink_to(reg_img)

        run_guard_case("Guard RO: allow 'devices'", "read-only", fb_ok, ["devices"], 0, "R5CN30TEST01")
        run_guard_case("Guard RO: allow '-s SER getvar product'", "read-only", fb_ok, ["-s", "R5CN30TEST01", "getvar", "product"], 0, "product: y2s")
        run_guard_case("Guard RO: allow '-s SER getvar version-bootloader'", "read-only", fb_ok, ["-s", "R5CN30TEST01", "getvar", "version-bootloader"], 0, "lk3rd")
        run_guard_case("Guard RO: block 'flash boot'", "read-only", fb_ok, ["flash", "boot", str(reg_img)], 1, "denied in read-only mode")
        run_guard_case("Guard RO: block 'boot <img'>", "read-only", fb_ok, ["boot", str(reg_img)], 1, "denied in read-only mode")
        run_guard_case("Guard RO: block 'reboot'", "read-only", fb_ok, ["reboot"], 1, "denied in read-only mode")
        run_guard_case("Guard RO: block 'erase boot'", "read-only", fb_ok, ["erase", "boot"], 1, "Disallowed fastboot subcommand")
        run_guard_case("Guard RO: block 'flashing unlock'", "read-only", fb_ok, ["flashing", "unlock"], 1, "Disallowed fastboot subcommand")
        run_guard_case("Guard RO: block 'oem unlock'", "read-only", fb_ok, ["oem", "unlock"], 1, "Disallowed fastboot subcommand")
        run_guard_case("Guard SF: allow 'flash boot <regular>'", "safe-flash", fb_ok, ["-s", "R5CN30TEST01", "flash", "boot", str(reg_img)], 0, "MOCK_FB:")
        run_guard_case("Guard SF: allow 'boot <regular>'", "safe-flash", fb_ok, ["-s", "R5CN30TEST01", "boot", str(reg_img)], 0, "MOCK_FB:")
        run_guard_case("Guard SF: allow 'reboot'", "safe-flash", fb_ok, ["-s", "R5CN30TEST01", "reboot"], 0, "MOCK_FB:")
        run_guard_case("Guard SF: block protected 'flash sboot'", "safe-flash", fb_ok, ["flash", "sboot", str(reg_img)], 1, "Only 'flash boot <image>' is permitted")
        run_guard_case("Guard SF: block protected 'flash efs'", "safe-flash", fb_ok, ["flash", "efs", str(reg_img)], 1, "Only 'flash boot <image>' is permitted")
        run_guard_case("Guard SF: block protected 'flash lk3rd'", "safe-flash", fb_ok, ["flash", "lk3rd", str(reg_img)], 1, "Only 'flash boot <image>' is permitted")
        run_guard_case("Guard SF: block protected 'flash vbmeta'", "safe-flash", fb_ok, ["flash", "vbmeta", str(reg_img)], 1, "Only 'flash boot <image>' is permitted")
        run_guard_case("Guard SF: block symlink image in 'flash boot'", "safe-flash", fb_ok, ["flash", "boot", str(sym_img)], 1, "regular non-symlink")
        run_guard_case("Guard SF: block '--disable-verity' flag", "safe-flash", fb_ok, ["--disable-verity", "flash", "boot", str(reg_img)], 1, "Forbidden fastboot flag")

        # --- Real Recovery Attestation Tool Tests (69-72) ---
        ver_file = tmp / "rec_ver"
        ver_file.write_text(TEST_VERSION + "\n", encoding="utf-8")
        ser_file = tmp / "rec_serial"
        ser_file.write_bytes(b"R5CN30TEST01\x00")
        nonce_hex = "ab" * 32
        att_env = {
            **os.environ,
            "NAOMI_RECOVERY_ATTEST_KEY": str(att_priv),
            "NAOMI_RECOVERY_VERSION_FILE": str(ver_file),
            "NAOMI_RECOVERY_SERIAL_FILE": str(ser_file),
        }
        res_att = subprocess.run([sys.executable, str(ATTEST_TOOL), "--serial", "R5CN30TEST01", "--nonce", nonce_hex], env=att_env, capture_output=True, text=True, check=True)
        raw_sig = base64.b64decode(res_att.stdout.strip(), validate=True)
        assert len(raw_sig) == 64
        msg_f = tmp / "att_verify_msg"
        sig_f = tmp / "att_verify_sig"
        msg_f.write_text(f"naomi-recovery-attest-v1\nserial=R5CN30TEST01\nnonce={nonce_hex}\nversion={TEST_VERSION}\n", encoding="utf-8")
        sig_f.write_bytes(raw_sig)
        subprocess.run(["openssl", "pkeyutl", "-verify", "-pubin", "-inkey", str(att_pub), "-rawin", "-in", str(msg_f), "-sigfile", str(sig_f)], check=True)
        record_pass("Attest tool: valid serial + nonce signs verifiable 64-byte Ed25519 signature")

        res_bad_ser = subprocess.run([sys.executable, str(ATTEST_TOOL), "--serial", "SPOOFED999", "--nonce", nonce_hex], env=att_env, capture_output=True, text=True)
        assert res_bad_ser.returncode != 0 and "mismatch" in res_bad_ser.stderr
        record_pass("Attest tool: mismatched device serial fails closed")

        res_bad_nonce = subprocess.run([sys.executable, str(ATTEST_TOOL), "--serial", "R5CN30TEST01", "--nonce", "short"], env=att_env, capture_output=True, text=True)
        assert res_bad_nonce.returncode != 0 and "Invalid nonce" in res_bad_nonce.stderr
        record_pass("Attest tool: malformed nonce fails closed")

        res_nokey = subprocess.run([sys.executable, str(ATTEST_TOOL), "--serial", "R5CN30TEST01", "--nonce", nonce_hex], env={**att_env, "NAOMI_RECOVERY_ATTEST_KEY": str(tmp / "missing.pem")}, capture_output=True, text=True)
        assert res_nokey.returncode != 0 and "Missing recovery attestation" in res_nokey.stderr
        record_pass("Attest tool: missing attestation key fails closed")

        # --- N-010 Recovery SSH, Attestation, Remote UFS & Pubkey Tests (73-82) ---
        ssh_log = tmp / "ssh.log"
        mkfs_marker = tmp / "mkfs_called"

        def make_fake_ssh_scp(mode: str, remote_sysfs: Path, sign_key: Path = att_priv):
            fake_ssh = make_exec(tmp / f"ssh_{mode}", f"""#!/usr/bin/env python3
import base64, os, subprocess, sys
args = sys.argv[1:]
with open({str(ssh_log)!r}, "a") as lf:
    lf.write("SSH: " + " ".join(args) + "\\n")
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
kh = next((a.split("=", 1)[1] for a in args if a.startswith("UserKnownHostsFile=")), None)
if not kh or not os.path.isfile(kh) or {TEST_HOST_PUBKEY!r} not in open(kh).read():
    sys.stderr.write("BAD_KNOWN_HOSTS\\n")
    sys.exit(255)
if {mode!r} == "bad_hostkey":
    sys.stderr.write("Host key verification failed.\\n")
    sys.exit(255)
idx = next(i for i, a in enumerate(args) if a.startswith("root@"))
rem_cmd = args[idx + 1:]
if rem_cmd and rem_cmd[0] == "/usr/local/sbin/naomi-recovery-attest":
    if {mode!r} == "empty_attest":
        sys.exit(0)
    if {mode!r} == "bad_b64":
        print("NOT!VALID!BASE64")
        sys.exit(0)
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
        sig = subprocess.check_output(["openssl", "pkeyutl", "-sign", "-inkey", {str(sign_key)!r}, "-rawin", "-in", mf.name])
    print(base64.b64encode(sig).decode())
    sys.exit(0)
if rem_cmd[:2] == ["sh", "-s"]:
    script = sys.stdin.read().replace('[ -b "/dev/disk/by-partuuid/${{EXP_UUID}}" ]', 'true')
    env = os.environ.copy()
    env["NAOMI_REMOTE_SYSFS_ROOT"] = {str(remote_sysfs)!r}
    sys.exit(subprocess.run(["sh", "-s", *rem_cmd[2:]], input=script, text=True, env=env).returncode)
if rem_cmd[:2] == ["bash", "-s"]:
    script = sys.stdin.read()
    with open({str(mkfs_marker)!r}, "w") as mf:
        mf.write("CALLED\\nARGS=" + repr(rem_cmd[2:]) + "\\n")
    assert "authorized_keys" in script
    print("PROVISION_OK")
    sys.exit(0)
sys.exit(1)
""")
            fake_scp = make_exec(tmp / f"scp_{mode}", f"""#!/usr/bin/env python3
import sys
joined = " ".join(sys.argv[1:])
for req in ("StrictHostKeyChecking=yes", "BatchMode=yes", "PasswordAuthentication=no", "IdentitiesOnly=yes"):
    if req not in joined:
        sys.stderr.write(f"SCP_MISSING_OPT: {{req}}\\n")
        sys.exit(255)
with open({str(ssh_log)!r}, "a") as lf:
    lf.write("SCP: " + joined + "\\n")
sys.exit(0)
""")
            return fake_ssh, fake_scp

        run_pty_case("N-010: reject missing --recovery-identity", pinned_prod, ["--install", "--version", TEST_VERSION, "--release-dir", str(rel_ok)], base_env, 1, "requires an explicit client identity key", tmp)
        run_pty_case("N-010: reject 0644 --recovery-identity", pinned_prod, ["--install", "--version", TEST_VERSION, "--release-dir", str(rel_ok), "--recovery-identity", str(rec_id_0644)], base_env, 1, "Unsafe --recovery-identity key", tmp)
        run_pty_case("N-010: reject 0640 --recovery-identity", pinned_prod, ["--install", "--version", TEST_VERSION, "--release-dir", str(rel_ok), "--recovery-identity", str(rec_id_0640)], base_env, 1, "Unsafe --recovery-identity key", tmp)
        run_pty_case("N-010: reject symlinked --recovery-identity", pinned_prod, ["--install", "--version", TEST_VERSION, "--release-dir", str(rel_ok), "--recovery-identity", str(rec_id_sym)], base_env, 1, "Unsafe --recovery-identity key", tmp)
        run_pty_case("N-010: reject hard-linked --recovery-identity", pinned_prod, ["--install", "--version", TEST_VERSION, "--release-dir", str(rel_ok), "--recovery-identity", str(rec_id_hl)], base_env, 1, "Unsafe --recovery-identity key", tmp)
        run_case("N-010: reject invalid --ssh-pubkey", pinned_prod, ["--install", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_ok), "--ssh-pubkey", str(bad_pubkey)], base_env, 1, "Invalid --ssh-pubkey", tmp)
        run_case("N-010: reject multi-line --ssh-pubkey", pinned_prod, ["--install", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_ok), "--ssh-pubkey", str(multi_pubkey)], base_env, 1, "Invalid --ssh-pubkey", tmp)
        run_case("N-010: reject symlinked --ssh-pubkey", pinned_prod, ["--install", "--dry-run", "--version", TEST_VERSION, "--release-dir", str(rel_ok), "--ssh-pubkey", str(sym_pubkey)], base_env, 1, "Invalid --ssh-pubkey", tmp)

        for label, mode, rsys, skey, expect_msg in [
            ("N-010: reject unknown/changed recovery SSH host key", "bad_hostkey", sysfs_ok, att_priv, "Recovery SSH connection or attestation failed"),
            ("N-010: reject wrong fastboot serial in attestation", "wrong_serial", sysfs_ok, att_priv, "Recovery session attestation FAILED"),
            ("N-010: reject wrong nonce in attestation", "wrong_nonce", sysfs_ok, att_priv, "Recovery session attestation FAILED"),
            ("N-010: reject rogue attestation signer", "ok", sysfs_ok, rogue_att_priv, "Recovery session attestation FAILED"),
            ("N-010: reject empty attestation response", "empty_attest", sysfs_ok, att_priv, "Empty recovery session attestation"),
            ("N-010: reject malformed base64 attestation", "bad_b64", sysfs_ok, att_priv, "Malformed base64 recovery attestation"),
            ("N-010: reject duplicate PARTUUID on remote UFS", "ok", sysfs_dup_uuid, att_priv, "Remote UFS geometry verification FAILED"),
            ("N-010: reject UFS size mismatch on remote UFS", "ok", sysfs_bad_size, att_priv, "Remote UFS geometry verification FAILED"),
            ("N-010: reject wrong sda13 PARTNAME on remote UFS", "ok", sysfs_bad_lk3rd, att_priv, "Remote UFS geometry verification FAILED"),
            ("N-010: reject wrong sda33 PARTNAME on remote UFS", "ok", sysfs_bad_boot, att_priv, "Remote UFS geometry verification FAILED"),
            ("N-010: reject wrong logical block size on remote UFS", "ok", sysfs_bad_bs, att_priv, "Remote UFS geometry verification FAILED"),
        ]:
            if mkfs_marker.exists():
                mkfs_marker.unlink()
            f_ssh, f_scp = make_fake_ssh_scp(mode, rsys, skey)
            run_pty_case(
                label, pinned_prod,
                ["--install", "--version", TEST_VERSION, "--release-dir", str(rel_ok), "--recovery-identity", str(rec_id)],
                {**base_env, "NAOMI_SSH_BIN": str(f_ssh), "NAOMI_SCP_BIN": str(f_scp)},
                1, expect_msg, tmp,
            )
            assert not mkfs_marker.exists(), f"Destructive provisioning MUST NOT run on failure ({label})"

        # --- Positive End-to-End PTY Flows & Confirmation Abort (92->check exact count) ---
        if mkfs_marker.exists():
            mkfs_marker.unlink()
        f_ssh_ok, f_scp_ok = make_fake_ssh_scp("ok", sysfs_ok, att_priv)
        out_inst = run_pty_case(
            "E2E: full authenticated --install with --ssh-pubkey & AVB notice",
            pinned_prod,
            ["--install", "--version", TEST_VERSION, "--release-dir", str(rel_ok), "--recovery-identity", str(rec_id), "--ssh-pubkey", str(user_pubkey)],
            {**base_env, "NAOMI_SSH_BIN": str(f_ssh_ok), "NAOMI_SCP_BIN": str(f_scp_ok)},
            0, "Fresh installation complete", tmp,
        )
        assert "Unsigned AVB hash footer" in out_inst
        assert mkfs_marker.exists() and TEST_KREL in mkfs_marker.read_text()
        expected_b64 = base64.b64encode(user_pubkey.read_bytes().strip() + b"\n").decode()
        assert expected_b64 in mkfs_marker.read_text()
        record_pass("E2E: verified dynamic kernel_release, AVB notice & --ssh-pubkey payload")

        run_pty_case(
            "E2E: full authenticated --reinstall passes",
            pinned_prod,
            ["--reinstall", "--version", TEST_VERSION, "--release-dir", str(rel_ok), "--recovery-identity", str(rec_id)],
            {**base_env, "NAOMI_SSH_BIN": str(f_ssh_ok), "NAOMI_SCP_BIN": str(f_scp_ok)},
            0, "Clean reinstall complete", tmp,
        )

        fb_log.write_text("", encoding="utf-8")
        run_pty_case(
            "E2E: --repair-boot aborts cleanly when user types 'no'",
            pinned_prod,
            ["--repair-boot", "--version", TEST_VERSION, "--release-dir", str(rel_ok)],
            base_env, 1, "Aborted by user", tmp, reply_text=b"no\n",
        )
        assert "flash boot" not in fb_log.read_text()
        record_pass("E2E: confirmed zero fastboot flash calls when user declines")

        run_pty_case(
            "E2E: --repair-boot flashes boot & reboots on YES",
            pinned_prod,
            ["--repair-boot", "--version", TEST_VERSION, "--release-dir", str(rel_ok)],
            base_env, 0, "Boot repair complete", tmp,
        )
        run_pty_case(
            "E2E: --rollback flashes rollback boot & reboots on YES",
            pinned_prod,
            ["--rollback", "--version", TEST_VERSION, "--release-dir", str(rel_ok)],
            base_env, 0, "Rollback complete", tmp,
        )

        # --- Hardware, Host & Network Regressions ---
        run_case("Regress: reject unsupported model (z3s)", pinned_prod, ["--check"], {**base_env, "NAOMI_FASTBOOT_BIN": str(fb_wrong_model)}, 1, "Unsupported or ambiguous device product", tmp)
        run_case("Regress: reject Snapdragon model (SM-G986U)", pinned_prod, ["--check"], {**base_env, "NAOMI_FASTBOOT_BIN": str(fb_snapdragon)}, 1, "Unsupported or ambiguous device product", tmp)
        run_case("Regress: reject non-LK3rd stock bootloader", pinned_prod, ["--check"], {**base_env, "NAOMI_FASTBOOT_BIN": str(fb_stock_bl)}, 1, "Unsupported bootloader", tmp)
        run_case("Regress: reject zero connected fastboot devices", pinned_prod, ["--check"], {**base_env, "NAOMI_FASTBOOT_BIN": str(fb_none)}, 1, "No fastboot device detected", tmp)
        run_case("Regress: reject multiple connected fastboot devices", pinned_prod, ["--check"], {**base_env, "NAOMI_FASTBOOT_BIN": str(fb_multi)}, 1, "Multiple fastboot devices detected", tmp)
        run_case("Regress: reject interrupted download", pinned_prod, ["--repair-boot", "--dry-run", "--version", TEST_VERSION, "--release-url", "https://example.invalid/r"], {**base_env, "NAOMI_CURL_BIN": str(curl_fail)}, 1, "Download failed", tmp)
        run_case("Regress: reject insufficient host storage", pinned_prod, ["--check"], {**base_env, "NAOMI_MIN_FREE_MB": "999999999"}, 1, "Insufficient host storage", tmp)
        run_case("Regress: reject missing host dependency", pinned_prod, ["--check"], {**base_env, "NAOMI_FASTBOOT_BIN": "nonexistent_fastboot_bin_xyz"}, 1, "Missing required host dependencies", tmp)
        run_case("Regress: reject bad local PARTUUID", pinned_prod, ["--check"], {**base_env, "NAOMI_SYSFS_ROOT": str(sysfs_bad_uuid)}, 1, "PARTUUID/PARTN mismatch", tmp)

        print(f"\nALL {PASS_COUNT} M5 INSTALLER OFFLINE SECURITY, NEGATIVE & REGRESSION TESTS PASSED.")


if __name__ == "__main__":
    main()
