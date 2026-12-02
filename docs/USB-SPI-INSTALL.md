# Install, update, or restore SPI through USB

Run `bpi-m4-usb-recovery` on a Linux computer to program the BPI-M4 SPI NOR.
The board does not need Linux or an SD card during the USB write.
Use the same operation to install BOPOHA SPI, update its loader, or restore
a saved complete image. The command is named `restore` for all three uses.

This procedure supports only the tested **2 GiB DDR4 BPI-M4 with 16 MiB NOR**.
The recorded hardware test restored SPI and then booted Fedora from SD.
A separate first-installation or routine USB update test has not been recorded.
The USB tool cannot read SPI or create a backup. It does not support eMMC writes.
You need a trusted full-chip backup from this board, its saved SHA256,
and UART at 115200 baud, 8N1.

## Choose the route

| What you have | Next step |
| --- | --- |
| A prepared update stage with `TARGET.BIN`, `ORIGINAL.BIN`, and `SHA256SUMS`. | Copy the stage to the computer and check it. Continue at [select the files](#select-the-files). |
| A trusted complete backup from this board. | Download current firmware and [prepare a target from files](#prepare-a-target-from-a-saved-backup). |
| A board that boots, but no backup. | Use [Linux MTD preparation](SPI-INSTALL.md#program-bopoha-spi) or [UART capture](RECOVERY.md#capture-the-original-chip) to save its data first. |
| A board that cannot boot, with no backup. | This tool cannot prepare a safe image for it. Obtain the saved data from this board before a USB write. |

Keep backups and prepared images private. A backup from another board is
not a substitute. The firmware RPM's `uboot.bin` is a loader component.
Do not use it as the USB `--image` input.

Prepare the SD card separately with
[BPI-M4-IMAGE](https://github.com/BOPOHA/BPI-M4-IMAGE).
Writing that card on the laptop does not program SPI.
Remove the card from the board during the USB operation. Insert it after
SPI programming completes to test the complete boot chain.

## Install the host tool

Use Fedora 45 on an x86_64 or aarch64 computer.
Run these privileged installation commands manually in your host terminal:

```sh
sudo dnf copr enable vorona/bpi-m4
sudo dnf install bpi-m4-spi-recovery curl rpm cpio
sudo dnf upgrade --refresh bpi-m4-spi-recovery
```

Continue as your regular local user. Keep the same shell for this guide:

```sh
set -e
bpi-m4-usb-recovery --version
usb_work="$(mktemp -d "$HOME/bpi-m4-usb.XXXXXX")"
mkdir "$usb_work/rpms" "$usb_work/root"
```

Installation puts files on the computer. It does not access the board.
The RPM installs the USB access rule for the active local user.
Reconnect the board after installation. For an SSH-only host session,
an administrator must grant USB device access manually.
See the [host tool README](https://github.com/BOPOHA/BPI-M4-SPI-recovery#install-the-host-rpm)
for access rules and local builds.

## Download the latest published firmware

Download the aarch64 firmware RPM even on an Intel or AMD laptop.
Do not install the board firmware RPM on the laptop.
These commands download and extract files. They do not access USB or SPI:

```sh
dnf --releasever=45 --forcearch=aarch64 --refresh \
  --repo=copr:copr.fedorainfracloud.org:vorona:bpi-m4 \
  download --arch=aarch64 --destdir "$usb_work/rpms" bpi-m4-spi
set -- "$usb_work/rpms"/bpi-m4-spi-*.aarch64.rpm
[ "$#" -eq 1 ]
rpmkeys --checksig "$1"
rpm2cpio "$1" > "$usb_work/firmware.cpio"
(cd "$usb_work/root" && cpio -idm --quiet < "$usb_work/firmware.cpio")
(cd "$usb_work/root" &&
  sha256sum --check --strict usr/lib/bpi-m4/spi/SHA256SUMS)
header_key="$usb_work/root/usr/lib/bpi-m4/spi/2GB/header-key.bin"
cat "$usb_work/root/usr/lib/bpi-m4/spi/2GB/build-info"
```

Require the RPM signature and digests to report `OK`. Stop on `NOKEY` or
any failed check. Require every extracted file checksum to report `OK`.
The COPR key is supplied through the repository enabled in the installation step.
The download selects the latest available published RPM, not an unfinished build.
Keep the RPM and `build-info` with your private update records.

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

## Select the files

For a stage prepared above, use these paths. For a stage copied from the
board, replace `usb_stage` with its absolute path:

```sh
usb_stage="$usb_work/update/stage"
(cd "$usb_stage" && sha256sum --check --strict SHA256SUMS)
image_file="$usb_stage/TARGET.BIN"
backup_file="$usb_stage/ORIGINAL.BIN"
image_sha256="$(awk '$2 == "TARGET.BIN" {print $1}' "$usb_stage/SHA256SUMS")"
backup_sha256="$(awk '$2 == "ORIGINAL.BIN" {print $1}' "$usb_stage/SHA256SUMS")"
```

Use `TARGET.BIN` to install or update BOPOHA SPI. To restore a saved working
image, set `image_file` to that complete image and `image_sha256` to its
trusted saved hash. Keep a trusted backup from the same board as `backup_file`.
If a stage contains `ORIGINAL_REF`, use the referenced complete backup and
its recorded hash instead of `ORIGINAL.BIN`.
Keep the matching firmware header key available.

Download the fixed DDR settings file used by the USB ROM:

```sh
settings_file="$usb_work/hw_setting_2DDR4_2GB_2400.bin"
curl -fL 'https://raw.githubusercontent.com/BOPOHA/BPI-M4-binaries/6b0a06034712882ef07b4d4d40c75751b08f5f30/vendor/bpi-m4/hw_setting_2DDR4_2GB_2400.bin' \
  -o "$settings_file"
printf '%s  %s\n' \
  dd5ce8f46ca211d387151f17a380008ae7b1854ea6c17ce35b369ed97386f2b1 \
  "$settings_file" | sha256sum --check --strict
```

Require `OK`. The file must have 3112 bytes. The CLI checks its fixed identity.

## Check the plan before board access

```sh
bpi-m4-usb-recovery restore \
  --image "$image_file" --sha256 "$image_sha256" \
  --backup "$backup_file" --backup-sha256 "$backup_sha256" \
  --header-key "$header_key" --settings "$settings_file" --ram-gib 2
```

Require `Plan only. No USB or board operation.` Stop if any check fails.
This command checks both images, their headers and U-Boot records, and the
retained board data. It performs no USB, RAM, or flash operation.

## Connect in SPI USB rescue mode

1. Disconnect board power and USB data. Wait five seconds.
2. Set **SW2 to 0**. Remove the SD card.
3. Connect UART. Open a separate terminal at 115200 baud, 8N1.
   Use a 3.3 V TTL adapter. Leave its power pin disconnected.
4. Connect the board's USB device connection to the host with a data cable.
   Connect board power. Run `bpi-m4-usb-recovery list` on the host.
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

## Program SPI and test SD boot

Run the checked command with the explicit write arguments added:

```sh
bpi-m4-usb-recovery restore \
  --image "$image_file" --sha256 "$image_sha256" \
  --backup "$backup_file" --backup-sha256 "$backup_sha256" \
  --header-key "$header_key" --settings "$settings_file" --ram-gib 2 \
  --write --device "$usb_device"
```

This operation reads USB descriptors, writes DDR settings to RAM, and sends
the complete image. The final chunk can erase and program all 16 MiB of SPI.
It does not use the Linux updater's changed-block method. Keep power and USB connected.

After the first chunk, UART must show `start spi init.` and successful
initialization of the 16 MiB NOR chip. Enter exactly `start spi init.` in the
CLI terminal to continue. If UART shows `start emmc init.`, stop. Do not confirm.
Do not run `probe` after DDR setup or during programming.

Wait for `W_S done.` on UART and the final USB reply. The CLI waits up to
15 minutes. Programming can continue after a host timeout. While UART shows
progress, keep power connected and do not reset or repeat the write.
Use `bpi-m4-usb-recovery wait-spi --device "$usb_device"` to read a pending reply.
This command sends no RAM or flash command. Exit status 2 means the reply
has not arrived. Keep power connected.

After programming completes, power off. Insert the prepared BOPOHA SD card.
Keep SW2 at 0, disconnect USB data, and power on. Check the U-Boot banner,
RAM size, kernel, and UART login prompt. For vendor restoration, use the
matching BPI-SINOVOIP 4.9 or Armbian 5.9 SD setup.

USB status 0 confirms the transfer result. It does not prove SPI readback.
The USB tool has no flash readback. Use the boot test to check the boot chain.
When Linux exposes the whole-chip MTD, use `bpi-m4-spi inspect` in the board
root terminal and compare its SHA256 with `image_sha256` for full-chip verification.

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
