# BPI-M4-SPI

SPI boot firmware for the original Banana Pi BPI-M4 (Realtek RTD1395).
The `bpi-m4-spi` RPM contains both **1 GiB and 2 GiB** RAM variants.
The separately released updater lives in
[BPI-M4-SPI-tools](https://github.com/BOPOHA/BPI-M4-SPI-tools), with its own
Go code, tests, SPEC, Makefile and COPR build. Installing either RPM only
places files on disk; the user performs privileged/physical operations manually.
See [installation and qualification](docs/SPI-INSTALL.md).

Tools 2.0 delivers one static `bpi-m4-spi` executable with native Linux MTD
access, original-loader restoration and hash-verified original references.
It uses the existing firmware file contract; this tools refactor does not
require a firmware rebuild. Existing 1.x stages remain readable. The new Go
MTD backend requires its own manual hardware qualification.

`make clean` removes generated `cache/`, `work/`, `out/` and Python bytecode
caches in `tests/`. Personal configuration and local settings are preserved.

## Build with COPR

The user needs Git, Make and an already configured `copr-cli`:

```sh
make configure
make build
make test
```

`make configure` registers only this repository's `bpi-m4-spi` SCM package in
[vorona/bpi-m4](https://copr.fedorainfracloud.org/coprs/vorona/bpi-m4/).
`make build` starts the native `fedora-45-aarch64` firmware build from committed
Git; push changes before building. The tools repository configures/builds its
own package. Boot firmware builds run only in COPR. The registered source is
Git `main`, using `make_srpm`; `make build` only submits the remote job. COPR
creates the SRPM in its source worker, then builds/tests in native
`fedora-45-aarch64`. Do not run `.copr/Makefile` locally or build/upload a local
SRPM for this workflow.

[The SPEC](packaging/bpi-m4-spi.spec) defines upstream revisions, source archive
SHA256s, patches, both RAM configurations, packing, reference comparisons and
firmware files. [.copr/Makefile](.copr/Makefile) creates the source RPM in COPR's
isolated source worker. Source integrity uses standard `sha256sum`.
Only the pinned BSP flash-writer references and early firmware are extracted.
Native GCC and OpenSSL rebuild packing tools/reference checks; no SDK toolchain
or x86 vendor executable is run. This repository requires no Go toolchain.

The normal boot banner identifies this firmware repository and source revision:

```text
U-Boot 2027.01-rc3 (...) BOPOHA/BPI-M4-SPI <12-character revision> (COPR vorona/bpi-m4)
```

## Firmware files

The firmware/tools interface remains compatible with the previously tested RPMs.
The firmware RPM provides `/usr/lib/bpi-m4/spi`:

| File | Contract |
| --- | --- |
| `{1,2}GB/boot.bin` | Raw RTD1395 boot region, at most 2 MiB; never program it directly as a whole-chip image or execute it with `go`. |
| `{1,2}GB/header-key.bin` | 16-byte AES format-decoding key for the existing encrypted 96-byte header; not a board OTP key. |
| `{1,2}GB/uboot.config` | The built RAM variant's exact U-Boot configuration. |
| `{1,2}GB/build-info` | `repository`, `revision`, `copr`, upstream `uboot`/`bsp` commits and `ram_gib`. |
| `{1,2}GB/layout.json` | Component names, byte offsets, sizes and SHA256s; retains a conservative hardware-validation marker until the full qualification matrix passes. |
| `{1,2}GB/SHA256SUMS` | Standard checksums relative to each variant directory. |
| `SPICRC.BIN` | 88-byte AArch64 RAM CRC helper for manual UART recovery. |
| `handoff-template.bin` | 76-byte RAM handoff template; the tools fill the actual captured vendor writer's length. |
| `SHA256SUMS` | Standard firmware checksums relative to the installed or unpacked RPM root. |

The header starts at `0x30800`: 64 AES-ECB-decoded bytes plus their SHA256.
Three little-endian lengths describe DDR, U-Boot and FSBL, with the vendor's
520-byte trailer convention. Reserved header fields must be zero.
The updater requires matching complete 16 MiB captures and exact DDR/FSBL
records, then overlays only the candidate header/payload. It preserves bytes
below `0x30800`, bytes after the candidate, and factory data from `0x200000`.
Erase spans come from the actual changed bytes and measured erase geometry.

Firmware and tools have separate repository/revision identities and release
schedules. Compatible image/stage formats permit independent tools upgrades;
repository separation itself does not require NOR flashing. The tools guide
owns preparation, programming, rollback and recovery commands.

## Checks and current status

`make test` runs four board clock/SD/boot regressions; local test dependencies
are GCC and Python 3. COPR additionally checks both firmware variants' ELF,
entry/mailbox/configuration, DDR/FSBL preservation and vendor binder, plus
12 SHA, 8 AES and 3 RSA references. Python/OpenSSL used for builds are not
runtime dependencies of the separately packaged static Go updater.

[Native firmware build 11408134](https://copr.fedorainfracloud.org/coprs/build/11408134)
passed both RAM variants and all required checks. On 2026-11-30 the user
prepared this firmware with tools build 11408141, using two matching complete
NOR captures, then manually updated the 2 GiB development board through Linux
MTD. The updater rewrote 72 differing 4 KiB blocks and verified the complete
16 MiB target byte for byte. SD root, RW eMMC, four CPUs, Ethernet/SSH and
restricted MTD permissions remained intact before reboot. Exact artifact hashes
and the hardware record are in the
[tools qualification guide](https://github.com/BOPOHA/BPI-M4-SPI-tools/blob/main/docs/SPI-INSTALL.md#qualification-record).
The subsequent UART-observed power cycle booted Media r14 with the expected
repository/revision banner and 2 GiB DRAM. Two complete post-boot NOR captures
matched the target; SD/eMMC RW, eMMC persistence, four CPUs and Ethernet/SSH
passed again. Server cold boot with this loader, Ubuntu/Armbian 5.9, 1 GiB
hardware, physical fault handling, original restoration and recovery remain
unqualified. HDMI/audio playback was not retested. One successful update and
Media cold boot do not complete the hardware qualification matrix.

SD boot behavior, Server/Media handoff, four-core entry and RAM fixups are
preserved. CPU0 enters at `0x100000`; FSBL secondary entry is `0x30000`,
using the verified waiting loop and 32-bit mailbox at `0x98007f30`. The matching
kernel entry shim handles EL3-to-EL2 startup. Server requires idle ACPU/RPC;
Media validates reservations and publishes `bananapi,spi-media-handoff = "v1"`.
SPI loads generic SD extlinux bundles with PARTUUID/CID bounds, so kernel
updates do not require a SPI rebuild. The COPR repository's
[`bpi-m4-bootctl`](https://github.com/BOPOHA/BPI-M4-COPR/blob/main/scripts/bpi-m4-bootctl)
owns the generated extlinux entries and Server/Media arguments. SD writes and persistent U-Boot
environment writes remain disabled. Physical power cycling is the supported
mode switch.

SPI-side eMMC boot is a separate future feature; Linux eMMC RW
support does not implement a U-Boot eMMC reader. That reader must use the
separate controller at `0x98012000`, retain SD recovery, pass storage-specific
CID/root arguments and preserve the existing kernel entry/Media contracts.

Source attribution and retained firmware terms are in
[PROVENANCE.md](docs/PROVENANCE.md) and [LICENSE.md](LICENSE.md). The RPM includes
U-Boot library licenses/copyrights; separate redistribution permission for the
vendor ROM/FSBL blobs remains unresolved.
