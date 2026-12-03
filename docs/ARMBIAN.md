# Install from Armbian with BPI-SINOVOIP SPI

Use this procedure on aarch64 Armbian or Ubuntu that boots through the original
BPI-SINOVOIP SPI. The original loader is already on the chip.
The updater reads the chip, retains board data, and prepares our loader update.
See [how the SPI update works](SPI-UPDATE.md).

Run commands manually in the board root terminal. Keep the same shell.
Confirm the physical RAM size. Examples use a 2 GiB board.

## Download

Follow [the RPM extraction commands](https://github.com/BOPOHA/BPI-M4-SPI-tools#extract-rpms-on-armbian-or-ubuntu).
They use `dnf download` to get the latest published firmware and tools from COPR.
They check RPM signatures, extract both RPMs, and check the extracted file hashes.
They set `spi_tool`, `spi_root`, and `spi_work`.
No Go compiler or Fedora installation is required.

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

If no whole-chip MTD is available, use [the UART capture route](RECOVERY.md).
With a saved full-chip backup and SPI USB rescue, use
[USB SPI installation](USB-SPI-INSTALL.md) from the computer.
That route supports only 2 GiB DDR4 boards. Use key rescue with SW2 at 1 and UBOOT KEY.
UART is optional with USB CLI 1.1.2.
The executable cannot add a kernel SFC driver.

## Update and restore

Follow [prepare, apply, and verify](SPI-INSTALL.md#program-bopoha-spi).
Keep `update/stage/ORIGINAL.BIN` for exact BPI-SINOVOIP restoration.
Use [stage rollback](SPI-INSTALL.md#restore-the-exact-original-from-a-stage)
to return to the captured BPI-SINOVOIP SPI.

## Boot BOPOHA SPI

Prepare a compatible SD image before the first BOPOHA SPI boot.
Use [BPI-M4-IMAGE](https://github.com/BOPOHA/BPI-M4-IMAGE) for the supported layout.

BOPOHA SPI uses one U-Boot to load Linux and initramfs through extlinux.
The BPI-SINOVOIP two-stage setup loads a second U-Boot from SD.
Updating SPI does not convert that SD layout or install a kernel.
An extlinux file alone is insufficient: the kernel and DTB must match the
[BOPOHA boot contract](https://github.com/BOPOHA/BPI-M4-COPR/blob/main/docs/BOOT-CONTRACT.md).

After a verified update, shut down Armbian. Insert the compatible SD card.
Disconnect and reconnect power with UART attached.
Keep the original Armbian card for use after BPI-SINOVOIP restoration.
