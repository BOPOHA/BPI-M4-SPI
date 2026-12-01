# Source provenance and licenses

The upstream U-Boot revision and archive hash are pinned in
[packaging/bpi-m4-spi.spec](https://github.com/BOPOHA/BPI-M4-SPI/blob/main/packaging/bpi-m4-spi.spec).
Keep imported copyright and license notices in the source and RPM.
See [LICENSE.md](https://github.com/BOPOHA/BPI-M4-SPI/blob/main/LICENSE.md).

## Board and U-Boot sources

The upstream input is U-Boot at `ee1b3477e3af6af1ae9b8f98bc84d2cc6f32a3a6`.
The adapted board source comes from BPI-SINOVOIP/BPI-M4-bsp at
`25f5b88ec4ba34029f964693dc34028b26e6c67c`.
COPR compiles the checked-in adaptations. It does not download the BSP archive.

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
Private chip images and factory data are not release inputs.
See [how the SPI update works](SPI-UPDATE.md) for target preparation and NOR programming.

## Retained board components

The following paths identify reference files in BPI-SINOVOIP/BPI-M4-bsp at
`25f5b88ec4ba34029f964693dc34028b26e6c67c`.
They are not current build inputs or files in our firmware RPM.
The updater retains the corresponding data read from the chip.

The boot-code and FSBL reference directory is:

```text
u-boot-rtk/examples/flash_writer_vm/bootimage/rtd1395/0001/
```

| Component | Reference file | Bytes |
| --- | --- | ---: |
| ARM boot code | `bootmon-new.bin` | 91,896 |
| MIPS boot code | `mips-bootmon-new.bin` | 872 |
| Encrypted FSBL | `fsbl-loader-spi-00.00-bootcode-addr-0x00100000.bin.enc` | 31,240 |

DDR records come from these text configurations in the same BSP revision:

```text
u-boot-rtk/examples/flash_writer_vm/image/hw_setting/rtd1395/bananapi/0001/
```

| RAM | Reference configuration |
| --- | --- |
| 1 GiB | `RTD1395_hwsetting_BOOT_1DDR4_8Gb_s2133.config` |
| 2 GiB | `RTD1395_hwsetting_BOOT_2DDR4_8Gb_s2133.config` |

Each supported packed DDR record is 2,952 bytes.
The updater checks the packed DDR and FSBL records against our compatibility hashes.
It keeps the complete chip prefix that contains ARM/MIPS boot code and parameters.
It does not fetch replacement bytes from these reference paths.

The BPI-SINOVOIP loader URL in [the installation guide](SPI-INSTALL.md#download-and-restore-the-bpi-sinovoip-loader)
is an optional board-side restoration input. It is not a build source.

## U-Boot component notices

The SPEC records GPL, LGPL, BSD, Zlib, LZMA, and eCos terms for compiled components.
It extracts original headers into `U-Boot-NOTICES` and packages license texts.
Keep those notices, the U-Boot standalone exception, and complete source inputs
when maintaining the package.

The header key is a vendor-format decoding input, not a board OTP key.
The updater and Linux MTD driver are maintained in separate repositories.
