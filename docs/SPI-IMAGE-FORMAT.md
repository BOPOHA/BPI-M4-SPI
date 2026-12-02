# SPI image format

This document specifies the complete 16 MiB SPI image used by the BPI-M4
tools. The firmware package contains only a loader component. It does not
contain a complete image.

## Layout

| Offset | Size | Content |
| --- | --- | --- |
| `0x000000` | `0x30000` bytes | ROM code and board parameters. Retain from the board. |
| `0x030000` | `0x800` bytes | Reserved area. Retain from the board. |
| `0x030800` | 96 bytes | Encrypted record header. |
| `0x030860` | Variable | DDR, U-Boot, and FSBL records. |
| `0x200000` | Remainder | Factory data. Retain from the board. |

The complete image size is `0x1000000` bytes (16 MiB).
The factory area starts at `0x200000`. The record area must not overlap it.

## Encrypted record header

The 96-byte header is encrypted with AES-128-ECB and the 16-byte header key.
The plaintext has this structure:

| Offset | Size | Content |
| --- | --- | --- |
| 0 | 4 bytes | DDR record length minus 520, little-endian. |
| 4 | 4 bytes | U-Boot record length minus 520, little-endian. |
| 8 | 4 bytes | FSBL record length minus 520, little-endian. |
| 12 | 52 bytes | Zero. |
| 64 | 32 bytes | SHA256 of plaintext bytes 0 through 63. |

The records follow the header in DDR, U-Boot, FSBL order.
Each record length includes its 520-byte record overhead.
The tools reject records that exceed the image or overlap the factory area.

## U-Boot record

The U-Boot record starts with the raw loader code. The record adds standard
SHA256 padding to the raw code: one `0x80` byte, zero bytes, and the 64-bit
big-endian bit length. A 32-byte SHA256 digest of the raw code follows the
padded data.

A complete-file checksum cannot replace this record check. The FSBL verifies
the raw-code digest before it starts U-Boot.
A raw `u-boot-bpi-m4.bin` component is not a complete U-Boot record.

## Retained board data

An update reads the complete chip and retains the ROM area, board parameters,
DDR record, FSBL, and factory data. It replaces only the U-Boot record.
The header must describe the new record sizes. The retained data must match
the original backup before a write.

## Image built from public files

The USB CLI's `prepare-install` builds a new 2 GiB DDR4 image without a board
capture. It uses these checked public vendor components:

| Offset or region | Content |
| --- | --- |
| `0x000000` to `0x02f000` | Public `bootmon-new.bin`, padded with zero bytes to 188 KiB. |
| `0x02f000` to `0x030000` | Public `mips-bootmon-new.bin`, padded with zero bytes to 4 KiB. |
| `0x030000` to `0x030800` | Zero bytes, as in the public vendor packed image. |
| `0x030800` | New encrypted 96-byte header. |
| `0x030860` onward | Public signed 2 GiB DDR record, packed BOPOHA U-Boot, then the public SPI FSBL. |
| End of records to `0x1000000` | Erased bytes (`0xff`), including the factory area. |

The builder extracts the DDR record from the public `bind.bin.hex`. It checks
all input hashes and sizes. It also checks the RPM loader compatibility
metadata for 2 GiB RAM. `install` checks the ROM prefix, DDR, FSBL, loader
digest, and erased tail again. No private factory data are in this image.
See [vendor files and SHA256 values](https://github.com/BOPOHA/BPI-M4-binaries).
The generated image passes host checks. Boot still needs a board test.

## Validation

Use `bpi-m4-spi image check` before a Linux MTD write.
Use `bpi-m4-usb-recovery image-check` for a general USB image check.
Use `install` without `--write` to check a public-file image before USB access.
Both commands check the complete-image hash, encrypted header, record bounds,
and U-Boot digest. A write command is a separate explicit operation.
