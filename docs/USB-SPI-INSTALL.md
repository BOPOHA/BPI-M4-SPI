# Install or update SPI through USB

Use **`bpi-m4-usb-recovery` 1.1.2 or later** on your computer.
The steps are: install the CLI, prepare the image, and flash SPI.
The CLI downloads and checks the files. No manual RPM extraction is needed.

## Requirements and effect

- A **BPI-M4 with 2 GiB DDR4 RAM and 16 MiB NOR SPI**.
  This USB path does not support 1 GiB boards or eMMC writes.
- A Fedora 45 x86_64 or aarch64 host. The recovery RPM installs the CLI,
  DNF download support, and RPM tools. Use an active local user session.
  The COPR signing key must be installed. Allow 128 MiB of free space.
- Internet access for `prepare`. The command gets the latest BOPOHA SPI
  firmware through `dnf download`. Public vendor files use fixed source
  revisions and exact size and SHA256 checks.
- A USB data cable and stable board power. UART is optional.
- **SW2 at 1** and USB rescue entered with **UBOOT KEY** held during
  power-on. Release the key after USB connection. Require Realtek `0bda:1195`.
  See [key entry steps](USB-SPI-REFERENCE.md#connect-in-spi-usb-rescue-mode).
  Automatic rescue after a failed boot is not sufficient for this procedure.
- A compatible SD card for the boot test after the SPI write. No SD card
  is needed in the board during programming.

**No original SPI backup is required for these profiles. They erase the SPI
factory area**, including saved vendor environment and board settings.
They use checked public vendor boot components. They do not restore the
exact original contents from your board. Use [backup restoration](USB-SPI-REFERENCE.md#restore-a-saved-image)
if you must preserve those contents.

**The public-file BOPOHA USB write passed on the 2 GiB DDR4 board.**
The ROM initialized the 16 MiB Winbond NOR chip and returned final USB
status 0. The CLI exited successfully without UART input. After power-on
with SW2 at 0 and no SD card, U-Boot reported revision `d1ff8e73fd12`
and 2 GiB RAM. The SPI loader boot check passed. Linux SD boot was not
part of this test. The stock profile board boot is untested. USB readback is unavailable.

## Install or update the CLI

Run these commands manually in your host terminal. They enable COPR and
install the latest CLI and its dependencies:

```sh
sudo dnf copr enable vorona/bpi-m4
sudo dnf install bpi-m4-spi-recovery
sudo dnf upgrade bpi-m4-spi-recovery
```

Continue as your regular user. Reconnect USB after the access rule is installed.
Check the version:

```sh
bpi-m4-usb-recovery --version
```

Require **1.1.2 or later** for this entry procedure.
Do not run the remaining commands with an older version.
An SSH-only session needs USB access granted by the host administrator.

## Prepare the latest BOPOHA SPI

Run in one host shell:

```sh
usb_work="$HOME/bpi-m4-spi-$(date +%Y%m%d-%H%M%S)"
bpi-m4-usb-recovery prepare --output "$usb_work"
usb_stage="$usb_work/bopoha"
```

`prepare` downloads the original public vendor files and the latest firmware
RPM. It requires the RPM signature and extracted file checksums to pass.
It also checks 2 GiB loader compatibility, builds a complete 16,777,216-byte
image, and saves `TARGET.BIN`, its checksum, and all flash inputs in the stage.
It does not access USB or the board. Use a new work directory for each update.

The default profile is `bopoha`. It uses BOPOHA U-Boot for the
[BOPOHA SD boot path](https://github.com/BOPOHA/BPI-M4-IMAGE).

## Flash SPI

The write command checks the stage again before board access.
First enter USB rescue:

1. Disconnect board power and USB. Remove the SD card.
2. Set **SW2 to 1**.
3. Hold **UBOOT KEY**. Connect the board USB device port to the computer.
   Supply board power.
4. Release the key. Keep SW2 at 1 until programming completes.

UART is optional. Get the current device path:

```sh
bpi-m4-usb-recovery list
usb_device='/dev/bus/usb/BBB/DDD'
```

Replace the placeholder with the path from `list`. It changes after reconnect.
Run the write command as your regular user:

```sh
bpi-m4-usb-recovery flash --stage "$usb_stage" \
  --write --key-rescue --device "$usb_device"
```

The command reads USB descriptors, sets up RAM, and sends the full image.
The final chunk can erase and program all 16 MiB of SPI.
`--key-rescue` confirms that you held UBOOT KEY during power-on with SW2 at 1.
The CLI cannot check the active boot mode through USB. USB detection alone
is not sufficient. Do not use this option after automatic rescue from a
failed boot. There is no UART prompt.

Keep power and USB connected. Wait for
`The ROM returned status 0 for the complete SPI transfer.` and successful
command exit. The CLI gets this result through USB. UART is not required.
For a timeout, follow [timeout instructions](USB-SPI-REFERENCE.md#timeouts-and-verification).
Then power off, insert the matching SD card, set SW2 to 0, disconnect USB data,
and power on. Check Linux login through a display, network connection, or optional UART.
Keep the stage and `SHA256SUMS` for later recovery.

For a later BOPOHA update, repeat `prepare` in a new directory and flash its
`bopoha` stage. Use [backup-based preparation](USB-SPI-REFERENCE.md#prepare-a-target-from-a-saved-backup)
and `restore` when factory settings must be preserved.

## Optional local check

To check a prepared stage without board access:

```sh
bpi-m4-usb-recovery flash --stage "$usb_stage"
```

Require `Plan only. No USB or board operation.` The write command performs
these checks again, so this separate check is optional.

## Build the stock SPI profile

Use this only for the original BPI-SINOVOIP two-stage SD boot path.
It uses the public vendor U-Boot loader. It does not install Linux or recreate
private factory settings. A kernel version such as 5.9 or 7.x does not identify
an SPI profile. The SD image must match the selected boot path.

To build stock SPI from the inputs already downloaded above:

```sh
bpi-m4-usb-recovery build --work "$usb_work" --profile stock
usb_stage="$usb_work/stock"
```

For a stock-only download and build, use a new directory:

```sh
usb_work="$HOME/bpi-m4-stock-$(date +%Y%m%d-%H%M%S)"
bpi-m4-usb-recovery prepare --profile stock --output "$usb_work"
usb_stage="$usb_work/stock"
```

The stock-only path does not download the BOPOHA RPM. `build` uses local
files only. Each profile stage must be new. To select the BOPOHA stage again,
set `usb_stage="$usb_work/bopoha"` in a work directory prepared for BOPOHA.
