#!/usr/bin/env python3
"""Unit and state-machine tests for Naomi Linux non-blocking ttyGS0 serial console remediation."""
from __future__ import annotations

import importlib.util
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
MOD_PATH = REPO_ROOT / "rootfs" / "overlay" / "usr" / "local" / "sbin" / "naomi-ttygs0-getty.py"

spec = importlib.util.spec_from_file_location("naomi_ttygs0_getty", MOD_PATH)
mod = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(mod)


class FakeProc:
    def __init__(self, cmd):
        self.cmd = cmd
        self.terminated = False
        self.killed = False
        self.returncode = None

    def poll(self):
        return self.returncode

    def terminate(self):
        self.terminated = True
        self.returncode = -15

    def kill(self):
        self.killed = True
        self.returncode = -9

    def wait(self, timeout=None):
        if self.returncode is None:
            self.returncode = 0
        return self.returncode


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="naomi-ttygs0-test.") as td:
        tmp = Path(td)
        udc_dir = tmp / "udc" / "10c00000.dwc3"
        udc_dir.mkdir(parents=True)
        state_file = udc_dir / "state"
        udc_glob = str(tmp / "udc" / "*" / "state")

        spawned: list[FakeProc] = []
        tty_ready = [False]

        def fake_spawner(cmd, **_kwargs):
            p = FakeProc(cmd)
            spawned.append(p)
            return p

        sup = mod.TtyGs0Supervisor(
            udc_glob=udc_glob,
            tty_dev="/dev/ttyGS0",
            agetty_bin="/sbin/agetty",
            tty_prober=lambda _dev: tty_ready[0],
            spawner=fake_spawner,
        )

        # 1. Battery-only boot: no UDC state file -> parked:absent, zero spawns
        assert sup.step() == "parked:absent"
        assert len(spawned) == 0

        # 2. Battery-only boot: UDC present but 'not attached' -> parked:not attached
        state_file.write_text("not attached\n", encoding="utf-8")
        assert sup.step() == "parked:not attached"
        assert len(spawned) == 0

        # 3. USB host attaches ('configured') but /dev/ttyGS0 not ready yet -> waiting_tty
        state_file.write_text("configured\n", encoding="utf-8")
        assert sup.step() == "waiting_tty"
        assert len(spawned) == 0

        # 4. /dev/ttyGS0 becomes ready -> spawns agetty with -L (non-blocking local line)
        tty_ready[0] = True
        assert sup.step() == "started"
        assert len(spawned) == 1
        assert "-L" in spawned[0].cmd and "ttyGS0" in spawned[0].cmd

        # 5. Subsequent tick while connected -> active, no duplicate spawn
        assert sup.step() == "active"
        assert len(spawned) == 1

        # 6. USB cable disconnected ('not attached') -> terminates agetty cleanly
        state_file.write_text("not attached\n", encoding="utf-8")
        assert sup.step() == "parked:not attached"
        assert spawned[0].terminated is True
        assert sup.proc is None

        # 7. USB cable reconnected ('configured') -> respawns agetty cleanly
        state_file.write_text("configured\n", encoding="utf-8")
        assert sup.step() == "started"
        assert len(spawned) == 2

        # 8. USB host suspends ('suspended') -> parks without blocking
        state_file.write_text("suspended\n", encoding="utf-8")
        assert sup.step() == "parked:suspended"
        assert spawned[1].terminated is True

        # 9. Reconnect + getty exits normally (user logout) -> cleanly respawns
        state_file.write_text("configured\n", encoding="utf-8")
        assert sup.step() == "started"
        assert len(spawned) == 3
        spawned[2].returncode = 0
        assert sup.step() == "started"
        assert len(spawned) == 4

        sup.stop_child()
        assert spawned[3].terminated is True

    print("TTYGS0_SUPERVISOR_TESTS_PASS (9/9 scenarios)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
