# SPI installation and rollback

The canonical guide is maintained with the separately released updater:
[BPI-M4-SPI-tools: SPI-INSTALL.md](https://github.com/BOPOHA/BPI-M4-SPI-tools/blob/main/docs/SPI-INSTALL.md).
It covers first installation on Ubuntu/Armbian by unpacking both COPR RPMs,
Fedora installation, complete read-only NOR capture, manual programming,
rollback, UART recovery and the build/hardware qualification record.

This repository builds only the `bpi-m4-spi` firmware RPM, containing both
1 GiB and 2 GiB variants. The tools RPM comes from
[BPI-M4-SPI-tools](https://github.com/BOPOHA/BPI-M4-SPI-tools).
Both install files without programming storage or rebooting the board.

[Firmware files and format](../README.md#firmware-files) define the shared
interface. Existing private stages and UART recovery backups remain valid;
repository separation itself does not require a firmware update.
