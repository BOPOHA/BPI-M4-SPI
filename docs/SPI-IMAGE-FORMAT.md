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

## Validation

Use `bpi-m4-spi image check` before a Linux MTD write.
Use `bpi-m4-usb-recovery image-check` before a USB restore.
Both commands check the complete-image hash, encrypted header, record bounds,
and U-Boot digest. A write command is a separate explicit operation.
