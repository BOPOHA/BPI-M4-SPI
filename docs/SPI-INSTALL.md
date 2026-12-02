# Install or update SPI from Linux

This guide uses `bpi-m4-spi` on the board through Linux MTD.
For installation, updates, or restoration from a computer without an SD card
in the board, see [USB SPI installation](USB-SPI-INSTALL.md).
The USB route needs rescue mode and the supported 2 GiB DDR4 board.
Its new public-file install path needs no backup and erases factory settings.
Use backup-based restoration to preserve saved board data.

Use the BPI-M4 / RTD1395 with a confirmed 1 GiB or 2 GiB RAM size.
These examples use 2 GiB. Run commands manually in the board root terminal.
Keep the same shell. No updater command reboots the board.

BOPOHA SPI boots a compatible Linux 7.x SD image.
BPI-SINOVOIP SPI uses the matching BPI-SINOVOIP 4.9 or Armbian 5.9 SD setup.
The kernel is stored on SD. Its version is separate from the SPI version.
Read [how the SPI update works](SPI-UPDATE.md) for build inputs and retained board data.

## Prepare the executable

On Fedora:

```sh
dnf copr enable vorona/bpi-m4
dnf install bpi-m4-spi bpi-m4-spi-tools
spi_tool=bpi-m4-spi
spi_work="$(mktemp -d /var/tmp/bpi-m4-spi.XXXXXX)"
"$spi_tool" --version
```

For an existing Fedora installation, get the latest published packages first:

```sh
dnf upgrade --refresh bpi-m4-spi bpi-m4-spi-tools
```

Package installation and upgrades do not write SPI. Continue with preparation
and apply below to install the firmware on the chip.

On Armbian or Ubuntu, [download and extract both RPMs](https://github.com/BOPOHA/BPI-M4-SPI-tools#extract-rpms-on-armbian-or-ubuntu).
That procedure sets `spi_tool` and `spi_work` for use below.
Use tools 2.2 or later. Extraction keeps executable mode.
Versions 2.1 and earlier must not be used for original-loader restoration.

Use the updater with the selected RAM variant.
Do not program the loader component `uboot.bin` directly to MTD.

## Inspect the boot NOR

Use a whole-chip MTD character device on the boot SFC at `0x9801a800`.
The NOR capacity must be 16,777,216 bytes. Erase size must be 4–64 KiB,
in powers of two. Writesize must be 1.

```sh
cat /proc/mtd
readlink -f /sys/class/mtd/mtd0
cat /sys/class/mtd/mtd0/type /sys/class/mtd/mtd0/size \
  /sys/class/mtd/mtd0/erasesize /sys/class/mtd/mtd0/writesize
```

Use `/dev/mtd0` below only after you confirm that it is the whole-chip boot NOR.
Change the assignment if the confirmed node has another number.
Do not select a partition, `/dev/mtdblock*`, SD, eMMC, or header SPI.

```sh
spi_mtd=/dev/mtd0
spi_ram=2
"$spi_tool" inspect "$spi_mtd"
```

Use `spi_ram=1` on a confirmed 1 GiB board.
Inspection reads the full chip twice and reports SHA256.
If Linux has no usable whole-chip MTD, use [UART capture](RECOVERY.md).
With a saved backup and SPI USB rescue, you can use the [USB route](USB-SPI-INSTALL.md).

## Program BOPOHA SPI

Use persistent SD storage with at least 128 MiB free.
Prepare the update without writing NOR:

```sh
"$spi_tool" prepare "$spi_ram" "${spi_work:?}/update" "$spi_mtd"
cat "$spi_work/update/discovery.txt"
cat "$spi_work/update/stage/SPAN"
(cd "$spi_work/update/stage" &&
  sha256sum --check --strict SHA256SUMS)
```

The stage contains `ORIGINAL.BIN`, `TARGET.BIN`, RAM size, span, and checksums.
Preparation checks the header, DDR, FSBL, and protected data.
Copy the private `update/` directory to another device. Verify that copy.
Keep the recovery files and stable power available.
The saved `ORIGINAL.BIN` and prepared `TARGET.BIN` are also inputs for the
[USB tool](USB-SPI-REFERENCE.md#check-and-write-a-backup-based-image). Save them before any write.

Apply the stage:

```sh
"$spi_tool" apply "${spi_work:?}/update/stage" "$spi_mtd"
```

Wait for `Complete 16777216-byte target verified. No reboot performed.`
The tool programs only changed erase blocks and verifies the complete chip.
This still erases and writes NOR. Keep power on until verification finishes.

```sh
sha256sum "${spi_work:?}/update/stage/TARGET.BIN"
"$spi_tool" inspect "$spi_mtd"
```

Require the two SHA256 values to match.
An installed target causes no writes. A changed baseline stops before writing.

For one prepare-and-apply command, use a new directory:

```sh
"$spi_tool" flash "$spi_ram" "${spi_work:?}/update-next" "$spi_mtd"
```

## Restore the exact original from a stage

Prepare restoration from fresh chip reads, then apply it:

```sh
"$spi_tool" rollback "${spi_work:?}/update/stage" \
  "$spi_work/rollback" "$spi_mtd"
"$spi_tool" apply "$spi_work/rollback/stage" "$spi_mtd"
sha256sum "$spi_work/update/stage/ORIGINAL.BIN"
"$spi_tool" inspect "$spi_mtd"
```

Require complete verification and matching original/inspect hashes.
This restores the full image saved before that update.
It can restore BPI-SINOVOIP SPI when that was the saved original.
If the stage uses `ORIGINAL_REF`, compare the referenced complete image hash instead.

## Download and restore the BPI-SINOVOIP loader

Use this route when no full original backup or update stage is available.
The download is used on the board for restoration. It is not a firmware build input.
The pinned BSP provides a U-Boot component, not a complete factory chip image.
The tool adds the required SHA256 padding and digest to the raw loader.
It then packs that record with the retained board DDR and FSBL.
It checks the complete target before any SPI write.
It preserves ROM, parameters, and factory data.

```sh
bsp_revision='25f5b88ec4ba34029f964693dc34028b26e6c67c'
bsp_url='https://raw.githubusercontent.com/BPI-SINOVOIP/BPI-M4-bsp'
vendor_sha256='7bb1a0310090aac90dcac9a6e792120639039fbdebd4a4789a9770c63df60915'
curl -fL "$bsp_url/$bsp_revision/rtk-pack/rtk/bpi-m4/"\
'configs/default/linux/u-boot-bpi-m4.bin' \
  -o "${spi_work:?}/vendor-uboot.bin" &&
printf '%s  %s\n' "$vendor_sha256" "$spi_work/vendor-uboot.bin" |
  sha256sum --check --strict
```

Require `vendor-uboot.bin: OK`.
The component is 551,808 bytes, U-Boot 2015.07, March 2019.

```sh
"$spi_tool" --original "${spi_work:?}/vendor-uboot.bin" \
  --original-sha256 "$vendor_sha256" \
  restore-original "$spi_ram" "$spi_work/vendor-restore" "$spi_mtd"
```

Require complete 16 MiB verification.
Use the matching BPI-SINOVOIP 4.9 or Armbian 5.9 SD image after BPI-SINOVOIP loader restoration.
The complete chip hash depends on retained board data.

## Reuse a known original without a duplicate backup

Supply a trusted complete 16 MiB image with `--original FILE` and
`--original-sha256 HASH` before `flash` or `prepare`.
The file must match both complete chip reads.
The stage then stores `ORIGINAL_REF` instead of a new `ORIGINAL.BIN`.
Keep that file at its recorded absolute path. Apply and rollback verify it again.
A loader component hash cannot identify the complete chip.

## Errors and first boot

Keep power on during programming and restoration.
On write/readback failure, the tool attempts to restore the pre-update image.
Exit 2 means restoration was verified. Exit 3 means restoration failed.
For exit 3, use the saved stage with [USB recovery](USB-SPI-INSTALL.md)
on the supported 2 GiB DDR4 board, or use the generated [UART instructions](RECOVERY.md).
Signals are deferred during programming. Power loss can interrupt the write.

After verification, shut down Linux. Select the SD image for the installed SPI.
Manually disconnect and reconnect power with UART attached.
Confirm the U-Boot banner, RAM size, kernel version, and SD root.
Keep the original SD card and private backup until both boot paths work.
