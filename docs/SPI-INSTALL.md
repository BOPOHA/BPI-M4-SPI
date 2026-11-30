# SPI installation and rollback

The canonical guide is maintained with the separately released updater:
[BPI-M4-SPI-tools: SPI-INSTALL.md](https://github.com/BOPOHA/BPI-M4-SPI-tools/blob/main/docs/SPI-INSTALL.md).
It covers first installation on Ubuntu/Armbian with the static Go executable
and extracted firmware files, Fedora RPM installation, manual programming,
original-loader restoration, reference-based backup skipping, rollback and
UART recovery. Historical hardware qualification is recorded separately from
the new Go MTD backend tests.

This repository builds only the `bpi-m4-spi` firmware RPM, containing both
1 GiB and 2 GiB variants. The tools RPM comes from
[BPI-M4-SPI-tools](https://github.com/BOPOHA/BPI-M4-SPI-tools).
Both install files without programming storage or rebooting the board.

[Firmware files and format](../README.md#firmware-files) define the shared
interface. Existing private stages and UART recovery backups remain valid;
repository separation itself does not require a firmware update.
