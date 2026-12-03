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
| USB rescue is available on a 2 GiB DDR4 board. | Use [USB SPI installation](docs/USB-SPI-INSTALL.md). The new public-file path needs no board backup. |
| Neither Linux nor U-Boot starts, and no chip image was saved. | Use the public-file USB path if rescue is available. It erases factory settings. The new image still needs a board boot test. |
| BPI-SINOVOIP U-Boot works, but Linux has no whole-chip MTD. | Use [UART capture](docs/RECOVERY.md) if you need to preserve factory settings. |

**USB programming does not need an SD card in the board.** Version 1.1.2 or later uses `prepare` to download and build a complete
image from checked public vendor files and the latest BOPOHA loader.
Use `flash` to check and program the prepared stage. The `restore` path uses a saved board image and preserves its
factory area. The [USB guide](docs/USB-SPI-INSTALL.md) lists all requirements
before the commands. The profiles are `stock` and `bopoha`. SPI profiles
select the loader; the SD system supplies the kernel version.

Use SW2 at 1 and hold UBOOT KEY during power-on for USB programming.
UART is optional with CLI 1.1.2. USB detection alone does not prove SPI
selection. See the USB guide for the key entry steps.

After SPI programming completes, power off the board. Insert the prepared
BOPOHA SD card, keep SW2 at 0, disconnect USB data, and power on. Check Linux login. UART is optional.
Read [how the SPI update works](docs/SPI-UPDATE.md) before the first installation.

The public-file BOPOHA USB write and SPI loader boot check passed on a
2 GiB DDR4 board. The final USB reply returned status 0. After power-on
with SW2 at 0 and no SD card, U-Boot reported revision `d1ff8e73fd12`.
The stock profile board boot is untested.

The ROM initializes the NOR chip, erases all 16 MiB, and writes the image.
This optional UART view shows the operation inside the board:

![SPI initialization, chip erase, and image programming](docs/images/usb-spi-programming.png)

UART is not required. The CLI waits for the final USB reply and prints
`The ROM returned status 0 for the complete SPI transfer.` when it succeeds.
USB completion does not replace a boot test or flash readback.

## Boot paths

BOPOHA SPI uses one U-Boot. It loads the kernel, DTB, and initramfs from SD.
Linux runs the initramfs, which mounts the SD root filesystem.
The BPI-SINOVOIP two-stage SD setup runs a second U-Boot from SD.
Both paths use vendor early boot components before U-Boot. The Linux updater
retains them. The public-file USB install supplies checked vendor copies.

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
