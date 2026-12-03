# USB SPI reference

Use [Flash BOPOHA SPI through USB](USB-SPI-INSTALL.md) for normal programming.
This file contains image preparation, recovery, and verification details.
Use the variables from the flash guide in the same host shell.
For the low-level commands below, set `usb_tool=bpi-m4-usb-recovery`.
The `prepare`, `build`, and `flash` flow requires version 1.1.2 or later.

## A bricked board without a saved image

Use the [public-file install path](USB-SPI-INSTALL.md) if the board has 2 GiB
DDR4, 16 MiB NOR, and working USB rescue. It uses original public boot files
and the BOPOHA loader. It does not need a capture from the damaged chip.
The new image erases the factory area. The BOPOHA image passed a USB write
and SPI loader boot test on the 2 GiB board. Check boot on your board after
programming.

The CLI cannot read SPI through USB. If you need the exact factory settings
from your board, you must have a saved backup or use a separate chip-read
method. A public install cannot reconstruct those settings.

## Prepare a target from a saved backup

Skip this step if you already have a verified stage for the required firmware.
Set the backup path, its trusted saved SHA256, and the confirmed NOR erase size.
This example uses a previously confirmed 4 KiB erase size:

```sh
backup_file='/absolute/path/to/board-backup.bin'
backup_sha256='TRUSTED_SAVED_BACKUP_SHA256'
spi_erase=4096
printf '%s  %s\n' "$backup_sha256" "$backup_file" |
  sha256sum --check --strict
```

The backup must be a valid, complete 16 MiB image from this board.
A new hash of an unknown file does not prove its source or condition.
For a new capture, save and compare two independent chip reads first.

The tools RPM is for aarch64 boards. On an x86_64 laptop, build the static
image preparation command for the host. If needed, run
`sudo dnf install golang git make` manually first. Use Go 1.26 or later:

```sh
git clone https://github.com/BOPOHA/BPI-M4-SPI-tools.git "$usb_work/tools-source"
(cd "$usb_work/tools-source" && make test tools)
spi_tool="$usb_work/tools-source/bin/bpi-m4-spi"
"$spi_tool" --root "$usb_work/root" prepare-files 2 \
  "$backup_file" "$backup_file" "$spi_erase" "$usb_work/update"
(cd "$usb_work/update/stage" &&
  sha256sum --check --strict SHA256SUMS)
```

These commands read local files and create a stage. They do not access the board.
Both input paths refer to the same trusted saved snapshot. This does not make
two new chip reads. Preparation checks firmware compatibility and retains
that snapshot's ROM, parameters, DDR, FSBL, and factory data.
Use a new work directory for each firmware update.
Keep the original factory backup even when you save later BOPOHA snapshots.

After preparation, use `$usb_work/update/stage` as `usb_stage` below.
If a stage contains `ORIGINAL_REF`, use the referenced complete backup and its
recorded hash instead of `ORIGINAL.BIN`.

## Restore a saved image

To recover a failed loader, use a saved complete working image from this board.
You can use that same file for both `image_file` and `backup_file`, with its
trusted saved hash for both SHA256 arguments. A separate factory image is
not required. Both images must pass the CLI's format and record checks.
Use the `restore` command below. For exact factory restoration, the
saved complete image must contain the original factory contents.
Do not use the loader component `uboot.bin` as a complete image.

## Check and write a backup-based image

Select the stage from backup-based preparation:

```sh
usb_stage="$usb_work/update/stage"
(cd "$usb_stage" && sha256sum --check --strict SHA256SUMS)
image_file="$usb_stage/TARGET.BIN"
image_sha256="$(awk '$2 == "TARGET.BIN" {print $1}' "$usb_stage/SHA256SUMS")"
```

Keep `backup_file` and `backup_sha256` from preparation. Set `settings_file`
and `header_key` from a public-file stage:

```sh
settings_file="$usb_work/bopoha/settings.bin"
header_key="$usb_work/bopoha/header-key.bin"
```

If you use a saved image only, `prepare --profile stock --output NEW_DIR`
can supply these public files without a BOPOHA firmware download.
For exact saved-image restoration,
set `image_file="$backup_file"` and `image_sha256="$backup_sha256"` instead.

```sh
"$usb_tool" restore \
  --image "$image_file" --sha256 "$image_sha256" \
  --backup "$backup_file" --backup-sha256 "$backup_sha256" \
  --header-key "$header_key" --settings "$settings_file" --ram-gib 2
```

Require `Plan only. No USB or board operation.` This checks both images,
their headers, the U-Boot records, and retained board data. To write, connect
USB rescue, select `usb_device`, and repeat that command with
`--write --key-rescue --device "$usb_device"`. Follow the key entry steps and boot test
in the main guide. Do not use `install` for a backup-based image.

## Connect in SPI USB rescue mode

1. Disconnect board power and USB data. Wait five seconds.
2. Set **SW2 to 1**. Remove the SD card.
3. Hold **UBOOT KEY** during power-on. Keep SW2 at 1 until the SPI
   programming command completes. INSTALL KEY did not enter USB rescue.
4. Connect the board USB device port to the host with a data cable.
   Supply board power. Release the key.
5. Run `"$usb_tool" list`. Require Realtek `0bda:1195`.
6. Set `usb_device` to the current path from that output:

```sh
usb_device='/dev/bus/usb/BBB/DDD'
```

`list` reads sysfs. It does not write RAM or flash. UART is optional.
The forced USB test used SW2 at 1 and UBOOT KEY held during power-on.
The public-file BOPOHA image programmed the 16 MiB Winbond NOR chip.
All 64 chunks returned USB status 0. The CLI exited successfully without
UART input. After power-on with SW2 at 0 and no SD card, U-Boot reported
revision `d1ff8e73fd12` and 2 GiB RAM. The SPI loader boot check passed.
Linux SD boot was not part of this test. USB readback is unavailable.

The public boot code selects the host flash type in forced USB mode.
Automatic rescue after a failed boot can keep the previous boot source.
A previous attempt selected eMMC and stopped at the first chunk.
USB detection alone does not prove SPI selection. The CLI cannot query
this selection. `--key-rescue` confirms the physical entry procedure;
it is not a USB mode check. Do not use it after automatic rescue or with
SW2 at 0 and UBOOT KEY held. If the device does not appear, check the cable and power.
Do not erase a working loader to force rescue.

### Boot mode selection

The public vendor `bootmon-new.bin` selects the boot mode from GPIO 16 and
GPIO 17 in function offset `0x991c`. The tested switch and key states map
as follows. Forced USB completed the SPI write with final USB status 0.

| SW2 | UBOOT KEY at power-on | Boot mode |
| --- | --- | --- |
| 0 | Released | SPI |
| 0 | Held | NAND |
| 1 | Released | eMMC |
| 1 | Held | Forced USB |

In forced USB mode, handler offset `0xd770` accepts the host flash-type
field. Value 1 selects NOR SPI. The CLI uses that value in DDR and SPI
frames. Other rescue modes can retain their boot source.

## Timeouts and verification

### Final status 8

The test with SW2 at 0 and UBOOT KEY held returned status 8 after the
final chunk. INSTALL KEY then booted the existing loader, which still
reported revision `93a920c2ec8f`. The new loader was not installed in
that attempt.
The public vendor boot code uses this value for a failed bounds check
before a storage write. This does not prove which handler ran in the
board's key rescue session. Do not treat it as success or repeat the write.
The USB tool cannot confirm the resulting SPI contents.


### First chunk timeout

If the CLI stops at chunk 1, the final erase and program command was not sent.
If UART is attached and shows `start emmc init`, the ROM selected eMMC.
Do not repeat `flash` or run `probe` in that session.
Power off and disconnect USB. Use the key entry procedure with SW2 at 1 and UBOOT KEY
before another attempt. Do not erase a working loader to force rescue.

### Final chunk timeout

The final USB reply can take up to 15 minutes. The ROM can continue programming
when a host command times out. Keep power connected after a final timeout.
Do not reset, reconnect USB, or repeat the write.
Read a pending reply with:

```sh
"$usb_tool" wait-spi --device "$usb_device"
```

This command reads a pending USB reply. It sends no RAM or flash command.
Exit status 2 means the reply has not arrived. Keep power connected.
Do not run `probe` after DDR setup or during programming.

USB status 0 confirms the transfer result. It does not prove SPI readback.
The USB tool cannot read back flash. Test the boot chain with the prepared SD card.
When Linux exposes the whole-chip MTD, run `bpi-m4-spi inspect` in the board
root terminal. Compare its SHA256 with `image_sha256` for full-chip verification.

## Tool names

| Item | Current name |
| --- | --- |
| Repository | [BPI-M4-SPI-recovery](https://github.com/BOPOHA/BPI-M4-SPI-recovery) |
| Fedora RPM | `bpi-m4-spi-recovery` |
| Host command | `bpi-m4-usb-recovery` |
| Board updater and file preparation command | `bpi-m4-spi` from `BPI-M4-SPI-tools` |

Keep these existing names in commands and links. The USB tool's scope includes
installation, updates, and recovery. A package or repository rename needs
a separate migration for existing installations and COPR builds.
