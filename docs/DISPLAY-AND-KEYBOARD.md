# Display, Console Font, Orientation & On-Screen Keyboard Guide

The Samsung Galaxy S20+ (`SM-G985F`) uses a **1440×3200 portrait OLED** framebuffer (`simple-framebuffer` on `/dev/fb0`, stride 5760, `a8r8g8b8`).

Standard Linux 8×16 console fonts produce 180×200 microscopic characters on this display. Naomi Linux ships with readable high-DPI console fonts compiled into both the kernel (`CONFIG_FONT_TER16x32=y`) and userspace (`console-setup-linux` + `kbd`), plus a configurable layout utility (`naomi-display-ctl`).

## Configuration File

Edit `/etc/naomi/display.conf` or use `sudo naomi-display-ctl`:

| Option | Values | Default | Effect on 1440×3200 Portrait |
|---|---|---|---|
| `FONT_SIZE` | `small`, `medium`, `large`, `xlarge` | `large` | `large` = `Uni2-Terminus32x16` (90×100 full grid); `xlarge` = bold 16×32; `medium` = 12×24 (120×133); `small` = 8×16 (180×200) |
| `ORIENTATION` | `portrait`, `landscape-cw`, `inverted`, `landscape-ccw` | `portrait` | Writes `0`/`1`/`2`/`3` to `/sys/class/graphics/fbcon/rotate` (`CONFIG_FRAMEBUFFER_CONSOLE_ROTATION=y`) |
| `OSK_RESERVE_ENABLED` | `auto`, `yes`, `no` | `auto` | Reserves bottom rows of `tty1` above the on-screen keyboard |
| `OSK_RESERVE_PERCENT` | `0`..`55` | `35` | Leaves top 65% (~65 rows at `large` font) visible above Buffyboard |

## CLI Usage

```bash
# Inspect detected framebuffer dimensions, font, orientation, and OSK-safe tty1 grid
naomi-display-ctl --status

# Change font size persistently and apply immediately to tty1
sudo naomi-display-ctl --set-font medium
sudo naomi-display-ctl --set-font large
sudo naomi-display-ctl --set-font xlarge

# Rotate console to landscape (90 deg clockwise) or back to portrait
sudo naomi-display-ctl --set-orientation landscape-cw
sudo naomi-display-ctl --set-orientation portrait

# Adjust bottom OSK viewport margin (percentage of height)
sudo naomi-display-ctl --set-osk-reserve 40
sudo naomi-display-ctl --set-osk-mode no
```

`/etc/profile.d/20-naomi-tty-layout.sh` applies the OSK-safe row count **only on `/dev/tty1`**. SSH and USB serial (`ttyGS0`) sessions retain their native terminal geometry.

## On-Screen Keyboard (Buffyboard) & Boot-056 N-005

See [userspace/buffyboard/README.md](../userspace/buffyboard/README.md) for Buffyboard installation and how `/usr/local/lib/naomi/libnaomi_uinput_filter.so` enables unprivileged Buffyboard operation without weakening Boot-056 kernel N-005 `/dev/uinput` confinement.

## Adaptive MOTD

`/usr/local/bin/naomi-motd` runs automatically on interactive login shells (local `tty1`, USB serial `ttyGS0`, or SSH) and adapts to:
- Wide terminals (`>= 78` columns)
- Medium terminals (`50–77` columns)
- Narrow portrait terminals (`< 50` columns)
- Monochrome environments (`NO_COLOR=1`, `TERM=dumb`, or `naomi-motd --mono`)

It reports kernel version, distribution version, CPU/load, memory, root storage, battery, thermal sensors, active network links, and uptime without exposing MAC addresses, serial numbers, or `/etc/machine-id`.
