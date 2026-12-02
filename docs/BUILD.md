# Build SPI packages

Build these packages from Git `main` in COPR `vorona/bpi-m4`.
Use the native `fedora-45-aarch64` chroot.

| Package | Input and output |
| --- | --- |
| `bpi-m4-spi-devel` | Native loader packing tool, metadata writer, and compatibility hashes. |
| `bpi-m4-spi` | Compiled U-Boot loader for each RAM size and compatibility metadata. |
| `bpi-m4-spi-tools` | One static Go updater from the tools repository. |

The firmware SPEC has `BuildRequires: bpi-m4-spi-devel >= 1`.
It compiles upstream U-Boot and checked-in board source.
The development package builds our packing tool and supplies compatibility data.
Neither build downloads or packages original BPI-SINOVOIP boot binaries.
Board users install only the firmware and tools packages.
Use tools version 2.2 or later with the loader-only firmware format.
Versions 2.1 and earlier must not be used for original-loader restoration.

## Submit builds

Commit and push the SPI changes first. From this repository, run:

```sh
make configure PACKAGE=bpi-m4-spi-devel
make configure
make build PACKAGE=bpi-m4-spi-devel
```

Wait for the development build to pass and for COPR to publish its RPM.
Then build the firmware:

```sh
make build
```

Build `bpi-m4-spi-tools` from its repository with `make configure` and
`make build`. Install the firmware and tools update in one transaction.
Each SPEC selects compatible runtime package versions.

COPR uses the selected `packaging/PACKAGE.spec` with method `make_srpm`.
Its source worker runs `.copr/Makefile` and creates the SRPM internally.
Do not run that Makefile on the host or upload a local SRPM.
The firmware SRPM contains the pinned upstream U-Boot archive and our source.
It does not contain the BPI-SINOVOIP BSP archive.

## Maintain compatibility data

`data/spi-compatibility.json` records hashes of supported board DDR and FSBL
data. It also records the public header-format key.
It contains no board capture or factory data.
The updater compares these records with data read from the board.
See [how the SPI update works](https://github.com/BOPOHA/BPI-M4-SPI/blob/main/docs/SPI-UPDATE.md)
for retained board data and programming behavior.
Do not remove these checks to support an unknown board variant.

Rebuild the development package when its tools or compatibility data change.
Then rebuild the firmware. The firmware `build-info` records the development
RPM version used for its build.

COPR checks loader padding and SHA256 at block boundaries.
Firmware checks cover both RAM variants, ELF entry, CPU mailbox, SD boot
contract, loader hashes, and installed package files.
The tools package checks image preparation, protected data, MTD failures,
and rollback. Run compilation checks in COPR or GitHub Actions.
Increment the SPEC release for package changes.
Check that `dnf download` selects the latest published RPMs after a build.
Keep fixed revisions and hashes for vendor recovery inputs.
