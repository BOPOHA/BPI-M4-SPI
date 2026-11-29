# Prepare a SPI update on the BPI-M4

The download bundle can run directly on the board. This removes host-side SSH
staging: the board verifies the bundle, captures its NOR twice, prepares the
target and prints the exact command for the user to apply. Preparation does
not write SPI or reboot. Rollback uses the same local tools and a fresh capture.

This route requires a qualified kernel MTD interface for the complete boot NOR.
It cannot supply the missing driver in older kernels. See the kernel project's
[SPI-NOR qualification](https://github.com/BOPOHA/BPI-M4-COPR/blob/main/docs/SPI-NOR.md)
and [installation guide](https://github.com/BOPOHA/BPI-M4-SPI/blob/main/docs/SPI-INSTALL.md). Read-only enumeration and matching
captures do not establish safe erase/write or successful cold boot.

## Download and prerequisites

Choose a successful [SPI update workflow run](https://github.com/BOPOHA/BPI-M4-SPI/actions/workflows/spi-update.yml)
whose source includes `bpi-m4-spi-local`. Earlier artifacts from runs 46292527461 and
46320155502 contain the retired custom MTD helper; choose a newer source using
native `mtd-utils`. Download the artifact for the confirmed
1 GiB or 2 GiB RAM variant. Extract the GitHub artifact ZIP to obtain its tarball
and checksum file; copy those files to the board, or download using an already
configured GitHub CLI. No compiler or Git checkout is required; install native
distribution tools once.

The board needs Bash, Python 3.6 or later, OpenSSL, coreutils and `mtd-utils`.
On Fedora, the user runs `dnf install mtd-utils python3 openssl` in an existing
administrator terminal. Use the board's `aarch64` packages; host `x86_64`
executables cannot run on it. The tool requires `mtd_debug` and `flashcp` with
`-p` support (copy only differing erase blocks). Preparation
does not install dependencies or request privileges. Use the user's existing
administrator terminal for MTD access, retaining normal device permissions.
Each preparation requires at least 128 MiB free on its destination filesystem.
Use persistent SD storage outside checkout cleanup paths; keep the original
vendor SD system and a working UART recovery console available for qualification.

On the board, verify the tarball hash against the selected workflow summary,
then unpack and verify its contents (2 GiB example):

```sh
sha256sum --check --strict bpi-m4-spi-2GB.tar.gz.sha256
tar -xzf bpi-m4-spi-2GB.tar.gz
cd bpi-m4-spi-2GB
sha256sum --check --strict SHA256SUMS
```

The downloaded standalone version of this guide is `LOCAL.md`; the complete
installation/UART guide is `INSTALL.md`.

## Prepare and apply

Inspect `/proc/mtd` and `/sys/class/mtd` to select the observed whole-chip NOR
character node. Do not assume `/dev/mtd0`; neither `/dev/mtdblock*` nor
`/dev/mmcblk*` is a target. The current supported chip is the 16 MiB Winbond
`ef4018` (`00ef4018` in vendor U-Boot), with measured erase geometry.

Run in the board administrator terminal, substituting the actual node and
an unused directory under an existing parent:

```sh
python3 ./bpi-m4-spi-local prepare /dev/mtdN 2 user-m4 /root/spi-install
```

Use `1` for a confirmed 1 GiB board. Preparation verifies the bundled files,
saves discovery and two complete matching captures, validates the installed
DDR/FSBL and candidate, and creates `/root/spi-install/stage`. The full target
preserves the chip's parameters, ROM prefix and factory tail.

Review `discovery.txt`, `stage/manifest.json` and the generated recovery files.
Copy the entire private `/root/spi-install` directory to another device before
flashing, so it remains available if the board cannot boot. Do not publish chip
images or factory data. The user does not need a backup before preparation.

After the kernel's write path is qualified, run the exact command printed by
the tool and saved in `stage/APPLY.txt`. It checks hashes again, compares the
physical chip with the captured baseline, programs only differing erase blocks
using upstream `flashcp -p -v`, then reads back the
complete chip with `mtd_debug` and compares it with the prepared image. Matching
ROM, parameters and factory blocks are not erased. Ordinary `flashcp` without
`-p` must not be used on the full image. The script attempts restoration after
a detected
programming failure while Linux remains running. No reboot occurs; follow
`INSTALL.md` for SD selection, power cycling and boot verification.

## Prepare rollback on the board

Keep the original installation directory. With a qualified MTD interface still
available, run from the same verified bundle:

```sh
python3 ./bpi-m4-spi-local rollback /dev/mtdN \
  /root/spi-install/stage /root/spi-rollback
```

The rollback directory must be new. The tool verifies the original stage,
captures the currently installed chip twice and prepares restoration to that
stage's saved original image. It rejects differences in preserved parameter,
ROM or factory areas. It carries the original UART writer/helpers and
regenerates `RAM-HANDOFF.txt` with the rollback images' actual sizes and hashes.

Review the new stage and run its printed command manually. After successful
full-chip verification, power-cycle with the compatible vendor SD system.
If the running kernel has no MTD interface or Linux cannot start, follow the
saved UART instructions in `INSTALL.md`. SW2 USB restoration remains unqualified.
