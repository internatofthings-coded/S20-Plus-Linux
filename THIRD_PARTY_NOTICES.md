# Third-Party Notices, Upstream Provenance & Dependency Versions

Naomi Linux builds upon the following open-source projects, pinned upstream commits/releases, and communities:

| Component | Upstream / Author | Pinned Version / Commit | License | Source / Reference |
|---|---|---|---|---|
| **Linux Kernel LTS** | Linux Kernel Contributors | `6.12.119` (`linux-6.12.119.tar.xz`, SHA-256 `143b287965acb9e270095b95894e59e2eba306d7e1f6b260d4ba74fca70c0333`) | `GPL-2.0-only` | <https://cdn.kernel.org/pub/linux/kernel/v6.x/> |
| **exynos990-mainline** | Exynos 990 Mainline Contributors | Base SoC/UFS/PCIe/ACPM reference | `GPL-2.0-only` | <https://github.com/exynos990-mainline> |
| **z3s-mainline-linux** | bentlybro | Exynos 990 board/bring-up reference | `GPL-2.0-only` | <https://github.com/bentlybro/z3s-mainline-linux> |
| **Samsung SM-G985F Open Source** | Samsung Electronics | `G985FXXSGHWD4` kernel reference | `GPL-2.0-only` | <https://opensource.samsung.com/> |
| **uniLoader** | Ivaylo Ivanov (`ivoszbg`) / uniLoader Contributors | Commit `0bd1dd1b55420bebf6ddf24a4e46b16372ae53fb` (`0bd1dd1`) | `GPL-2.0-only` | <https://github.com/ivoszbg/uniLoader> |
| **Debian 13 (`trixie`) ARM64** | The Debian Project | 170 SHA-256-pinned `.deb` packages (`162 base + 8 wifi`, `trixie` / `trixie-updates` / `trixie-security`) + all **175** matching Debian `Source` / `Built-Using` / `Static-Built-Using` source packages (`548` verified files) | DFSG / Various (`GPL-2.0-only`, `GPL-3.0-or-later`, `LGPL-2.1-or-later`, MIT, BSD, etc.) | <https://deb.debian.org/debian/> (`rootfs/packages/debian-trixie-{base,wifi,sources}.sha256`, `naomi-linux-debian13-source-v0.1.0-public.tar`) |
| **Buffyboard / BuffyBox** (optional OSK reference) | postmarketOS / BuffyBox Contributors | Optional upstream source build | `GPL-3.0-or-later` | <https://gitlab.postmarketos.org/postmarketOS/buffybox> |

## Reference Build Toolchain Versions (`v0.1.0-public`)

Independent builds were produced using:
- Cross-compiler: `aarch64-linux-gnu-gcc` `16.2.1 20260819` / GNU `ld` `2.46.1`
- Device tree compiler: `dtc` `1.8.1`
- ARM64 rootfs builder & qualification VM: `qemu-system-aarch64` `10.2.2`
- Deterministic kernel build environment: `KBUILD_BUILD_USER=builder`, `KBUILD_BUILD_HOST=naomi-linux`, `KBUILD_BUILD_TIMESTAMP="2026-12-08 00:00:00 UTC"`, `KBUILD_BUILD_VERSION=1`

## License Texts Included

- [LICENSES/GPL-2.0-only.txt](LICENSES/GPL-2.0-only.txt)
- [LICENSES/GPL-3.0-or-later.txt](LICENSES/GPL-3.0-or-later.txt)
- [LICENSES/LGPL-2.1-or-later.txt](LICENSES/LGPL-2.1-or-later.txt)
- [LICENSES/MIT.txt](LICENSES/MIT.txt)

## Proprietary Firmware Exclusion

No proprietary Samsung partition images (`sboot`, `dtbo`, `vbmeta`, `efs`, `sec_efs`, stock `boot.img` stubs) or Broadcom BCM4375 Wi-Fi/Bluetooth firmware binaries are redistributed in this repository or in release artifacts. See [firmware/README.md](firmware/README.md).
