# Hardware Compatibility Matrix — Samsung Galaxy S20+ (`SM-G985F`, Exynos 990)

This matrix strictly distinguishes **Physically Verified (Boot-054 baseline)** functionality from **Offline Qualified / Pending Physical Verification (Boot-056 security patches & public packaging)** and **Unsupported** subsystems.

| Subsystem | Status | Verification Basis | Notes |
|---|---|---|---|
| **CPU (8 cores + ACPM DVFS)** | **Physically Verified (Boot-054); Offline Qualified (Boot-056 N-003)** | Boot-054 live + Boot-056 `test_acpm_n003` (5/5 PASS) | `exynos990-cpufreq` + `schedutil`; Boot-056 adds strict ACPM SRAM bounds validation (pending live check). |
| **Internal UFS Storage** | **Physically Verified (Boot-054); Offline Qualified (Boot-056 N-006)** | Boot-054 live + Boot-056 `Image` strings audit | Native Debian 13 ARM64 ext4 rootfs; Boot-056 removes DMA/physical address logs. |
| **Display (1440×3200 OLED)** | **Physically Verified (Boot-054)** | Boot-054 live | `simple-framebuffer` (`fb0`) + `boros_oled.ko` physical MIPI DCS sleep/wake. |
| **Touchscreen (`s6sy761` + S2DOS05)** | **Physically Verified (Boot-054)** | Boot-054 live | Multitouch via S2DOS05 rails (`tsp_io` 1.8V, `tsp_avdd` 3.0V). |
| **Power Button (`naomi-powerkeyd`)** | **Physically Verified (Boot-054)** | Boot-054 live | Short press (`<3s`) OLED lock/wake; long press (`>=4s`) graceful poweroff. |
| **USB Gadget Networking (`usb0`)** | **Physically Verified (Boot-054)** | Boot-054 live | Static `172.16.42.1/24` recovery/SSH interface. |
| **Battery & Charger (`max77705` / `max170xx`)** | **Physically Verified (Boot-054 N-004 Stage 7)** | Boot-054 Stage 7 + 8/8 fault tests | Fail-closed disable, teardown ordering, and readback verification physically qualified. |
| **Thermal Telemetry (ACPM TMU)** | **Physically Verified (Boot-054); Offline Qualified (Boot-056 N-003)** | Boot-054 live + Boot-056 offline | 7 thermal zones monitored by `naomi-health.timer`. |
| **Wi-Fi (Broadcom BCM4375 `wlp1s0`)** | **Offline Qualified (Boot-056 N-001/N-002) — Pending Physical Test** | Boot-054 live; Boot-056 8/8 prealloc/quarantine PASS | Requires user-extracted firmware (`firmware/README.md`). Boot-056 fixes Boot-055's `GFP_ATOMIC` DMA pool exhaustion; physical re-test required in Phase E. |
| **On-Screen Keyboard (`buffyboard`)** | **Offline Qualified (Boot-056 N-005) — Pending Physical Test** | Boot-054 live; Boot-056 `test_uinput_n005` PASS | Package installed by user from Debian 13 (`apt install buffyboard`); Boot-056 confines unprivileged `/dev/uinput` to OSK keys & blocks SysRq. |
| **Public Open-Source Outer Boot v2 Stub** | **Offline Qualified — Pending Physical Test** | `avbtool verify_image` PASS | Built with zero Samsung proprietary outer stubs (`exynos990-y2s.dtb` outer DTB). Physical LK3rd/S-Boot boot test required in Phase E. |
| **Public Generic Initramfs (`LABEL=naomi-root`)** | **Emulated Verified (QEMU ARM64)** | `test-firstboot-qemu.sh` PASS | Clean Debian 13 `dash`/`blkid`/`switch_root` handoff verified end-to-end in ARM64 QEMU; pending physical UFS boot test. |
| **Hardware Thermal/Battery Cutoffs** | **Unverified** | Source/DTS review only | Live overheat/fault actuation intentionally not forced. |
| **GPU Acceleration (Mali-G77)** | **Unsupported** | — | Console/headless framebuffer mode only. |
| **Audio, Cameras, Cellular Modem, Suspend-to-RAM** | **Unsupported** | — | Out of scope for v0.1.0-public. |
