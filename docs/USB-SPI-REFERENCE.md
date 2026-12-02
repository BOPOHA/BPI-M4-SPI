# USB SPI reference

Use [Flash BOPOHA SPI through USB](USB-SPI-INSTALL.md) for normal programming.
This file contains image preparation, recovery, and verification details.
Use the variables from the flash guide in the same host shell.
For the low-level commands below, set `usb_tool=bpi-m4-usb-recovery`.
The `prepare`, `build`, and `flash` flow requires version 1.1.0 or later.

## A bricked board without a saved image

Use the [public-file install path](USB-SPI-INSTALL.md) if the board has 2 GiB
DDR4, 16 MiB NOR, and working USB rescue. It uses original public boot files
and the BOPOHA loader. It does not need a capture from the damaged chip.
The new image erases the factory area. Its boot still needs a board test.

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
`--write --device "$usb_device"`. Follow the UART confirmation and boot test
in the main guide. Do not use `install` for a backup-based image.

## Connect in SPI USB rescue mode

1. Disconnect board power and USB data. Wait five seconds.
2. Set **SW2 to 0**. Remove the SD card.
3. Connect UART. Open a separate terminal at 115200 baud, 8N1.
   Use a 3.3 V TTL adapter. Leave its power pin disconnected.
4. Connect the board's USB device connection to the host with a data cable.
   Connect board power. Run `"$usb_tool" list` on the host.
5. Set `usb_device` to the current `/dev/bus/usb/BBB/DDD` path from that output.

Replace this placeholder with the path from your own `list` output:

```sh
usb_device='/dev/bus/usb/BBB/DDD'
```

`list` reads sysfs. It does not write RAM or flash.
The tested board entered USB rescue automatically after a failed SPI boot,
with SW2 at 0 and without the BOOT key held.
SW2 at 1 also exposes USB rescue. On 2026-12-02, the installed
`bpi-m4-usb-recovery 1.0-1.git0d2a95d09c5f.fc45` passed `list` and `probe`
in that mode. The probe read USB descriptors and found bulk IN `0x81`
and OUT `0x02`, each with 512-byte packets. It sent no Realtek command
and wrote no RAM or flash. SPI programming at SW2 position 1 remains untested.
The USB interface alone does not prove that the ROM will select SPI.

Removing an SD card alone does not force a working loader into USB rescue.
If `0bda:1195` does not appear, stop. Check the cable, power, and rescue state.
Use [Linux MTD](SPI-INSTALL.md) for a working board if rescue is unavailable.
Do not erase a working loader to force rescue. Keep SW2 at 0 for this
confirmed SPI write procedure. Do not use SW2 position 1 as a verified SPI write route.

## Timeouts and verification

The final USB reply can take up to 15 minutes. The ROM can continue programming
when a host command times out. While UART shows progress, keep power connected.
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
