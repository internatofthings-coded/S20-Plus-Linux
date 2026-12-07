#!/usr/bin/env python3
"""Naomi Linux Non-Blocking USB Serial Console (ttyGS0) Manager.

Remediates serial-getty@ttyGS0 boot blocking when no USB host is attached or
draining the ACM gadget FIFO:
  - Never blocks multi-user.target or battery-only boot.
  - Only spawns agetty on /dev/ttyGS0 when a USB UDC is in 'configured' state
    AND /dev/ttyGS0 opens cleanly with O_NONBLOCK.
  - Cleanly terminates agetty on USB disconnect/suspend and respawns on
    subsequent USB reconnect without busy-looping.
"""
from __future__ import annotations

import argparse
import glob
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

DEFAULT_UDC_GLOB = "/sys/class/udc/*/state"
DEFAULT_TTY_DEV = "/dev/ttyGS0"
DEFAULT_POLL_INTERVAL = 1.0
DEFAULT_AGETTY = "/sbin/agetty"


def log(msg: str) -> None:
    print(f"naomi-ttygs0: {msg}", flush=True)


def read_udc_state(udc_glob: str = DEFAULT_UDC_GLOB) -> str:
    """Return 'configured' if any UDC reports configured, else first state or 'absent'."""
    states = []
    for path in sorted(glob.glob(udc_glob)):
        try:
            st = Path(path).read_text(encoding="utf-8").strip().lower()
            states.append(st)
            if st == "configured":
                return "configured"
        except OSError:
            continue
    return states[0] if states else "absent"


def probe_tty_nonblocking(tty_dev: str) -> bool:
    """Verify tty device exists and can be opened non-blocking without hanging."""
    if not os.path.exists(tty_dev):
        return False
    try:
        fd = os.open(tty_dev, os.O_RDWR | os.O_NONBLOCK | os.O_NOCTTY)
    except OSError:
        return False
    os.close(fd)
    return True


def build_agetty_cmd(tty_dev: str, agetty_bin: str = DEFAULT_AGETTY) -> list[str]:
    tty_name = os.path.basename(tty_dev)
    return [
        agetty_bin,
        "-L",
        "--noclear",
        "--keep-baud",
        "115200,38400,9600",
        tty_name,
        "vt102",
    ]


class TtyGs0Supervisor:
    """Lifecycle state machine for non-blocking USB serial console getty."""

    def __init__(
        self,
        udc_glob: str = DEFAULT_UDC_GLOB,
        tty_dev: str = DEFAULT_TTY_DEV,
        agetty_bin: str = DEFAULT_AGETTY,
        state_reader=read_udc_state,
        tty_prober=probe_tty_nonblocking,
        spawner=subprocess.Popen,
    ) -> None:
        self.udc_glob = udc_glob
        self.tty_dev = tty_dev
        self.agetty_bin = agetty_bin
        self.state_reader = state_reader
        self.tty_prober = tty_prober
        self.spawner = spawner
        self.proc = None
        self.last_state = None
        self.running = True

    def stop_child(self) -> None:
        if self.proc is None:
            return
        if self.proc.poll() is None:
            try:
                self.proc.terminate()
                self.proc.wait(timeout=3)
            except Exception:
                try:
                    self.proc.kill()
                    self.proc.wait(timeout=2)
                except Exception:
                    pass
        self.proc = None

    def step(self) -> str:
        """Execute one supervisor tick. Returns current supervisor status string."""
        state = self.state_reader(self.udc_glob)
        if state != self.last_state:
            log(f"UDC state transition: {self.last_state or 'init'} -> {state}")
            self.last_state = state

        if state != "configured":
            if self.proc is not None:
                log("USB host disconnected or suspended; stopping ttyGS0 getty")
                self.stop_child()
            return f"parked:{state}"

        # USB host is configured
        if self.proc is not None:
            if self.proc.poll() is None:
                return "active"
            log(f"ttyGS0 getty exited (rc={self.proc.returncode}); will respawn if host stays attached")
            self.proc = None

        if not self.tty_prober(self.tty_dev):
            return "waiting_tty"

        cmd = build_agetty_cmd(self.tty_dev, self.agetty_bin)
        log(f"USB host configured and {self.tty_dev} ready; starting getty")
        self.proc = self.spawner(cmd, stdin=subprocess.DEVNULL)
        return "started"


def main() -> int:
    ap = argparse.ArgumentParser(description="Naomi Linux non-blocking ttyGS0 serial-getty supervisor")
    ap.add_argument("--udc-glob", default=DEFAULT_UDC_GLOB)
    ap.add_argument("--tty-dev", default=DEFAULT_TTY_DEV)
    ap.add_argument("--agetty", default=DEFAULT_AGETTY)
    ap.add_argument("--poll-interval", type=float, default=DEFAULT_POLL_INTERVAL)
    ap.add_argument("--once", action="store_true", help="Run a single check tick and exit")
    args = ap.parse_args()

    sup = TtyGs0Supervisor(
        udc_glob=args.udc_glob,
        tty_dev=args.tty_dev,
        agetty_bin=args.agetty,
    )

    def handle_sig(_signum, _frame):
        sup.running = False

    signal.signal(signal.SIGTERM, handle_sig)
    signal.signal(signal.SIGINT, handle_sig)

    try:
        if args.once:
            st = sup.step()
            print(st)
            sup.stop_child()
            return 0
        while sup.running:
            sup.step()
            time.sleep(args.poll_interval)
    finally:
        sup.stop_child()
    return 0


if __name__ == "__main__":
    sys.exit(main())
