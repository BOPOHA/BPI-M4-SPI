# Source provenance and licenses

Extracted from [BPI-M4-fc at ab5375ceb78cdb83a8fc3d87257f866a81a5d35d](https://github.com/BOPOHA/BPI-M4-fc/blob/ab5375ceb78cdb83a8fc3d87257f866a81a5d35d).
Imported copyright and GPL notices remain in source files; see [LICENSE.md](../LICENSE.md).

## U-Boot adaptations

`src/u-boot/sd.c` retains the required SD PLL, clock and pad sequence from
`rtk_sdmmc_init()` in the same GPL BSP's
`u-boot-rtk/drivers/mmc/rtksdmmc_rtd1395.c`.
Reference SHA-256:
`1f2092e562440092e69198c4079b272346fa8b9013002e96cc0a61d683843006`.

`src/u-boot/cpus.c` adapts the secondary-core release sequence from
`arch/arm/cpu/armv8/rtd1395/cpu.c` in that BSP. Copyright Tom Ting (2015) and
GPL-2.0-only remain in the file. Reference SHA-256:
`5ed1fb35e666905518ad2e6dfe00ce540f56a86929f4c2bfa2c68fc9d077de8a`.

`patches/u-boot/0002-use-32-bit-secondary-core-mailbox.patch` adapts the upstream ARMV8 holding pen to the
RTD1395 32-bit mailbox using the BSP's `arch/arm/cpu/armv8/start.S`.
Reference SHA-256:
`7bdb4c53dec4320247854fc28e1c000e965874b0e3ccd6bb7dcb0275c0eb31d3`.

These references document attribution; builds use the prepared upstream sources
and retained files. The standalone SPI build does not need a separate BSP checkout.

`src/spi/sd-init.c` adapts cold SD initialization from the same RTD1395 driver;
`src/spi/lowlevel.S` adapts ACTLR/GIC entry setup from the same Realtek `start.S`.
Their Realtek attribution and GPL-2.0-only notices are retained. The SPI target uses the retained `sd.c`, `cpus.c` and mailbox patch.

`src/spi/spi-tools.c` implements the pinned packaging format using current
OpenSSL APIs. The mode-97 key derivation was reconstructed from the BSP's native
`obfuse_h` reference and verified against it on the host. The SPEC checks those
pinned AES vectors natively in COPR. `spi-layout.c` follows
the RTD1395 `bindAllBins.c` layout and is compared with the rebuilt reference.
Vendor Perl RSA formatting and native-host reference generators are confined to
build comparisons, not shipped as runtime helpers. The SPEC pins input
identities and DDR records and compares the full region with the rebuilt
vendor binder.

The SPI RPM additionally contains the pinned vendor ARM/MIPS ROM and encrypted
FSBL blobs. The BSP does not establish their separate redistribution terms;
`LicenseRef-Realtek-Firmware` records that unresolved part of this local research
package. Do not infer public firmware distribution rights from a successful build.


Official U-Boot and vendor BSP inputs and archive hashes are pinned in packaging/bpi-m4-spi.spec.
Archives and private chip dumps are not tracked.

`src/spi/ram-crc32.S` and `ram-handoff.S` are imported unchanged from the frozen
BPI-M4-fc revision cited above (`src/diagnostics/spi-ram-{crc32,handoff}.S`).
They retain GPL-2.0-or-later notices. The handoff size is filled from the
actual original loader captured during preparation, not an SDK build.
The vendor loader/captured factory data stays in the user's private stage.

Linux capture/program operations delegate to the board's native distribution
`mtd-utils`: `mtd_debug` for readback and `flashcp -p` for differing-block
programming. The repository no longer ships a custom MTD C flasher. The
original kernel's `rtk_sfc.c` mapping must still be checked before hardware
tests: it can register a whole chip or cmdline-selected partitions. The build's
header key is derived from the pinned BSP's existing mode-97 inputs; it is a
format-decoding input, not a board OTP key or secure boot authentication.

`cmd/bpi-m4-spi-image/main.go` prepares only regular files using Go's standard
AES, SHA256 and CRC32 implementations. The independent `bpi-m4-spi-tools` RPM
builds it with `CGO_ENABLED=0`, following the portable Go build pattern in
[hamsterd](https://github.com/BOPOHA/hamsterd). It has no OpenSSL or glibc runtime
dependency and includes the Go standard library's BSD-3-Clause notice.
OpenSSL remains a native firmware build dependency for vendor packing and
reference checks; neither RPM ships OpenSSL libraries or a relink object.
