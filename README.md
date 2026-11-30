# BPI-M4-SPI

SPI boot firmware for the original Banana Pi BPI-M4 (Realtek RTD1395).
One RPM contains both **1 GiB and 2 GiB** variants and a board command for
private NOR preparation and explicit manual updates. First installation on
Ubuntu/Armbian uses a directly downloaded/unpacked RPM and its static aarch64
helper; Fedora updates can use DNF. Installation only places
files on disk. See [installation, rollback and qualification](docs/SPI-INSTALL.md).

## Build with COPR

The user needs an already configured `copr-cli`, Git and Make. From this
repository, on the current `main` branch:

```sh
make configure
make build
```

`make configure` registers this Git repository as the `bpi-m4-spi` SCM package
in [vorona/bpi-m4](https://copr.fedorainfracloud.org/coprs/vorona/bpi-m4/).
`make build` starts its native `fedora-45-aarch64` build from committed Git.
Push verified changes before building; uncommitted files are not build inputs.
There are no local firmware builds or GitHub artifact bundles.

[The SPEC](packaging/bpi-m4-spi.spec) defines upstream revisions, source archive
SHA256s, patches, both RAM configurations, packing, reference comparisons and
RPM contents. [.copr/Makefile](.copr/Makefile) only creates the source RPM in
COPR's isolated source worker. Source integrity uses `sha256sum`; RPM/stage
integrity uses `rpm -V` and `sha256sum`, with no project Python checksum tool.
The SPEC downloads the immutable official BSP archive but extracts only its
flash-writer references and retained early firmware. Both builds use native
GCC and current OpenSSL; no SDK toolchain or x86 vendor executable is run.

The normal boot banner includes:

```text
U-Boot 2027.01-rc3 (...) BOPOHA/BPI-M4-SPI <12-character revision> (COPR vorona/bpi-m4)
```

The same identities and RAM selection are installed in
`/usr/lib/bpi-m4/spi/{1,2}GB/build-info`.

## Checks and current status

`make test` runs board clock/SD/boot regressions and native image/Bash updater
fault tests. The user installs test dependencies manually: GCC, Python 3,
OpenSSL development headers, OpenSSL CLI and coreutils. Python is used for
tests and upstream U-Boot builds; it is not required by the installed updater.
COPR runs these tests and the SPEC's ELF, mailbox, DDR/FSBL and packaging checks
for both firmware variants.

Local refactor regressions: **17 passed**. Source RPM preparation passed;
local synthetic packing checks match the vendor header/full-region reference
for both RAM variants. Native firmware and full reference checks run in
[COPR builds](https://copr.fedorainfracloud.org/coprs/vorona/bpi-m4/builds/);
use a successful build and inspect its logs before installation.
Current Linux r14 read-only NOR qualification passed; this refactored RPM has
not been flashed. Erase/write, failure recovery, installation/rollback cold
boots and the new banner on UART remain pending. See the installation guide
for the exact hardware evidence and acceptance sequence.

SD boot behavior, Server/Media handoff, four-core entry and RAM fixups are
preserved. CPU0 enters at `0x100000`; FSBL secondary entry is `0x30000`,
using the verified waiting loop and 32-bit mailbox at `0x98007f30`. The matching
kernel entry shim handles EL3-to-EL2 startup. Server requires idle ACPU/RPC;
Media validates reservations and publishes `bananapi,spi-media-handoff = "v1"`.
SPI loads generic SD extlinux bundles with PARTUUID/CID bounds, so kernel
updates do not require a SPI rebuild. SD writes and persistent U-Boot
environment writes remain disabled. Physical power cycling is the supported
mode switch.

SPI-side eMMC boot is a separate future feature; Linux eMMC RW
support does not implement a U-Boot eMMC reader. That reader must use the
separate controller at `0x98012000`, retain SD recovery, pass storage-specific
CID/root arguments and preserve the existing kernel entry/Media contracts.

Source attribution and retained firmware terms are in
[PROVENANCE.md](docs/PROVENANCE.md) and [LICENSE.md](LICENSE.md).
