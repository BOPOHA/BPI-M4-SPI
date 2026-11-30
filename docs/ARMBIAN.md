# Install from Armbian with BPI-SINOVOIP SPI

Use this procedure on aarch64 Armbian or Ubuntu that boots through the original
BPI-SINOVOIP SPI. The original loader is already on the chip.
The updater reads and backs up that image before programming BOPOHA SPI.

Run commands manually in the board root terminal. Keep the same shell.
Confirm the physical RAM size. Examples use a 2 GiB board.

## Download

Follow [the RPM extraction commands](https://github.com/BOPOHA/BPI-M4-SPI-tools/blob/main/docs/DOWNLOADS.md).
They download existing COPR builds, verify hashes, and extract both RPMs.
They set `spi_tool`, `spi_root`, and `spi_work`.
No Go compiler or Fedora installation is required.

![Armbian SPI installation](demo/armbian-update.svg)

[Copyable commands](demo/armbian-update.txt). The animation shows instructions
and condensed example output. It does not record a hardware test.

## Confirm the boot NOR

```sh
uname -m
uname -r
cat /proc/mtd
for mtd_sysfs in /sys/class/mtd/mtd[0-9]*; do
  [ -d "$mtd_sysfs" ] || continue
  printf '\n%s\n' "$mtd_sysfs"
  cat "$mtd_sysfs/name" "$mtd_sysfs/type" "$mtd_sysfs/size" \
    "$mtd_sysfs/erasesize" "$mtd_sysfs/writesize"
  readlink -f "$mtd_sysfs"
done
```

Require aarch64 userspace and a whole-chip NOR on the boot SFC at `0x9801a800`.
Capacity must be 16,777,216 bytes (`01000000` in `/proc/mtd`).
Erase size must be 4–64 KiB, in powers of two. Writesize must be 1.

The kernel can expose a different device name from `bpi-m4-boot-nor`.
Pass the confirmed whole-chip node explicitly.
Use `/dev/mtd0` only after confirming its mapping:

```sh
spi_mtd=/dev/mtd0
spi_ram=2
"$spi_tool" inspect "$spi_mtd"
```

Use `spi_ram=1` only on a confirmed 1 GiB board.
Do not infer RAM size from usable Linux memory.
The tool checks sysfs, MTD ioctl geometry, and two complete reads.

If no whole-chip MTD is available, use [the UART route](RECOVERY.md).
The executable cannot add a kernel SFC driver.

## Update and restore

Follow [prepare, apply, and verify](SPI-INSTALL.md#program-bopoha-spi).
Keep `update/stage/ORIGINAL.BIN` for exact vendor restoration.
Use [stage rollback](SPI-INSTALL.md#restore-the-exact-original-from-a-stage)
to return to the captured BPI-SINOVOIP SPI.

For a write-process test, keep Armbian running during update and rollback.
Require complete verification after each write.
After rollback, compare the saved original hash with `inspect`.
Then power-cycle with the original Armbian SD card.

## Boot BOPOHA SPI

Prepare a compatible SD image before the first BOPOHA SPI boot.
Use [BPI-M4-IMAGE](https://github.com/BOPOHA/BPI-M4-IMAGE) for the supported layout.

BOPOHA SPI uses one U-Boot to load Linux and initramfs through extlinux.
The vendor two-stage setup loads a second U-Boot from SD.
Flashing SPI does not convert that SD layout or install a kernel.
An extlinux file alone is insufficient: the kernel and DTB must match the
[BOPOHA boot contract](https://github.com/BOPOHA/BPI-M4-COPR/blob/main/docs/BOOT-CONTRACT.md).

After a verified update, shut down Armbian. Insert the compatible SD card.
Disconnect and reconnect power with UART attached.
Keep the original Armbian card for use after vendor restoration.
