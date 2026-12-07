# Buffyboard On-Screen Keyboard & Boot-056 (N-005) Compatibility

Naomi Linux Boot-056 hardens unprivileged `/dev/uinput` (`kernel/patches/0017-...`) by restricting `!CAP_SYS_ADMIN` openers to a narrow on-screen keyboard (OSK) allowlist and excluding virtual uinput devices from kernel SysRq handlers.

**Kernel N-005 restrictions are never weakened to support Buffyboard.**

## Compatibility Mechanisms

Naomi Linux supports two clean userspace compatibility paths:

1. **Reviewed Preload Compatibility Filter (Preinstalled in Rootfs):**
   - Source: [`userspace/uinput-filter/naomi_uinput_filter.c`](../uinput-filter/naomi_uinput_filter.c)
   - Installed binary: `/usr/local/lib/naomi/libnaomi_uinput_filter.so` (ARM64)
   - Used automatically by `/etc/systemd/system/naomi-buffyboard.service` (aliased as `boros-buffyboard.service` for `naomi-powerkeyd` compatibility).
   - Intercepts `UI_SET_EVBIT` / `UI_SET_KEYBIT` / `UI_SET_*BIT` calls on `/dev/uinput` and silently drops forbidden capability requests before they hit the kernel, allowing stock Buffyboard binaries to initialize cleanly as unprivileged `User=buffyboard` with zero capabilities.
2. **Native Upstream-Compatible Source Patch (Preferred When Compiling Buffyboard):**
   - Patch guidance: [`0001-buffyboard-n005-uinput-allowlist.patch`](0001-buffyboard-n005-uinput-allowlist.patch)
   - Upstream repository: `https://gitlab.postmarketos.org/postmarketOS/buffybox` (GPL-3.0-or-later)
   - Tolerates `-EPERM` on individual disallowed `UI_SET_KEYBIT` calls while failing closed if zero keybits succeed.

## Installing Buffyboard on Naomi Linux

Note: `buffyboard` is not currently packaged in Debian 13 (`trixie`) `main`. Build from upstream `buffybox` on-device (or cross-compile for `arm64`) and install `/usr/bin/buffyboard`, then enable the preconfigured hardened unit:

```bash
sudo systemctl enable --now naomi-buffyboard.service
```

The unit runs confined as `buffyboard:buffyboard` with `NoNewPrivileges=yes`, `CapabilityBoundingSet=`, `ProtectSystem=strict`, and access restricted by `/etc/udev/rules.d/99-naomi-uinput.rules` to `/dev/uinput` and `/dev/input/boros-touch` (`s6sy761`) only.
