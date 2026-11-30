# Source provenance and licenses

Source revisions and archive hashes are pinned in
[packaging/bpi-m4-spi.spec](https://github.com/BOPOHA/BPI-M4-SPI/blob/main/packaging/bpi-m4-spi.spec).
Keep imported copyright and license notices in the source and RPM.
See [LICENSE.md](https://github.com/BOPOHA/BPI-M4-SPI/blob/main/LICENSE.md).

## Board and U-Boot sources

The upstream input is U-Boot at `ee1b3477e3af6af1ae9b8f98bc84d2cc6f32a3a6`.
The vendor input is BPI-SINOVOIP/BPI-M4-bsp at
`25f5b88ec4ba34029f964693dc34028b26e6c67c`.

- `src/u-boot/sd.c` adapts the BSP SD controller protocol.
- `src/u-boot/cpus.c` adapts BSP RTD1395 CPU support. Tom Ting and Realtek
  copyright notices are retained.
- `src/spi/lowlevel.S` and `secondary.S` adapt BSP ARMv8 startup and the CPU
  holding loop. David Feng and Realtek notices are retained.
- `src/spi/sd-init.c` adapts `rtk_sdmmc_init()` from the BSP.
- The mailbox patch uses the RTD1395 32-bit secondary-entry protocol.
- `ram-crc32.S` and `ram-handoff.S` provide GPL-2.0-or-later recovery helpers.

## Packing and binary firmware

`spi-tools.c` implements SHA padding, AES mode-97 packing, and RSA formatting.
`spi-layout.c` implements the vendor component layout.
COPR checks the results against native reference tools built from the pinned BSP.

The RPM retains vendor ROM and encrypted FSBL components.
Their separate redistribution terms are not established by the BSP.
`LicenseRef-Realtek-Firmware` identifies this part of the RPM.
Private chip images and factory data are not release inputs.

## U-Boot component notices

The SPEC records GPL, LGPL, BSD, Zlib, LZMA, and eCos terms for compiled components.
It extracts original headers into `U-Boot-NOTICES` and packages license texts.
Keep those notices, the U-Boot standalone exception, and complete source inputs
when maintaining the package.

The header key is a vendor-format decoding input, not a board OTP key.
The updater and Linux MTD driver are maintained in separate repositories.
