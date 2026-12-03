# UART recovery and file preparation

Use this route when Linux has no usable whole-chip MTD.
For SPI installation, updates, or recovery through USB from a computer,
see [USB SPI installation](USB-SPI-INSTALL.md).
USB writes need no SD card in the board. The public-file install path needs
no board backup and erases factory settings. Backup-based restoration needs
a saved full-chip backup. Both routes need SPI rescue mode and the supported
2 GiB DDR4 board.
UART capture below can supply that backup while BPI-SINOVOIP U-Boot still works.
Use the BPI-M4 BPI-SINOVOIP UART console at 115200 baud, 8 data bits, no parity,
and 1 stop bit. Run commands manually, one at a time.

## Capture the original chip

Use the confirmed boot NOR and the actual FAT partition on the BPI-SINOVOIP SD card.
The commands below use SD partition `0:1` and unused 8.3 filenames.
Confirm those inputs before writing capture files.

```text
base 0
icache off
dcache off
rtkspi init
md.l 0x98000010 1
md.l 0x9801a108 1
rtkspi read 0x0 0x24000000 0x1000000
rtkspi read 0x0 0x26000000 0x1000000
cmp.b 0x24000000 0x26000000 0x1000000
fatwrite sd 0:1 0x24000000 SPIA.BIN 0x1000000
fatwrite sd 0:1 0x26000000 SPIB.BIN 0x1000000
```

Require JEDEC `00ef4018`, matching 16 MiB reads, ACPU bit `0x10` clear,
and RPC register zero. Reload and compare each saved file before use.
BPI-SINOVOIP FAT writing requires filenames without a leading slash.
These commands read NOR; they write only the capture files on SD.

## Prepare on Linux

[Extract the tools and firmware RPMs](https://github.com/BOPOHA/BPI-M4-SPI-tools#extract-rpms-on-armbian-or-ubuntu).
Copy the verified captures into `$spi_work` as `SPIA.BIN` and `SPIB.BIN`.
For confirmed 2 GiB RAM and 4 KiB erase geometry:

```sh
spi_ram=2
"$spi_tool" prepare-files "$spi_ram" "${spi_work:?}/SPIA.BIN" \
  "$spi_work/SPIB.BIN" 4096 "$spi_work/uart-update"
(cd "$spi_work/uart-update/stage" &&
  sha256sum --check --strict SHA256SUMS)
cat "$spi_work/uart-update/recovery/UART-RAM.txt"
cat "$spi_work/uart-update/recovery/RAM-HANDOFF.txt"
```

Use the physical RAM size and confirmed erase size.
Preparation does not open MTD or program NOR.
Keep the stage and a verified copy on another device.
You can use its `TARGET.BIN`, `ORIGINAL.BIN`, and saved hashes with the
[USB tool](USB-SPI-REFERENCE.md#check-and-write-a-backup-based-image) if SPI USB rescue is available.
The USB tool does not need the captured UART writer or RAM handoff files.

`rollback-files STAGE FIRST SECOND ERASE NEW_DIR` prepares a rollback from
fresh complete captures. `restore-original-files` uses a trusted original file
and its SHA256. See [command arguments](https://github.com/BOPOHA/BPI-M4-SPI-tools#arguments).

## Program and verify manually

Follow the generated UART instructions one command at a time.
They specify file sizes, addresses, erase/write bounds, SHA256, and CRC32.
Require complete readback before power-off.
Do not substitute a loader component `uboot.bin` for a complete target.

The recovery files can contain a captured BPI-SINOVOIP writer and RAM handoff.
They are private files prepared from the chip data. See [update preparation](SPI-UPDATE.md#prepare-the-target).
If no writer is available, retain a verified writer set before programming.
A failed loader that cannot reach the U-Boot console needs
[USB ROM rescue](USB-SPI-INSTALL.md) or an external programmer.
USB CLI 1.1.2 uses key rescue with SW2 at 1 and UBOOT KEY. UART is optional.

After complete verification, power-cycle with the SD image for the installed SPI.
Use a compatible extlinux image for BOPOHA SPI.
Use the matching BPI-SINOVOIP 4.9 or Armbian 5.9 SD setup for BPI-SINOVOIP SPI.
