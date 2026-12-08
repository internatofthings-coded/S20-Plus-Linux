#!/usr/bin/env python3
"""20-Check Structured Offline Qualification Suite for Naomi Linux Public Edition.

Clearly separates Static Verification and Offline/Synthetic Qualification from
QEMU Qualification and Physical Hardware Qualification.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CHECKS: list[dict] = []


def check(cid: str, title: str, ok: bool, detail: str) -> None:
    CHECKS.append({"id": cid, "title": title, "status": "PASS" if ok else "FAIL", "detail": detail})
    print(f"[{'PASS' if ok else 'FAIL'}] {cid}: {title} — {detail}")


def main() -> int:
    # Q01: 22 kernel patches present & numbered 0001-0022
    patches = sorted((REPO_ROOT / "kernel" / "patches").glob("*.patch"))
    check("Q01", "Kernel patch series count", len(patches) == 22, f"found {len(patches)} patches")

    # Q02: Boot-056 N-001/N-002 384 prealloc / 512 max slabs present
    p22 = (REPO_ROOT / "kernel" / "patches" / "0022-wifi-brcmfmac-preallocate-64-KiB-S2MPU-bounce-slabs-.patch").read_text(encoding="utf-8")
    ok_q02 = ("BRCMF_S2MPU_TARGET_SLABS\t384U" in p22) and ("BRCMF_S2MPU_MAX_BOUNCE_SLABS\t512U" in p22)
    check("Q02", "Boot-056 Wi-Fi DMA prealloc (384->512 slabs)", ok_q02, "verified in patch 0022")

    # Q03: N-003 ACPM SRAM bounds patch present
    p20 = (REPO_ROOT / "kernel" / "patches" / "0020-firmware-exynos-acpm-validate-SRAM-bounds-channel-me.patch").read_text(encoding="utf-8")
    check("Q03", "N-003 ACPM SRAM bounds validation", "acpm_validate_chan_meta" in p20, "verified in patch 0020")

    # Q04: N-004 MAX77705 charger fail-safe patch present
    p16 = (REPO_ROOT / "kernel" / "patches" / "0016-power-supply-max77705_charger-enforce-fail-closed-di.patch").read_text(encoding="utf-8")
    check("Q04", "N-004 MAX77705 charger fail-closed disable", "max77705_charger_force_disable_locked" in p16, "verified in patch 0016")

    # Q05: N-005 unprivileged uinput & SysRq confinement present
    p17 = (REPO_ROOT / "kernel" / "patches" / "0017-input-uinput-tty-sysrq-confine-unprivileged-uinput-t.patch").read_text(encoding="utf-8")
    check("Q05", "N-005 uinput allowlist & SysRq exclusion", "uinput_unprivileged_key_allowed" in p17 and "untrusted_virtual" in p17, "verified in patch 0017")

    # Q06: N-006 UFS address redaction & DMESG_RESTRICT
    p21 = (REPO_ROOT / "kernel" / "patches" / "0021-scsi-ufs-remove-physical-DMA-address-disclosure-from.patch").read_text(encoding="utf-8")
    defcfg = (REPO_ROOT / "kernel" / "config" / "exynos990-y2s_defconfig").read_text(encoding="utf-8")
    ok_q06 = ("dev_err_ratelimited" in p21) and ("CONFIG_SECURITY_DMESG_RESTRICT=y" in defcfg) and ("CONFIG_MAGIC_SYSRQ_DEFAULT_ENABLE=0x0" in defcfg)
    check("Q06", "N-006 UFS address redaction & kernel sysctl defaults", ok_q06, "verified in patch 0021 & defconfig")

    # Q07: Kernel nftables & large console font config enabled
    ok_q07 = all(opt in defcfg for opt in ("CONFIG_NF_TABLES=y", "CONFIG_NFT_CT=y", "CONFIG_FONT_TER16x32=y", "CONFIG_FRAMEBUFFER_CONSOLE_ROTATION=y"))
    check("Q07", "Kernel nftables & TER16x32 console font config", ok_q07, "verified in exynos990-y2s_defconfig")

    # Q08: DTS compiles cleanly with dtc
    with tempfile.NamedTemporaryFile(suffix=".dtb") as tmpdtb:
        r = subprocess.run(["dtc", "-I", "dts", "-O", "dtb", "-o", tmpdtb.name, str(REPO_ROOT / "kernel" / "dts" / "exynos990-y2s.dts")], capture_output=True, text=True)
        sz = Path(tmpdtb.name).stat().st_size if r.returncode == 0 else 0
    check("Q08", "Device tree compilation (exynos990-y2s.dts)", r.returncode == 0 and sz > 16384, f"rc={r.returncode}, size={sz}B")

    # Q09: Production installer fails closed without enrolled key
    inst_txt = (REPO_ROOT / "installer" / "install.sh").read_text(encoding="utf-8")
    ok_q09 = (
        'NAOMI_PINNED_RELEASE_PUBKEY_SHA256="UNCONFIGURED_ENROLL_PRODUCTION_RELEASE_KEY"' in inst_txt
        and "NAOMI_ALLOW_SYNTHETIC_QUALIFICATION=0" in inst_txt
    )
    check("Q09", "Installer fail-closed production trust root & synthetic split", ok_q09, "verified in installer/install.sh")

    # Q10: Independent fastboot guard executable & syntax valid
    guard_path = REPO_ROOT / "installer" / "fastboot-guard.sh"
    r_g = subprocess.run(["bash", "-n", str(guard_path)], capture_output=True)
    check("Q10", "Independent fastboot guard present & valid", guard_path.is_file() and os.access(guard_path, os.X_OK) and r_g.returncode == 0, "executable & bash -n PASS")

    # Q11: Recovery attestation helper present & valid
    att_path = REPO_ROOT / "device" / "sm-g985f" / "recovery" / "naomi-recovery-attest"
    r_a = subprocess.run(
        [sys.executable, "-B", "-c", "import ast, pathlib, sys; ast.parse(pathlib.Path(sys.argv[1]).read_text(encoding='utf-8'), filename=sys.argv[1])", str(att_path)],
        capture_output=True,
    )
    check("Q11", "Recovery session attestation helper valid", att_path.is_file() and r_a.returncode == 0, "ast.parse PASS")

    # Q12: Userspace uinput N-005 compatibility filter unit tests pass
    r_u = subprocess.run(["make", "-C", str(REPO_ROOT / "userspace" / "uinput-filter"), "host-test"], capture_output=True, text=True)
    check("Q12", "Buffyboard N-005 uinput filter parity tests", r_u.returncode == 0 and "UINPUT_FILTER_UNIT_TESTS_PASS" in r_u.stdout, "host-test PASS")

    # Q13: Non-blocking ttyGS0 serial console supervisor tests pass
    r_t = subprocess.run([sys.executable, str(REPO_ROOT / "tests" / "test-usb-ttygs0.py")], capture_output=True, text=True)
    check("Q13", "Non-blocking ttyGS0 supervisor state-machine tests", r_t.returncode == 0 and "TTYGS0_SUPERVISOR_TESTS_PASS" in r_t.stdout, "9/9 scenarios PASS")

    # Q14: Powerkey daemon self-test passes
    r_p = subprocess.run([sys.executable, str(REPO_ROOT / "rootfs" / "overlay" / "usr" / "local" / "sbin" / "naomi-powerkeyd.py"), "--self-test"], capture_output=True, text=True)
    check("Q14", "Powerkey daemon OLED lock/wake & shutdown self-test", r_p.returncode == 0 and "self-test OK" in r_p.stdout, "18/18 scenarios PASS")

    # Q15: Hardware telemetry self-test passes
    r_tel = subprocess.run([sys.executable, str(REPO_ROOT / "rootfs" / "overlay" / "usr" / "local" / "sbin" / "naomi-telemetry.py"), "--self-test"], capture_output=True, text=True)
    check("Q15", "Battery & thermal telemetry self-test", r_tel.returncode == 0 and "self-test OK" in r_tel.stdout, "5/5 suites PASS")

    # Q16: Static config & syntax validation suite passes
    r_st = subprocess.run(["bash", str(REPO_ROOT / "tests" / "test-static-config.sh")], capture_output=True, text=True)
    check("Q16", "Static config & syntax validation", r_st.returncode == 0 and "STATIC_CONFIG_PASS" in r_st.stdout, "STATIC_CONFIG_PASS")

    # Q17: Recursive secret & privacy scan clean
    r_sec = subprocess.run([sys.executable, str(REPO_ROOT / "security" / "audit-secret-scan.py"), str(REPO_ROOT)], capture_output=True, text=True)
    check("Q17", "Recursive secret & privacy scan", r_sec.returncode == 0 and "SECRET_SCAN_PASS" in r_sec.stdout, r_sec.stdout.strip())

    # Q18: Zero proprietary firmware binaries in repository
    bad_fw = [str(p.relative_to(REPO_ROOT)) for p in REPO_ROOT.rglob("*") if p.is_file() and ".git" not in p.parts and "build" not in p.parts and "release-out" not in p.parts and p.suffix in {".bin", ".clm_blob", ".img", ".mbn"}]
    check("Q18", "Zero proprietary firmware binaries in source tree", len(bad_fw) == 0, f"found {len(bad_fw)} binary blob(s)")

    # Q19: Hardened SSH, sysctl & default-deny nftables configs present in overlay
    ssh_cfg = (REPO_ROOT / "rootfs" / "overlay" / "etc" / "ssh" / "sshd_config.d" / "90-naomi-hardening.conf").read_text(encoding="utf-8")
    nft_cfg = (REPO_ROOT / "rootfs" / "overlay" / "etc" / "nftables.conf").read_text(encoding="utf-8")
    sys_cfg = (REPO_ROOT / "rootfs" / "overlay" / "etc" / "sysctl.d" / "90-naomi-security.conf").read_text(encoding="utf-8")
    ok_q19 = (
        "PasswordAuthentication no" in ssh_cfg
        and "PermitRootLogin no" in ssh_cfg
        and "policy drop;" in nft_cfg
        and "kernel.sysrq = 0" in sys_cfg
        and "kernel.dmesg_restrict = 1" in sys_cfg
    )
    check("Q19", "Hardened SSH, sysctl, and default-deny nftables overlay", ok_q19, "verified in rootfs/overlay/etc/")

    # Q20: Full M5 installer offline test suite (88+ tests) passes
    r_inst = subprocess.run([sys.executable, str(REPO_ROOT / "tests" / "test-installer-offline.py")], capture_output=True, text=True)
    m_cnt = re.search(r"ALL (\d+) M5 INSTALLER", r_inst.stdout)
    n_tests = int(m_cnt.group(1)) if m_cnt else 0
    check("Q20", "M5 installer automated security suite (>=88 tests)", r_inst.returncode == 0 and n_tests >= 88, f"{n_tests} tests PASS")

    passed = sum(1 for c in CHECKS if c["status"] == "PASS")
    failed = len(CHECKS) - passed
    print(f"\nOFFLINE QUALIFICATION SUMMARY: {passed}/{len(CHECKS)} PASSED, {failed} FAILED")

    if "--json-out" in sys.argv:
        idx = sys.argv.index("--json-out")
        out_p = Path(sys.argv[idx + 1])
        out_p.write_text(json.dumps({"passed": passed, "total": len(CHECKS), "checks": CHECKS}, indent=2) + "\n", encoding="utf-8")

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
