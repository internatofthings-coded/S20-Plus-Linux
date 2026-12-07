# Third-Party Notices & Upstream Provenance

Naomi Linux builds upon the following open-source projects and upstream communities:

| Component | Upstream / Author | License | Source / Reference |
|---|---|---|---|
| **Linux Kernel 6.12.119 LTS** | Linux Kernel Contributors | GPL-2.0-only | <https://www.kernel.org/> |
| **exynos990-mainline** | Exynos 990 Mainline Contributors | GPL-2.0-only | <https://github.com/exynos990-mainline> |
| **z3s-mainline-linux** | bentlybro | GPL-2.0 | <https://github.com/bentlybro/z3s-mainline-linux> |
| **Samsung SM-G985F Open Source** (`G985FXXSGHWD4`) | Samsung Electronics | GPL-2.0 | <https://opensource.samsung.com/> |
| **uniLoader** (`0bd1dd1`) | SoMainline / uniLoader Contributors | GPL-2.0-only | <https://github.com/SoMainline/uniLoader> |
| **Debian 13 (`trixie`) ARM64** | The Debian Project | DFSG / Various | <https://www.debian.org/> |

## Proprietary Firmware Exclusion

No proprietary Samsung partition images (`sboot`, `dtbo`, `vbmeta`, `efs`, stock `boot.img` stubs) or Broadcom BCM4375 Wi-Fi/Bluetooth firmware binaries are redistributed in this repository or in release artifacts.
