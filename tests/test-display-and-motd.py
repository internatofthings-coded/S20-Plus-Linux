#!/usr/bin/env python3
"""Unit tests for Naomi Linux display/font/OSK layout manager and adaptive MOTD (Phase D)."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DISPLAY_CTL = REPO_ROOT / "rootfs" / "overlay" / "usr" / "local" / "sbin" / "naomi-display-ctl"
MOTD_BIN = REPO_ROOT / "rootfs" / "overlay" / "usr" / "local" / "bin" / "naomi-motd"

ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="naomi-phase-d-test.") as td:
        tmp = Path(td)
        sysfs = tmp / "sys"
        proc = tmp / "proc"
        etc = tmp / "etc"
        for d in (
            sysfs / "class/graphics/fb0",
            sysfs / "class/graphics/fbcon",
            sysfs / "class/power_supply/max170xx_battery",
            sysfs / "class/thermal/thermal_zone0",
            sysfs / "class/thermal/thermal_zone1",
            sysfs / "class/net/usb0",
            proc,
            etc,
        ):
            d.mkdir(parents=True, exist_ok=True)

        # Synthetic SM-G985F 1440x3200 portrait framebuffer
        (sysfs / "class/graphics/fb0/virtual_size").write_text("1440,3200\n", encoding="utf-8")
        (sysfs / "class/graphics/fbcon/rotate").write_text("0\n", encoding="utf-8")

        # Synthetic battery, thermal, proc, etc
        (sysfs / "class/power_supply/max170xx_battery/type").write_text("Battery\n", encoding="utf-8")
        (sysfs / "class/power_supply/max170xx_battery/capacity").write_text("82\n", encoding="utf-8")
        (sysfs / "class/power_supply/max170xx_battery/status").write_text("Discharging\n", encoding="utf-8")
        (sysfs / "class/power_supply/max170xx_battery/voltage_now").write_text("4120000\n", encoding="utf-8")
        (sysfs / "class/power_supply/max170xx_battery/temp").write_text("305\n", encoding="utf-8")
        (sysfs / "class/thermal/thermal_zone0/type").write_text("big-thermal\n", encoding="utf-8")
        (sysfs / "class/thermal/thermal_zone0/temp").write_text("42500\n", encoding="utf-8")
        (sysfs / "class/thermal/thermal_zone1/type").write_text("mid-thermal\n", encoding="utf-8")
        (sysfs / "class/thermal/thermal_zone1/temp").write_text("38000\n", encoding="utf-8")
        (sysfs / "class/net/usb0/operstate").write_text("up\n", encoding="utf-8")
        (proc / "loadavg").write_text("0.15 0.10 0.05 1/120 456\n", encoding="utf-8")
        (proc / "meminfo").write_text("MemTotal:       12288000 kB\nMemAvailable:   10240000 kB\n", encoding="utf-8")
        (proc / "uptime").write_text("7520.50 12000.00\n", encoding="utf-8")
        (etc / "os-release").write_text('PRETTY_NAME="Debian GNU/Linux 13 (trixie)"\n', encoding="utf-8")
        (etc / "naomi-rootfs-ready").write_text("NAOMI_EDITION=public\n", encoding="utf-8")

        cfg = tmp / "display.conf"
        rgeom = tmp / "tty1-geometry"

        # 1. Default 1440x3200 portrait + large font (16x32) + 35% OSK reserve
        out = subprocess.check_output(
            [sys.executable, str(DISPLAY_CTL), "--config", str(cfg), "--sysfs", str(sysfs), "--runtime-geom", str(rgeom), "--apply", "--json"],
            text=True,
        )
        d = json.loads(out)
        assert d["fb_width"] == 1440 and d["fb_height"] == 3200
        assert d["full_cols"] == 90 and d["full_rows"] == 100
        assert d["osk_reserve_active"] is True and d["osk_reserve_percent"] == 35
        assert d["tty1_cols"] == 90 and d["tty1_rows"] == 65
        assert "NAOMI_TTY_ROWS=65" in rgeom.read_text(encoding="utf-8")
        print("[PASS] D01. 1440x3200 portrait large font + 35% OSK reserve -> 90x65 tty1")

        # 2. Switch font to medium (12x24) -> 120x133 full, 86 OSK-safe rows
        out2 = subprocess.check_output(
            [sys.executable, str(DISPLAY_CTL), "--config", str(cfg), "--sysfs", str(sysfs), "--runtime-geom", str(rgeom), "--set-font", "medium", "--json"],
            text=True,
        )
        d2 = json.loads(out2)
        assert d2["full_cols"] == 120 and d2["full_rows"] == 133 and d2["tty1_rows"] == 86
        print("[PASS] D02. Configurable medium font (12x24) -> 120x86 tty1")

        # 3. Switch orientation to landscape-cw (rotate=1 -> effective 3200x1440)
        out3 = subprocess.check_output(
            [sys.executable, str(DISPLAY_CTL), "--config", str(cfg), "--sysfs", str(sysfs), "--runtime-geom", str(rgeom), "--set-orientation", "landscape-cw", "--set-osk-mode", "no", "--json"],
            text=True,
        )
        d3 = json.loads(out3)
        assert d3["fbcon_rotate"] == 1 and d3["effective_width"] == 3200 and d3["effective_height"] == 1440
        assert (sysfs / "class/graphics/fbcon/rotate").read_text(encoding="utf-8").strip() == "1"
        assert d3["osk_reserve_active"] is False
        print("[PASS] D03. Landscape orientation swaps effective dims & writes fbcon/rotate=1")

        # 4. Adaptive MOTD: wide (90), medium (60), narrow (36) — zero horizontal overflow
        for width, label in ((90, "wide"), (60, "medium"), (36, "narrow")):
            motd = subprocess.check_output(
                [sys.executable, str(MOTD_BIN), "--width", str(width), "--mono", "--sysfs", str(sysfs), "--proc", str(proc), "--etc", str(etc), "--kernel", "6.12.119-naomi056-public"],
                text=True,
            )
            assert not ANSI_RE.search(motd), f"ANSI code leaked in --mono mode ({label})"
            for line in motd.splitlines():
                assert len(line) <= width, f"MOTD line overflow ({len(line)} > {width}) in {label}: {line!r}"
            assert "NAOMI LINUX" in motd
            assert "6.12.119-naomi056-public" in motd
            assert "82%" in motd
            assert "42.5C" in motd
            print(f"[PASS] D04-{label}. Adaptive MOTD width={width} fits cleanly with zero ANSI")

        # 5. SSH & NO_COLOR environment detection + no sensitive IDs exposed
        env_ssh = {**os.environ, "SSH_CONNECTION": "172.16.42.2 51234 172.16.42.1 22", "NO_COLOR": "1"}
        motd_ssh = subprocess.check_output(
            [sys.executable, str(MOTD_BIN), "--width", "80", "--sysfs", str(sysfs), "--proc", str(proc), "--etc", str(etc), "--kernel", "6.12.119-naomi056-public"],
            env=env_ssh,
            text=True,
        )
        assert "(SSH)" in motd_ssh and not ANSI_RE.search(motd_ssh)
        assert "machine-id" not in motd_ssh.lower()
        print("[PASS] D05. SSH session & NO_COLOR monochrome mode verified")

        # 6. Missing hardware sensors (QEMU / headless) -> graceful n/a, zero crash
        empty_sys = tmp / "empty_sys"
        empty_sys.mkdir()
        motd_empty = subprocess.check_output(
            [sys.executable, str(MOTD_BIN), "--width", "78", "--mono", "--sysfs", str(empty_sys), "--proc", str(proc), "--etc", str(etc)],
            text=True,
        )
        assert "Battery" in motd_empty and "n/a" in motd_empty
        print("[PASS] D06. Missing hardware sensors degrade gracefully to n/a")

    print("DISPLAY_AND_MOTD_TESTS_PASS (8/8 scenarios)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
