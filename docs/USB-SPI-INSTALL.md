# Install or update SPI through USB

Use `bpi-m4-usb-recovery` on your computer to install the latest BOPOHA SPI
on the board.
The normal flow is: install the CLI, prepare the image, connect the board,
and flash SPI. The same steps apply to later updates.

## Requirements and effect

- A **BPI-M4 with 2 GiB DDR4 RAM and 16 MiB NOR SPI**.
- A Fedora 45 x86_64 or aarch64 computer with **CLI 1.1.2 or later**.
  Use an active local user session. The COPR signing key must be installed.
- Internet access for `prepare` and 128 MiB of free space.
- A USB data cable and stable board power.
- **SW2 at 1 and UBOOT KEY held during power-on** for USB entry.

**No SD card, UART adapter, or original SPI backup is required to flash SPI.**
The public-file image **erases the SPI factory area**, including saved vendor
settings. Use [backup restoration](USB-SPI-REFERENCE.md#restore-a-saved-image)
if you must preserve those settings. This USB path does not support 1 GiB
boards or eMMC writes.

For Linux boot after the update, use a matching
[BOPOHA SD image](https://github.com/BOPOHA/BPI-M4-IMAGE).
The USB write and SPI loader boot check passed on the 2 GiB DDR4 board.
See [test results](USB-SPI-REFERENCE.md#connect-in-spi-usb-rescue-mode).

## 1. Install or update the CLI

For first installation, run these commands manually on your computer:

```sh
sudo dnf copr enable vorona/bpi-m4
sudo dnf install bpi-m4-spi-recovery
```

If the CLI is already installed, update it instead:

```sh
sudo dnf upgrade --refresh bpi-m4-spi-recovery
```

Check the version:

```sh
bpi-m4-usb-recovery --version
```

Require **1.1.2 or later**. Continue as your regular user.
Reconnect USB after first installation so that the access rule applies.
An SSH-only session needs USB access granted by the host administrator.

## 2. Prepare the latest BOPOHA SPI

Run in one host shell:

```sh
usb_work="$HOME/bpi-m4-spi-$(date +%Y%m%d-%H%M%S)"
bpi-m4-usb-recovery prepare --output "$usb_work"
```

The CLI downloads the latest signed SPI firmware RPM through DNF. It also
gets the public vendor boot files, checks all inputs, and builds the complete
image. Download, extraction, checks, and image assembly are automatic.
`prepare` does not access the board. Use a new directory for each update.

## 3. Connect and flash SPI

1. Disconnect board power and USB. Remove the SD card.
2. Set **SW2 to 1**.
3. Hold **UBOOT KEY**. Connect the board USB device port to the computer.
   Supply board power.
4. Release the key. Keep SW2 at 1 until programming completes.

Get the current USB device path:

```sh
bpi-m4-usb-recovery list
```

Require Realtek `0bda:1195`. Replace the placeholder below with the path
from `list`. The path changes after reconnect:

```sh
usb_device='/dev/bus/usb/BBB/DDD'
bpi-m4-usb-recovery flash --stage "$usb_work/bopoha" \
  --write --key-rescue --device "$usb_device"
```

`--key-rescue` confirms the physical entry steps above. The CLI checks the
image, sets up RAM, and programs the complete SPI chip. No UART input is
required. Keep board power and USB connected.

## 4. Wait for completion and boot

Wait for this message and successful command exit:

```text
The ROM returned status 0 for the complete SPI transfer.
```

The CLI detects completion through USB. The final reply can take up to
15 minutes. If it times out or reports an error, follow
[timeout instructions](USB-SPI-REFERENCE.md#timeouts-and-verification).

After success, power off. Set **SW2 to 0**. Insert the matching BOPOHA SD
card, disconnect USB data, and power on without holding a key.
Check Linux login through a display, network connection, or optional UART.
Keep the work directory for later recovery. USB flash readback is unavailable.

For the next update, repeat steps 2 through 4 with a new work directory.

## Optional profiles and checks

These are not required for a normal BOPOHA update.

To check local files without board access:

```sh
bpi-m4-usb-recovery flash --stage "$usb_work/bopoha"
```

The write command performs these checks automatically.

To build the stock vendor loader from the downloaded inputs:

```sh
bpi-m4-usb-recovery build --work "$usb_work" --profile stock
```

Then follow steps 3 and 4 with `--stage "$usb_work/stock"`.
Stock uses the original BPI-SINOVOIP two-stage SD boot path. Its board boot
is untested. It does not install Linux or restore private factory settings.
For a stock-only download, use `prepare --profile stock --output NEW_DIR`.

For a saved-image restore or other failures, use the
[USB reference](USB-SPI-REFERENCE.md).
