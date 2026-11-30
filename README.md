# BPI-M4-SPI

SPI boot firmware for the original Banana Pi BPI-M4 (Realtek RTD1395).
The `bpi-m4-spi` firmware RPM contains both **1 GiB and 2 GiB** variants.
The independent `bpi-m4-spi-tools` RPM supplies a static Go image preparation
program and one Bash command for private captures and explicit manual updates.
First installation on Ubuntu/Armbian downloads and unpacks both RPMs;
Fedora updates can use DNF. Installation only places files on disk.
See [installation, rollback and qualification](docs/SPI-INSTALL.md).

## Build with COPR

The user needs an already configured `copr-cli`, Git and Make. From this
repository, on the current `main` branch:

```sh
make configure
make build
# Rebuild only the userspace tools, without U-Boot or BSP sources:
make build PACKAGE=bpi-m4-spi-tools
```

`make configure` registers both SCM packages in
[vorona/bpi-m4](https://copr.fedorainfracloud.org/coprs/vorona/bpi-m4/).
`make build` starts independent native `fedora-45-aarch64` builds from committed
Git. Select either package with `PACKAGE=bpi-m4-spi` or
`PACKAGE=bpi-m4-spi-tools`. Push verified changes before building;
uncommitted files are not build inputs. Boot firmware builds run only in COPR.

[The firmware SPEC](packaging/bpi-m4-spi.spec) defines upstream revisions,
source archive SHA256s, patches, both RAM configurations, packing, reference
comparisons and firmware files. [The tools SPEC](packaging/bpi-m4-spi-tools.spec)
builds only the Go program and packages the Bash command; it downloads no BSP
or U-Boot sources. [.copr/Makefile](.copr/Makefile) creates source RPMs in COPR's
isolated source worker. Integrity uses standard `sha256sum` and `rpm -V`,
with no project Python checksum tool.

Firmware uses native GCC and OpenSSL for vendor packing/reference checks.
The tools follow [hamsterd](https://github.com/BOPOHA/hamsterd)'s Go module,
`cmd/` and `CGO_ENABLED=0` portable build pattern. Only the Go standard library
is linked; no OpenSSL, glibc, downloaded modules or relink files are needed at
runtime. `make tools` builds this Linux userspace program locally; `make vet`
checks it. The Bash command delegates device reads/programming to native
`mtd-utils`; the Go program only opens regular files.

The normal boot banner includes:

```text
U-Boot 2027.01-rc3 (...) BOPOHA/BPI-M4-SPI <12-character revision> (COPR vorona/bpi-m4)
```

The same identities and RAM selection are installed in
`/usr/lib/bpi-m4/spi/{1,2}GB/build-info`.

## Checks and current status

`make test` runs board clock/SD/boot regressions and native image/Bash updater
fault tests. The user installs test dependencies manually: GCC, Python 3,
Go >= 1.26, OpenSSL CLI and coreutils. Python is used for
tests and upstream U-Boot builds; it is not required by the installed updater.
The tools build runs the 13 image/update regressions and Go vet; the firmware
build runs the four board regressions plus ELF, mailbox, DDR/FSBL and packing
checks for both variants.

Local refactor checks passed **17 regressions and Go vet**. Native COPR builds
passed: [firmware 11408014](https://copr.fedorainfracloud.org/coprs/build/11408014)
(both RAM variants, four board regressions and all vendor references) and
[tools 11408029](https://copr.fedorainfracloud.org/coprs/build/11408029)
(13 regressions, Go vet and static AArch64 checks). Downloaded RPMs and unpacked
manifests verified; exact artifact URLs/hashes are in the installation guide.

The packaged Go program also passed board tests on synthetic regular files
using both actual firmware variants, including DDR mismatch rejection.
Physical Linux r14 NOR read qualification and installed-package preparation
passed: two complete matching reads, validated DDR/FSBL and a private target
with the measured erase span. RPM verification was clean; SD root and RW eMMC
mount were preserved. These RPMs have not been flashed. Ubuntu/Armbian 5.9 execution, erase/write, restoration,
cold boots and the new banner on UART remain pending. See the guide's hardware
evidence and acceptance sequence.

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
