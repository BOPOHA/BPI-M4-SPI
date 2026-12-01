# Source provenance and licenses

Source revisions and archive hashes are pinned in
[packaging/bpi-m4-spi.spec](https://github.com/BOPOHA/BPI-M4-SPI/blob/main/packaging/bpi-m4-spi.spec).
Keep imported copyright and license notices in the source and RPM.
See [LICENSE.md](https://github.com/BOPOHA/BPI-M4-SPI/blob/main/LICENSE.md).

## Board and U-Boot sources

The upstream input is U-Boot at `ee1b3477e3af6af1ae9b8f98bc84d2cc6f32a3a6`.
The adapted board source comes from BPI-SINOVOIP/BPI-M4-bsp at
`25f5b88ec4ba34029f964693dc34028b26e6c67c`.

- `src/u-boot/sd.c` adapts the BSP SD controller protocol.
- `src/u-boot/cpus.c` adapts BSP RTD1395 CPU support. Tom Ting and Realtek
  copyright notices are retained.
- `src/spi/lowlevel.S` and `secondary.S` adapt BSP ARMv8 startup and the CPU
  holding loop. David Feng and Realtek notices are retained.
- `src/spi/sd-init.c` adapts `rtk_sdmmc_init()` from the BSP.
- The mailbox patch uses the RTD1395 32-bit secondary-entry protocol.
- `ram-crc32.S` and `ram-handoff.S` provide GPL-2.0-or-later recovery helpers.

## Loader package and retained board components

`src/spi/loader-pack.c` adds RTD1395 padding and a SHA256 digest to our compiled
U-Boot loader. The development package supplies this native tool and
`scripts/spi-metadata.py` as build dependencies.

`data/spi-compatibility.json` records the supported DDR and FSBL sizes and
SHA256 hashes from the pinned BSP revision. It records only compatibility
data and the public header-format key.

Neither the firmware RPM nor the development RPM contains vendor ARM/MIPS
boot-code, DDR firmware, or encrypted FSBL binaries.
Their SRPMs contain no BSP archive or vendor binary inputs.
The updater reads and retains the required early boot components from the
board. These components are still required for board startup.
Private chip images and factory data are not release inputs.

## U-Boot component notices

The SPEC records GPL, LGPL, BSD, Zlib, LZMA, and eCos terms for compiled components.
It extracts original headers into `U-Boot-NOTICES` and packages license texts.
Keep those notices, the U-Boot standalone exception, and complete source inputs
when maintaining the package.

The header key is a vendor-format decoding input, not a board OTP key.
The updater and Linux MTD driver are maintained in separate repositories.
