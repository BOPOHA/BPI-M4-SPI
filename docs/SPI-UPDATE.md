# How the SPI update works

The firmware build and the board update are separate operations.
COPR builds our U-Boot loader from source.
The updater combines that loader with data read from the board's SPI NOR.
It then programs the changed erase blocks.
You can also prepare the complete image from saved board data and program it
with `bpi-m4-usb-recovery` on a computer. That route programs the full chip.
See [USB installation, updates, and recovery](USB-SPI-INSTALL.md).

## What COPR builds

| Package | Build inputs and output |
| --- | --- |
| `bpi-m4-spi-devel` | Our packing tool, metadata writer, compatibility hashes, and public header-format key. |
| `bpi-m4-spi` | Upstream U-Boot and checked-in board source. The RPM contains our loader for each RAM size. |
| `bpi-m4-spi-tools` | Checked-in Go source. The RPM contains one static updater executable. |
| `bpi-m4-spi-recovery` | Checked-in Go source from the recovery repository. The host RPM contains `bpi-m4-usb-recovery` and its USB access rule. |

The firmware SPEC uses `bpi-m4-spi-devel` as a build dependency.
Some board source is adapted from BPI-SINOVOIP source.
Its copyright and license notices stay with the source and package.

The builds do not download the BPI-SINOVOIP BSP archive or its prebuilt boot components.
The firmware and development RPMs contain no original ARM/MIPS boot code, DDR records, or FSBL binaries.
The public firmware package contains a loader component, not a complete chip image.

See [build instructions](BUILD.md) and [source provenance](PROVENANCE.md).

```mermaid
flowchart TD
  A[U-Boot and board source] --> B[COPR: compiled loader and metadata]
  B --> C[Board: prepare update]
  D[Two matching reads of the existing SPI chip] --> C
  C --> E[Private complete TARGET.BIN]
  E --> F[Apply: program changed erase blocks]
  F --> G[Verify the complete chip]
```

## What the updater retains

The BPI-M4 still needs its original early boot components.
Our loader does not replace the complete boot chain.

| Chip data | Update behavior |
| --- | --- |
| ARM/MIPS boot code and boot parameters | Retain the bytes before the boot header. |
| DDR records | Check the selected RAM variant and retain the packed record. |
| FSBL: First Stage Boot Loader | Check its size and hash, then retain its bytes. Its position can change with the loader size. |
| Factory data | Retain all bytes from offset `0x200000` to the end of the chip. |
| Boot header and U-Boot loader | Build a new header and install our compiled loader. |

The DDR and FSBL checks use `compatibility.json` from the firmware RPM.
The [compatibility data](https://github.com/BOPOHA/BPI-M4-SPI/blob/main/data/spi-compatibility.json) records the supported sizes and hashes.
The updater reads component bytes from the chip, not from the BSP reference URLs.
See [reference file identities](PROVENANCE.md#retained-board-components).

## Prepare the target

`prepare` reads the complete 16 MiB chip twice.
The reads must match. The tool checks the header, U-Boot SHA256 padding
and digest, RAM variant, FSBL, and erase geometry.
It then builds a complete `TARGET.BIN` with the new loader and retained board data.
It saves the original image, target image, changed erase span, RAM selection, and checksums in a private stage.

`prepare` performs no erase or write.
`prepare-files` does the same work from two matching complete captures.
It can also use a trusted saved full-chip backup as both file inputs.
That checks one saved snapshot; it does not create two independent chip reads.
Both preparation routes make images that the USB tool can program.

A trusted complete original image can replace the duplicate backup.
It must match both chip reads and the supplied SHA256.
The stage then stores `ORIGINAL_REF` and verifies that file again during apply and rollback.
A hash of one loader component cannot establish that match.

## Program the prepared image through USB

For a new image without a board backup, use `prepare-install` and `install`
from the updated USB CLI. This path uses public vendor files and erases the
factory area. See [USB SPI installation](USB-SPI-INSTALL.md) for requirements,
version requirements and current test status. It is separate from the Linux
updater's preservation procedure below.

For a backup-based image, `bpi-m4-usb-recovery restore` can install BOPOHA SPI,
update it, or restore a saved complete image. It checks the target and a
trusted backup from the same board. The retained board data must match.
It loads DDR settings into RAM and sends the complete 16 MiB image.
The final transfer can erase and program the full NOR chip.
It does not perform changed-block programming or USB flash readback.

USB programming needs key rescue with SW2 at 1 and UBOOT KEY and a 2 GiB DDR4 board.
UART is optional with USB CLI 1.1.2. It does not need an SD card in the board during the write.
The USB tool cannot capture a backup. Retain one while the board can boot.
Use the [USB guide](USB-SPI-INSTALL.md) for host downloads, file preparation,
rescue limits, programming, and the SD boot test.

## Apply the update

`apply` checks the stage, including U-Boot code, padding, and digest.
It reads the chip twice again.
An installed target causes no writes.
A chip that differs from the saved original stops the update.

For each changed erase block, the tool erases it, checks that it is blank,
programs the target bytes, and checks the readback.
Unchanged blocks are skipped. The tool then verifies the complete 16 MiB chip.

This is selective flashing of NOR.
The tool changes the loader while it retains other board data.
It does not apply a binary diff file or write individual changed bytes without an erase.
Retained bytes can share a changed erase block. The tool writes those bytes back unchanged.
Keep power on until programming and verification finish.

`flash` and `update` combine prepare and apply. No command reboots the board.
See [copyable update commands](SPI-INSTALL.md#program-bopoha-spi).

## Restore an image

`rollback` prepares the exact original image from a saved stage.
Use `apply` to program the rollback stage.

`restore-original` can use a separately downloaded BPI-SINOVOIP loader.
Tools version 2.2 or later adds SHA256 padding and the raw-code digest before
it combines that loader with the retained board components.
Versions 2.1 and earlier must not be used for this restoration.
This download is a board-side restoration input, not a COPR build input.
See [original loader restoration](SPI-INSTALL.md#download-and-restore-the-bpi-sinovoip-loader).

If programming or verification fails, the tool attempts to restore the pre-update image.
Exit 2 means the original image was restored and verified.
Exit 3 means restoration failed.
Keep the private stage and recovery files. Use [USB recovery](USB-SPI-INSTALL.md)
on the supported board or [UART recovery](RECOVERY.md) if restoration fails.
The stage contains vendor components and board data. Keep it out of public releases.
