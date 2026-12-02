# BPI-M4-SPI

U-Boot loader source and RPM recipes for the Banana Pi BPI-M4 (Realtek RTD1395).
The firmware RPM contains our compiled loader for 1 GiB and 2 GiB boards.
COPR builds it from upstream U-Boot and checked-in board source.
No BPI-SINOVOIP boot binaries are build inputs or package contents.

## Install or update SPI

Prepare the SD card and program the board's SPI chip as separate operations.
The [IMAGE repository](https://github.com/BOPOHA/BPI-M4-IMAGE) prepares the SD card
on your computer. It does not program the board's SPI chip.

| Board state | Tool and procedure |
| --- | --- |
| Linux boots and exposes the complete SPI chip through MTD. | Run `bpi-m4-spi` on the board. Follow [SPI installation and updates](docs/SPI-INSTALL.md). |
| USB rescue is available, and you have a backup from this board. | Run `bpi-m4-usb-recovery` on the computer. Follow [USB SPI installation, updates, and recovery](docs/USB-SPI-INSTALL.md). |
| BPI-SINOVOIP U-Boot works, but Linux has no whole-chip MTD. | Capture the chip through [UART](docs/RECOVERY.md). Then prepare an image for UART programming or the USB tool. |

**USB programming does not need an SD card in the board.** The USB tool can
install BOPOHA SPI, update it, or restore a saved image. It supports only the
tested 2 GiB DDR4 board with a 16 MiB NOR chip. It needs UART confirmation,
a complete image, and a full-chip backup from that board.
USB SPI readback is not available. Save the backup while the board can boot.

The firmware RPM contains `uboot.bin`, not a complete chip image.
Use `bpi-m4-spi prepare` or `prepare-files` to make a private `TARGET.BIN`
with the new loader and retained board data. The USB tool programs that image.
The [USB guide](docs/USB-SPI-INSTALL.md) explains how to get the latest published
firmware on a laptop and prepare it from a saved backup.

SW2 at 1 exposes USB rescue, and a USB descriptor check passed in that mode.
SPI programming at SW2 position 1 is not yet confirmed.
The tested SPI write used rescue after a failed boot, with SW2 at 0.
Removing the SD card alone does not force a working loader into USB rescue.
Use the Linux MTD route for a working board if USB rescue is unavailable.

After SPI programming completes, power off the board. Insert the prepared
BOPOHA SD card, keep SW2 at 0, disconnect USB data, and power on with UART attached.
Read [how the SPI update works](docs/SPI-UPDATE.md) before the first installation.

## Boot paths

BOPOHA SPI uses one U-Boot. It loads the kernel, DTB, and initramfs from SD.
Linux runs the initramfs, which mounts the SD root filesystem.
The BPI-SINOVOIP two-stage SD setup runs a second U-Boot from SD.
Both paths use the board's retained early boot components before U-Boot.

```mermaid
flowchart LR
  subgraph BOPOHA[BOPOHA boot path]
    A[SPI: U-Boot] --> B[Linux kernel and initramfs]
    B --> C[SD root filesystem]
  end
  subgraph VENDOR[BPI-SINOVOIP two-stage SD boot]
    D[SPI: BPI-SINOVOIP U-Boot] --> E[SD: second U-Boot]
    E --> F[Linux 4.9 or Armbian 5.9]
  end
```

The labels 4.9, 5.9, and 7.x identify Linux kernel versions.
SPI has a separate U-Boot version. This source builds U-Boot 2027.01-rc3
for the BOPOHA Linux 7.x boot contract.

BOPOHA SPI reads `/boot/extlinux/extlinux.conf` from an SD partition with a
PARTUUID. Use a compatible kernel, DTB, and initramfs.
The [IMAGE repository](https://github.com/BOPOHA/BPI-M4-IMAGE) prepares that SD layout.
SPI updates do not install a kernel or convert a vendor SD image.

BOPOHA SPI sets the Ethernet MAC address from the SD card identity (CID).
The MAC address stays the same when you use the same card.
A different card can give the board a different MAC address and DHCP address.
The MAC address can differ from the address used with BPI-SINOVOIP SPI.
Check the router's DHCP list or use UART to find the current address.
Do not publish your MAC address, card CID, or network details in a support report.

## Install board packages

Run these commands manually in the Fedora board root terminal:

```sh
dnf copr enable vorona/bpi-m4
dnf install bpi-m4-spi bpi-m4-spi-tools
bpi-m4-spi --version
```

To get the latest published firmware and updater on an existing Fedora board:

```sh
dnf upgrade --refresh bpi-m4-spi bpi-m4-spi-tools
```

Package installation and upgrades do not program SPI. Prepare and apply an
update with the commands in the installation guide.
For programming from a computer, use the [USB guide](docs/USB-SPI-INSTALL.md).

For Armbian or Ubuntu, [extract both COPR RPMs](https://github.com/BOPOHA/BPI-M4-SPI-tools#extract-rpms-on-armbian-or-ubuntu).

- [Update BOPOHA SPI or restore BPI-SINOVOIP SPI](docs/SPI-INSTALL.md).
- [Update from Armbian with BPI-SINOVOIP SPI](docs/ARMBIAN.md).
- [Install, update, or restore SPI through USB without an SD card](docs/USB-SPI-INSTALL.md).
- [Use UART recovery when Linux has no whole-chip MTD](docs/RECOVERY.md).

The installation guide includes the original BPI-SINOVOIP loader URL and SHA256.
Use that loader with the matching BPI-SINOVOIP 4.9 or Armbian 5.9 SD setup.
Use a retained full-chip backup to restore the exact original chip contents.

## RPM files

Firmware is installed in `/usr/lib/bpi-m4/spi`:

| File | Purpose |
| --- | --- |
| `{1,2}GB/uboot.bin` | Our packed U-Boot loader for the selected RAM size. |
| `{1,2}GB/header-key.bin` | Public key for the header format; no board OTP data. |
| `{1,2}GB/uboot.config` | U-Boot build configuration. |
| `{1,2}GB/build-info` | Source revisions, RAM size, and development RPM version. |
| `{1,2}GB/compatibility.json` | Loader hash and required board DDR and FSBL hashes. |
| `{1,2}GB/SHA256SUMS` | Checksums for one RAM variant. |
| `SPICRC.BIN` | RAM CRC helper for manual recovery. |
| `handoff-template.bin` | RAM handoff template for manual recovery. |
| `SHA256SUMS` | Checksums relative to the installed or extracted root. |

Use the updater to assemble a complete chip image.
Do not program the loader component `uboot.bin` directly to `/dev/mtd0`.
Do not execute it with a U-Boot `go` command.
Select the physical RAM size. The DDR records differ between variants.

## Build and maintain

Build `bpi-m4-spi-devel` first. Then build `bpi-m4-spi`, which uses it as a
build dependency. Build the Go updater from the tools repository.
See [build instructions](docs/BUILD.md) for the commands and build order.
All packages use Git source builds in native COPR workers.
Use tools version 2.2 or later with this firmware format.
Versions 2.1 and earlier must not be used for original-loader restoration.

The firmware SPEC pins the upstream U-Boot revision and archive hash.
Checks cover both RAM variants, ELF entry, CPU mailbox, SD boot contract,
loader packing, and compatibility metadata.

| Path | Purpose |
| --- | --- |
| `packaging/bpi-m4-spi.spec` | RPM inputs, build, checks, and installed files. |
| `packaging/bpi-m4-spi-devel.spec` | Native build tools and compatibility data package. |
| `data/spi-compatibility.json` | Required board component hashes and public format key. |
| `src/spi` | Board startup, loader packing, and recovery helpers. |
| `src/u-boot` | SD and secondary-CPU support. |
| `patches/u-boot` | U-Boot board registration and mailbox changes. |
| `tests` | Startup, SD, and CPU handoff checks. |

Keep the [kernel boot contract](https://github.com/BOPOHA/BPI-M4-COPR/blob/main/docs/BOOT-CONTRACT.md)
consistent with the firmware. The complete image layout is specified in
[SPI image format](docs/SPI-IMAGE-FORMAT.md).
Update the SPEC release for package changes.
Check that the download instructions select the latest published RPMs.
Keep fixed revisions and hashes for vendor recovery inputs.
Kernel updates that keep this contract do not need a SPI rebuild.

`make test` runs board checks. Run compilation and release checks
in COPR. `make clean` removes `cache/`, `work/`, `out/`, `.pytest_cache`,
and test bytecode.
Keep private stages and chip captures outside these directories.

## Repositories

| Repository | Product |
| --- | --- |
| [COPR](https://github.com/BOPOHA/BPI-M4-COPR) | Kernel, initramfs, board support, and optional Media packages. |
| [IMAGE](https://github.com/BOPOHA/BPI-M4-IMAGE) | Fedora SD image from published RPMs. |
| [SPI](https://github.com/BOPOHA/BPI-M4-SPI) | SPI firmware and programming instructions. |
| [SPI-tools](https://github.com/BOPOHA/BPI-M4-SPI-tools) | `bpi-m4-spi`: Linux MTD updates and image preparation from files. |
| [SPI-recovery](https://github.com/BOPOHA/BPI-M4-SPI-recovery) | `bpi-m4-usb-recovery`: SPI installation, updates, and recovery through USB. |
| [binaries](https://github.com/BOPOHA/BPI-M4-binaries) | Vendor recovery inputs and source records. |

The USB tool's repository is `BPI-M4-SPI-recovery`. Its RPM is
`bpi-m4-spi-recovery`. Its command is `bpi-m4-usb-recovery`.
Use these exact names for links, package installation, and commands.
The word "recovery" in the name does not limit the tool to failed boards.

## License and sources

See [LICENSE.md](https://github.com/BOPOHA/BPI-M4-SPI/blob/main/LICENSE.md) and [source provenance](docs/PROVENANCE.md).
Keep imported copyright notices and packaged U-Boot license files.
