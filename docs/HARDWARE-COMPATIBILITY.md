# Hardware Compatibility Matrix — Samsung Galaxy S20+ (`SM-G985F`, Exynos 990)

This matrix strictly distinguishes **Static Verification**, **Offline/Synthetic Qualification**, **QEMU ARM64 Qualification**, and **Physical Hardware Qualification**. A successful prior personal deployment does **not** automatically qualify the independently built public release.

| Subsystem | Public Release Qualification Tier | Prior Hardware Reference | Notes |
|---|---|---|---|
| **CPU (8 cores + ACPM DVFS)** | Offline Qualified (Patch 0020 N-003, clean build) | Boot-054/056 personal baseline | `exynos990-cpufreq` + `schedutil`; Boot-056 adds strict ACPM SRAM bounds validation. Public image pending physical boot check. |
| **Internal UFS Storage** | Offline Qualified (Patch 0021 N-006, clean build) | Boot-054/056 personal baseline | Native Debian 13 ARM64 ext4 rootfs; physical/DMA address logs removed. Public image pending physical UFS boot check. |
| **Display (1440×3200 OLED) & Console Fonts** | Offline + QEMU Qualified (`naomi-display-ctl`, `CONFIG_FONT_TER16x32=y`) | Boot-054/056 `simple-framebuffer` + `boros_oled.ko` | Readable `Uni2-Terminus32x16` default, configurable font/orientation/OSK margin. Physical display & OLED sleep/wake re-test pending on public image. |
| **Touchscreen (`s6sy761` + S2DOS05)** | Offline Qualified (Patch 0015 + udev rule) | Boot-054/056 personal baseline | Multitouch via S2DOS05 rails; restricted to `buffyboard` group via `99-naomi-uinput.rules`. Pending physical test on public image. |
| **On-Screen Keyboard (`buffyboard` + N-005)** | Offline + QEMU Qualified (`libnaomi_uinput_filter.so` loads via `LD_PRELOAD`; N-005 parity tests PASS) | Boot-056 personal baseline | Buffyboard is not packaged in Debian 13 `trixie` main; see `userspace/buffyboard/README.md` for source build + N-005 compatibility shim. Pending physical touch+OSK test. |
| **Power Button (`naomi-powerkeyd`)** | Offline Qualified (18/18 state-machine tests PASS) | Boot-054/056 personal baseline | Short press (`<3s`) OLED lock/wake; long press (`>=4s`) graceful poweroff. Pending physical test on public image. |
| **USB Composite Gadget (`usb0` + non-blocking `ttyGS0`)** | Offline + QEMU Qualified (9/9 supervisor tests + QEMU battery-only boot PASS) | Boot-056 personal baseline | Static `172.16.42.1/24` ECM Ethernet + non-blocking ACM `ttyGS0` recovery console (`serial-getty@ttyGS0` masked). Pending physical disconnect/reconnect test. |
| **Battery & Charger (`max77705` / `max170xx`)** | Offline Qualified (Patch 0016 N-004 + telemetry 5/5 tests) | Boot-054 Stage 7 physically qualified | Fail-closed disable, teardown ordering, and readback verification. Live overheat/overcharge cutoffs intentionally not forced. |
| **Thermal Telemetry (ACPM TMU)** | Offline Qualified (Patch 0009/0010/0020) | Boot-054/056 personal baseline | 7 thermal zones monitored by `naomi-health.timer` and displayed in `naomi-motd`. |
| **Wi-Fi (Broadcom BCM4375 `wlp1s0`)** | Offline Qualified (Boot-056 Patch 0018/0019/0022: 384 prealloc -> 512 slabs) | Boot-056 personal baseline | Requires user-extracted firmware (`firmware/README.md`). Public image pending physical Wi-Fi test. |
| **Default-Deny Firewall (`nftables`)** | **QEMU ARM64 Qualified** (live `nft list ruleset` active with `policy drop`) | — | Preinstalled in rootfs (`nftables` 1.1.3-1) and loaded before `network-pre.target` / `ssh.service` with zero internet required. |
| **Public Open-Source Boot v2 & Recovery Images** | Offline Qualified (`avbtool verify_image` PASS) | — | 100% open-source `uniLoader` + `Image` + `exynos990-y2s.dtb` + clean initramfs. Physical LK3rd/S-Boot boot test required before stable release. |
| **Public Generic Initramfs (`LABEL=naomi-root`)** | **QEMU ARM64 Qualified** (`test-firstboot-qemu.sh` PASS) | — | Clean Debian 13 `dash`/`blkid`/`switch_root` handoff verified end-to-end in ARM64 QEMU; pending physical UFS boot test. |
| **GPU Acceleration (Mali-G77)** | **Unsupported** | — | Framebuffer console mode only. |
| **Audio, Cameras, Cellular Modem, Suspend-to-RAM** | **Unsupported** | — | Out of scope for `v0.1.0-public`. |
