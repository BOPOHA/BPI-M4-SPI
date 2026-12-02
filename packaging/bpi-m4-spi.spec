%global debug_package %{nil}
%global _build_id_links none
# Use gzip payloads for Ubuntu and Armbian extraction with libarchive.
%global _binary_payload w9.gzdio
%global _buildshell /bin/bash
%global uboot_commit ee1b3477e3af6af1ae9b8f98bc84d2cc6f32a3a6
%global uboot_sha256 a5705470b19c9117234f4148d1b71f163e745c1f62753cbc0fa7a573fc5aede3
%global build_repo BOPOHA/BPI-M4-SPI
%global copr_project vorona/bpi-m4

Name: bpi-m4-spi
Version: 2027.01~rc3
Source99: source-revision
%global source_revision %(cat %{SOURCE99} 2>/dev/null || printf unknown)
Release: 15.git%{source_revision}%{?dist}
Summary: BOPOHA BPI-M4 SPI boot firmware for both RAM sizes
License: GPL-2.0-only AND GPL-2.0-or-later AND LGPL-2.1-only AND LGPL-2.1-or-later AND BSD-2-Clause AND BSD-3-Clause AND Zlib AND LZMA-SDK-9.22 AND (GPL-2.0-or-later WITH eCos-exception-2.0)
URL: https://github.com/%{build_repo}
Source0: https://codeload.github.com/u-boot/u-boot/tar.gz/%{uboot_commit}#/u-boot-%{uboot_commit}.tar.gz
Source2: bpi-m4-spi-port.tar.gz
Patch0: 0001-register-bpi-m4-board.patch
Patch1: 0002-use-32-bit-secondary-core-mailbox.patch
ExclusiveArch: aarch64
BuildRequires: gcc
BuildRequires: binutils
BuildRequires: make
BuildRequires: bison
BuildRequires: flex
BuildRequires: python3
BuildRequires: python3-setuptools
BuildRequires: openssl-devel
BuildRequires: patch
BuildRequires: dtc
BuildRequires: file
BuildRequires: coreutils
BuildRequires: bash
BuildRequires: bpi-m4-spi-devel >= 1
Requires: bpi-m4-spi-tools >= 2.1
%description
Native aarch64 build of U-Boot for the original RTD1395 BPI-M4. The updater
retains early boot components read from the board. One RPM includes both
1 GiB and 2 GiB RAM variants. It boots versioned SD extlinux bundles for Server and Media.
Use bpi-m4-spi-tools for private preparation and explicit manual updates.
RPM installation never programs storage or reboots.

%prep
set -euo pipefail
[[ %{source_revision} =~ ^[0-9a-f]{12}$ ]]
printf '%%s  %%s\n' %{uboot_sha256} %{SOURCE0} | sha256sum --check --strict
%setup -q -n u-boot-%{uboot_commit} -a 2
%autopatch -p1
# Retain actual component copyrights, not just generic license templates.
# Copy leading comments before the first preprocessor directive.
: >U-Boot-NOTICES
for file in cmd/elf.c lib/elf.c lib/sha1.c lib/hashtable.c lib/lz4.c lib/lz4_wrapper.c \
    lib/crc32.c include/u-boot/zlib.h common/xyzModem.c lib/crc16-ccitt.c \
    lib/lzma/LzmaDec.c lib/lzma/LzmaDec.h lib/lzma/7zTypes.h; do
    printf '\n--- %%s ---\n' "$file" >>U-Boot-NOTICES
    sed -n '1,/^[[:space:]]*#/{ /^[[:space:]]*#/!p; }' "$file" >>U-Boot-NOTICES
done
for file in Kconfig Makefile board.c spi-boot.c lowlevel.S sd-init.c secondary.S; do
    install -Dpm0644 "bpi-m4-spi/src/spi/$file" "board/bananapi/bpi-m4/$file"
done
for file in sd.c cpus.c; do
    install -Dpm0644 "bpi-m4-spi/src/u-boot/$file" "board/bananapi/bpi-m4/$file"
done
install -Dpm0644 bpi-m4-spi/src/spi/bpi-m4.h include/configs/bpi-m4.h
install -Dpm0644 bpi-m4-spi/src/spi/board.dts arch/arm/dts/bpi-m4.dts
install -Dpm0644 bpi-m4-spi/src/spi/defconfig configs/bpi_m4_spi_defconfig
export SOURCE_DATE_EPOCH=$(stat -c %%Y bpi-m4-spi/packaging/bpi-m4-spi.spec)

%build
set -euo pipefail
unset CFLAGS CXXFLAGS CPPFLAGS LDFLAGS
export SOURCE_DATE_EPOCH=$(stat -c %%Y bpi-m4-spi/packaging/bpi-m4-spi.spec)
export KBUILD_BUILD_USER=user KBUILD_BUILD_HOST=copr
export LC_ALL=C
base=$PWD
gcc --version
devel=$(rpm -q bpi-m4-spi-devel)
for ram in 1 2; do
    out="$base/build-$ram"
    make O="$out" ARCH=arm CROSS_COMPILE= bpi_m4_spi_defconfig
    size=0x80000000
    [[ $ram != 1 ]] || size=0x40000000
    scripts/config --file "$out/.config" --set-val BPI_M4_RAM_SIZE "$size" \
        --set-str IDENT_STRING ' %{build_repo} %{source_revision} (COPR %{copr_project})'
    make O="$out" ARCH=arm CROSS_COMPILE= olddefconfig
    %make_build O="$out" ARCH=arm CROSS_COMPILE= u-boot.bin
    dest="$base/firmware/${ram}GB"
    mkdir -p "$dest"
    /usr/libexec/bpi-m4-spi-devel/loader-pack "$out/u-boot.bin" "$dest/uboot.bin"
    /usr/libexec/bpi-m4-spi-devel/spi-metadata "$ram" "$dest/uboot.bin" "$dest"
    install -pm0644 "$out/.config" "$dest/uboot.config"
    printf 'repository=%%s\nrevision=%%s\ncopr=%%s\nuboot=%%s\nram_gib=%%s\nspi_devel=%%s\n' \
        %{build_repo} %{source_revision} %{copr_project} %{uboot_commit} "$ram" "$devel" >"$dest/build-info"
done
as bpi-m4-spi/src/spi/ram-crc32.S -o ram-crc32.o
objcopy -O binary -j .text ram-crc32.o firmware/SPICRC.BIN
as --defsym payload_size=0 bpi-m4-spi/src/spi/ram-handoff.S -o ram-handoff.o
objcopy -O binary -j .text ram-handoff.o firmware/handoff-template.bin

%install
set -euo pipefail
for ram in 1 2; do
    dest="%{buildroot}%{_prefix}/lib/bpi-m4/spi/${ram}GB"
    mkdir -p "$dest"
    install -pm0644 firmware/${ram}GB/{uboot.bin,header-key.bin,uboot.config,build-info,compatibility.json} "$dest/"
done
install -pm0644 firmware/{SPICRC.BIN,handoff-template.bin} "%{buildroot}%{_prefix}/lib/bpi-m4/spi/"

%check
set -euo pipefail
export LC_ALL=C PYTHONDONTWRITEBYTECODE=1
(cd bpi-m4-spi; make test)
test "$(stat -c %%s firmware/SPICRC.BIN)" = 88
test "$(stat -c %%s firmware/handoff-template.bin)" = 76
for ram in 1 2; do
    out="build-$ram"
    readelf -h "$out/u-boot" | grep -Eq 'Machine:.*AArch64'
    readelf -h "$out/u-boot" | grep -Eq 'Entry point address:.*0x100000'
    test "$(stat -c %%s "$out/u-boot.bin")" -le "$((0xc0000))"
    grep -aFq 'U-Boot 2027.01-rc3' "$out/u-boot.bin"
    grep -aFq '%{build_repo} %{source_revision} (COPR %{copr_project})' "$out/u-boot.bin"
    grep -aFq 'BPI_M4_SPI_BOOT' "$out/u-boot.bin"
    for option in BPI_M4_SPI CMD_SYSBOOT FS_EXT4 EFI_PARTITION ENV_IS_NOWHERE OF_BOARD_SETUP GICV2; do
        grep -Fx "CONFIG_$option=y" "$out/.config"
    done
    ! grep -Fx 'CONFIG_MMC_WRITE=y' "$out/.config"
    pen_start=$(nm "$out/u-boot" | awk '$3 == "bpi_m4_secondary_pen" {print $1}')
    pen_end=$(nm "$out/u-boot" | awk '$3 == "bpi_m4_secondary_pen_end" {print $1}')
    test -n "$pen_start" && test -n "$pen_end"
    test "$((0x$pen_end - 0x$pen_start))" -gt 0
    test "$((0x$pen_end - 0x$pen_start))" -le "$((0x1000))"
    readelf -r "$out/board/bananapi/bpi-m4/secondary.o" >"$out/secondary-relocations.log"
    ! grep -Fq "'.rela.text'" "$out/secondary-relocations.log"
    objdump -d --disassemble=bpi_m4_secondary_pen "$out/u-boot" >"$out/secondary-disassembly.log"
    grep -Eq 'ldr[[:space:]]+w0,[[:space:]]*\[x16\]' "$out/secondary-disassembly.log"
    test "$(stat -c %%s firmware/${ram}GB/uboot.bin)" -le "$((0xc0000))"
    (cd "%{buildroot}%{_prefix}/lib/bpi-m4/spi/${ram}GB"; sha256sum uboot.bin header-key.bin uboot.config build-info compatibility.json >SHA256SUMS)
done
SPI_FIRMWARE_ROOT="%{buildroot}%{_prefix}/lib/bpi-m4/spi" \
    python3 -m unittest discover -s bpi-m4-spi/tests -p test_package.py -v
(cd "%{buildroot}"; sha256sum ./usr/lib/bpi-m4/spi/{SPICRC.BIN,handoff-template.bin} \
    ./usr/lib/bpi-m4/spi/{1,2}GB/{uboot.bin,header-key.bin,uboot.config,build-info,compatibility.json} \
    >usr/lib/bpi-m4/spi/SHA256SUMS)
printf 'PASS: both RAM variants; ELF/mailbox/boot contract; loader and compatibility metadata.\n'

%files
%license bpi-m4-spi/LICENSE.md U-Boot-NOTICES
%license Licenses/README Licenses/Exceptions Licenses/gpl-2.0.txt Licenses/lgpl-2.1.txt
%license Licenses/bsd-2-clause.txt Licenses/bsd-3-clause.txt Licenses/eCos-2.0.txt
%doc bpi-m4-spi/README.md bpi-m4-spi/docs
%{_prefix}/lib/bpi-m4/spi

%changelog
* Wed Dec 02 2026 Anatolii Vorona <vorona.tolik@gmail.com> - 2027.01~rc3-15
- Document the SPI image format and align tools guidance to 2.2.
- Run the clock and SD handoff tests in make test.

* Tue Dec 01 2026 Anatolii Vorona <vorona.tolik@gmail.com> - 2027.01~rc3-14
- Link to the download instructions in the SPI tools README.

* Tue Dec 01 2026 Anatolii Vorona <vorona.tolik@gmail.com> - 2027.01~rc3-13
- Explain build inputs, retained board data, and selective NOR programming.
- Remove the SPI demo directory.

* Tue Dec 01 2026 Anatolii Vorona <vorona.tolik@gmail.com> - 2027.01~rc3-12
- Include verified loader-only package download instructions in the SVG demo.

* Tue Dec 01 2026 Anatolii Vorona <vorona.tolik@gmail.com> - 2027.01~rc3-11
- Use the SPI development package to deliver only our loader and compatibility data.
- Retain early boot components from the board.

* Mon Nov 30 2026 Anatolii Vorona <vorona.tolik@gmail.com> - 2027.01~rc3-9
- Include SPI installation, vendor restoration, Armbian, and UART recovery guides.
- Include instruction transcripts and SVG animations.
