# Source provenance and licenses

This repository contains the original BPI-M4 board port and firmware packing
sources. Builds use the official U-Boot and BPI-SINOVOIP/BPI-M4-bsp archives
pinned in the SPEC. The board adaptations and their source identities are
recorded below; no separate development checkout is required.
Imported copyright and GPL notices remain in source files; see [LICENSE.md](../LICENSE.md).

## U-Boot adaptations

`src/u-boot/sd.c` retains the required SD PLL, clock and pad sequence from
`rtk_sdmmc_init()` in the same GPL BSP's
`u-boot-rtk/drivers/mmc/rtksdmmc_rtd1395.c`.
Reference SHA-256:
`1f2092e562440092e69198c4079b272346fa8b9013002e96cc0a61d683843006`.

`src/u-boot/cpus.c` adapts the secondary-core release sequence from
`arch/arm/cpu/armv8/rtd1395/cpu.c` in that BSP. Copyright Tom Ting (2015) and
GPL-2.0-only remain in the file. Reference SHA-256:
`5ed1fb35e666905518ad2e6dfe00ce540f56a86929f4c2bfa2c68fc9d077de8a`.

`patches/u-boot/0002-use-32-bit-secondary-core-mailbox.patch` adapts the upstream ARMV8 holding pen to the
RTD1395 32-bit mailbox using the BSP's `arch/arm/cpu/armv8/start.S`.
Reference SHA-256:
`7bdb4c53dec4320247854fc28e1c000e965874b0e3ccd6bb7dcb0275c0eb31d3`.

These references document attribution; builds use the prepared upstream sources
and retained files. The standalone SPI build does not need a separate BSP checkout.

`src/spi/lowlevel.S` and `secondary.S` adapt ACTLR/GIC entry and the holding
pen from the BSP's `start.S`, retaining David Feng's 2013 copyright alongside
Realtek attribution. The combined files use GPL-2.0-only; the original BSP
`start.S` is GPL-2.0-or-later. The target uses the retained `sd.c`, `cpus.c` and
mailbox patch. The SPI SD probe calls `sd-init.c`'s `bpi_spi_sd_init()` before
`sd.c`'s `legacy_init()` handoff checks. Both initialization paths retain
their MMIO fault tests. The cold initializer adapts `rtk_sdmmc_init()` from
the pinned BSP and retains its Realtek attribution/GPL-2.0-only notice.

## U-Boot library notices

The pinned native target compiles LGPL-2.1-only SHA-1 (`lib/sha1.c`) and
LGPL-2.1-or-later hash tables (`lib/hashtable.c`), BSD-2-Clause ELF support
(`cmd/elf.c`, `lib/elf.c`), Zlib CRC32/decompression, eCos-2.0 X/YMODEM and
CRC16-CCITT, and Igor Pavlov's LZMA SDK decoder/public-domain notices.
LZ4's dual licenses are selected as BSD-2-Clause (`lib/lz4.c`) and
BSD-3-Clause (`lib/lz4_wrapper.c`); libfdt's dual license is selected as
GPL-2.0-or-later. The SPEC records these component terms in the RPM License
field and extracts their original copyright headers into `U-Boot-NOTICES`.
It packages upstream GPL/LGPL/BSD/eCos texts and U-Boot's standalone exception.
The eCos-2.0 terms use the modern SPDX expression
`GPL-2.0-or-later WITH eCos-exception-2.0` in RPM metadata; the LZMA notice
retains the upstream `LZMA-SDK-9.22` identifier.
The source RPM contains the complete upstream archives and the exact local
port/patches so these sources and build instructions remain available.

## Firmware packing

`src/spi/spi-tools.c` implements the pinned packaging format using current
OpenSSL APIs. The mode-97 key derivation was reconstructed from the BSP's native
`obfuse_h` reference and verified against it on the host. The SPEC checks those
pinned AES vectors natively in COPR. `spi-layout.c` follows
the RTD1395 `bindAllBins.c` layout and is compared with the rebuilt reference.
Vendor Perl RSA formatting and native-host reference generators are confined to
build comparisons, not shipped as runtime helpers. The SPEC pins input
identities and DDR records and compares the full region with the rebuilt
vendor binder.

The SPI RPM additionally contains the pinned vendor ARM/MIPS ROM and encrypted
FSBL blobs. The BSP does not establish their separate redistribution terms;
`LicenseRef-Realtek-Firmware` records that unresolved part of this local research
package. Do not infer public firmware distribution rights from a successful build.


Official U-Boot and vendor BSP inputs and archive hashes are pinned in packaging/bpi-m4-spi.spec.
Archives and private chip dumps are not tracked.

`src/spi/ram-crc32.S` and `ram-handoff.S` are the retained RAM recovery
routines and carry GPL-2.0-or-later notices. Their SHA-256 source identities
are: CRC helper
`e649593893f4a63412bcf47e67ce0513d6bfbac8d862a0314465bcb9d104eff1`;
handoff source
`f0669999be1936137530b81502057f0f4798ab664d8027e473e6af2ada72c021`.
The handoff size is filled from the
actual original loader captured during preparation, not an SDK build.
The vendor loader/captured factory data stays in the user's private stage.

Linux capture/program and regular-file preparation live in the separate
[BPI-M4-SPI-tools](https://github.com/BOPOHA/BPI-M4-SPI-tools) repository.
Tools 2.0 uses Linux's MTD character-device API directly from one static Go
command; earlier tools delegated device access to `mtd-utils`. This firmware
repository ships no runtime updater or kernel MTD driver. The header key is
derived from the pinned BSP's existing mode-97 inputs for format decoding;
it is not a board OTP key or secure-boot authentication input.
