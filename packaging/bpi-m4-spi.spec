%global debug_package %{nil}
%global _build_id_links none
# Older Ubuntu/Armbian libarchive can unpack gzip RPM payloads.
%global _binary_payload w9.gzdio
%global _buildshell /bin/bash
%global uboot_commit ee1b3477e3af6af1ae9b8f98bc84d2cc6f32a3a6
%global bsp_commit 25f5b88ec4ba34029f964693dc34028b26e6c67c
%global uboot_sha256 a5705470b19c9117234f4148d1b71f163e745c1f62753cbc0fa7a573fc5aede3
%global bsp_sha256 82aec0a24d3839282906e548f49c05c9ad8ab61b53511484c412726aa9aa422b
%global build_repo BOPOHA/BPI-M4-SPI
%global copr_project vorona/bpi-m4

Name: bpi-m4-spi
Version: 2027.01~rc3
Source99: source-revision
%global source_revision %(cat %{SOURCE99} 2>/dev/null || printf unknown)
Release: 3.git%{source_revision}%{?dist}
Summary: Original Banana Pi M4 SPI boot firmware and explicit MTD updater
License: GPL-2.0-only AND GPL-2.0-or-later AND LGPL-2.1-or-later AND Apache-2.0 AND LicenseRef-Realtek-Firmware
URL: https://github.com/%{build_repo}
Source0: https://codeload.github.com/u-boot/u-boot/tar.gz/%{uboot_commit}#/u-boot-%{uboot_commit}.tar.gz
Source1: https://codeload.github.com/BPI-SINOVOIP/BPI-M4-bsp/tar.gz/%{bsp_commit}#/bpi-m4-bsp-%{bsp_commit}.tar.gz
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
BuildRequires: openssl-static
BuildRequires: glibc-static
BuildRequires: openssl
BuildRequires: perl
BuildRequires: perl(Math::BigInt)
BuildRequires: perl(bigint)
BuildRequires: patch
BuildRequires: dtc
BuildRequires: file
BuildRequires: coreutils
BuildRequires: diffutils
BuildRequires: bash
Requires: bash
Requires: coreutils
Requires: diffutils
Requires: grep
Requires: gawk
Requires: rpm
Requires: util-linux-core
Requires: mtd-utils

%description
Native aarch64 build of U-Boot for the original RTD1395 BPI-M4, retaining
pinned vendor DDR/FSBL firmware. One RPM includes both 1 GiB and 2 GiB RAM
variants. It boots versioned SD extlinux bundles for Server and Media.
The explicit board command prepares private complete NOR images and uses
native mtd-utils. RPM installation never programs storage or reboots.

%prep
set -euo pipefail
[[ %{source_revision} =~ ^[0-9a-f]{12}$ ]]
printf '%%s  %%s\n' %{uboot_sha256} %{SOURCE0} %{bsp_sha256} %{SOURCE1} | sha256sum --check --strict
%setup -q -n u-boot-%{uboot_commit} -a 2
# Only the reference tools and early firmware are needed, not the BSP kernel.
mkdir vendor
tar -xf %{SOURCE1} -C vendor --strip-components=4 --wildcards \
    'BPI-M4-bsp-%{bsp_commit}/u-boot-rtk/examples/flash_writer_vm/*'
%autopatch -p1
for file in Kconfig Makefile board.c spi-boot.c lowlevel.S sd-init.c secondary.S; do
    install -Dpm0644 "bpi-m4-spi/src/spi/$file" "board/bananapi/bpi-m4-fc/$file"
done
for file in sd.c cpus.c; do
    install -Dpm0644 "bpi-m4-spi/src/u-boot/$file" "board/bananapi/bpi-m4-fc/$file"
done
install -Dpm0644 bpi-m4-spi/src/spi/bpi-m4-fc.h include/configs/bpi-m4-fc.h
install -Dpm0644 bpi-m4-spi/src/spi/board.dts arch/arm/dts/bpi-m4-fc.dts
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
openssl version
for name in spi-tools spi-layout; do
    gcc %{build_cflags} -std=gnu11 -Wall -Wextra -Werror "bpi-m4-spi/src/spi/$name.c" \
        %{build_ldflags} -lcrypto -o "$name"
done
# Self-contained helper for first installation on older aarch64 Linux images.
# Keep a non-LTO object so users can relink with replacement libc/OpenSSL.
gcc %{build_cflags} -fno-lto -std=gnu11 -Wall -Wextra -Werror \
    -c bpi-m4-spi/src/spi/update-image.c -o update-image.o
gcc -static -no-pie update-image.o %{build_ldflags} -lcrypto -ldl -pthread -o update-image
mkdir library-licenses
cp /usr/share/licenses/openssl-libs/LICENSE.txt library-licenses/OpenSSL-LICENSE.txt
cp /usr/share/licenses/glibc/{LICENSES,COPYINGv2,COPYINGv3,COPYING.LESSERv2} library-licenses/
# Rebuild the portable BSP references. Never execute its x86 SDK binaries.
gcc -O2 -std=gnu11 vendor/tools/hw_setting_maker/generate_config.c -o generate-config
gcc -O2 -std=gnu89 -Wno-implicit-int -Wno-implicit-function-declaration -include string.h \
    vendor/tools/bindAllBins/bindAllBins.c -o bind-reference
gcc -O2 -std=gnu11 vendor/tools/do_sha256/{do_sha256,sha256}.c -o sha-reference
for ram in 1 2; do
    out="$base/build-$ram"
    make O="$out" ARCH=arm CROSS_COMPILE= bpi_m4_spi_defconfig
    size=0x80000000
    [[ $ram != 1 ]] || size=0x40000000
    scripts/config --file "$out/.config" --set-val BPI_M4_RAM_SIZE "$size" \
        --set-str IDENT_STRING ' %{build_repo} %{source_revision} (COPR %{copr_project})'
    make O="$out" ARCH=arm CROSS_COMPILE= olddefconfig
    %make_build O="$out" ARCH=arm CROSS_COMPILE= u-boot.bin
    mkdir -p "$base/firmware/${ram}GB/Bind"
    cd "$base/firmware/${ram}GB"
    "$base/generate-config" "$base/vendor/image/hw_setting/rtd1395/bananapi/0001/RTD1395_hwsetting_BOOT_${ram}DDR4_8Gb_s2133.config" hwsetting.raw >hwsetting.log
    "$base/spi-tools" pad hwsetting.raw Bind/hwsetting_padding.bin digest
    cat hwsetting.raw Bind/hwsetting_padding.bin >padded
    "$base/spi-tools" obfuscate "$base/vendor/image/aes_module_id.bin" \
        "$base/vendor/image/aes_sck_flash.bin" "$base/vendor/image/aes_vendor_id.bin" padded encrypted
    "$base/spi-tools" sign "$base/vendor/image/rsa_key_2048.pem" digest signature
    cat encrypted signature >Bind/hwsetting.bin
    "$base/spi-tools" pad "$out/u-boot.bin" Bind/uboot_padding.bin digest
    cat "$out/u-boot.bin" Bind/uboot_padding.bin digest >Bind/uboot.bin
    cp "$base/vendor/bootimage/rtd1395/0001/bootmon-new.bin" Bind/arm_romcode.bin
    cp "$base/vendor/bootimage/rtd1395/0001/mips-bootmon-new.bin" Bind/mips_romcode.bin
    cp "$base/vendor/bootimage/rtd1395/0001/fsbl-loader-spi-00.00-bootcode-addr-0x00100000.bin.enc" Bind/fsbl.bin
    "$base/spi-layout" header Bind/hwsetting.bin Bind/uboot.bin Bind/fsbl.bin header.reference
    "$base/bind-reference" fsbl secure header boot_enc >layout-reference.log
    cmp header.reference Bind/hwsetting_header.bin
    openssl dgst -sha256 -binary Bind/hwsetting_header.bin >header.digest
    cat Bind/hwsetting_header.bin header.digest >header.plain
    "$base/spi-tools" obfuscate "$base/vendor/image/aes_module_id.bin" \
        "$base/vendor/image/aes_sck_flash.bin" "$base/vendor/image/aes_vendor_id.bin" \
        header.plain Bind/hwsetting_header_enc.bin
    "$base/bind-reference" fsbl secure boot_enc >>layout-reference.log
    "$base/spi-layout" assemble Bind/arm_romcode.bin Bind/mips_romcode.bin Bind/hwsetting_header_enc.bin \
        Bind/hwsetting.bin Bind/uboot.bin Bind/fsbl.bin boot.bin layout.json
    cmp Bind/bind.bin boot.bin
    "$base/spi-tools" header-key "$base/vendor/image/aes_module_id.bin" \
        "$base/vendor/image/aes_sck_flash.bin" "$base/vendor/image/aes_vendor_id.bin" header-key.bin
    cp "$out/.config" uboot.config
    printf 'repository=%%s\nrevision=%%s\ncopr=%%s\nuboot=%%s\nbsp=%%s\nram_gib=%%s\n' \
        %{build_repo} %{source_revision} %{copr_project} %{uboot_commit} %{bsp_commit} "$ram" >build-info
    cd "$base"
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
    install -pm0644 firmware/${ram}GB/{boot.bin,header-key.bin,uboot.config,build-info,layout.json} "$dest/"
done
install -pm0644 firmware/{SPICRC.BIN,handoff-template.bin} "%{buildroot}%{_prefix}/lib/bpi-m4/spi/"
install -Dpm0644 update-image.o "%{buildroot}%{_prefix}/lib/bpi-m4/spi/relink/update-image.o"
printf 'Relink on aarch64 with replacement native libc/OpenSSL static libraries:\ngcc -static -no-pie update-image.o -lcrypto -ldl -pthread -o bpi-m4-spi-image\nThe helper source and build recipe are in the source RPM. Fedora library source RPMs match the package versions below.\n' >relink.txt
rpm -q glibc glibc-static openssl-libs openssl-static >>relink.txt
install -pm0644 relink.txt "%{buildroot}%{_prefix}/lib/bpi-m4/spi/relink/README.txt"
install -Dpm0755 update-image "%{buildroot}%{_libexecdir}/bpi-m4-spi-image"
install -Dpm0755 bpi-m4-spi/scripts/bpi-m4-spi "%{buildroot}%{_sbindir}/bpi-m4-spi"
install -dm0755 "%{buildroot}%{_localstatedir}/lib/bpi-m4-spi"

%check
set -euo pipefail
export LC_ALL=C PYTHONDONTWRITEBYTECODE=1
# No interpreter/shared library dependency; default AES/SHA provider is built in.
! readelf -l update-image | grep -q INTERP
! readelf -d update-image | grep -q NEEDED
readelf -n update-image >helper-abi.log
cat helper-abi.log
export SPI_IMAGE_TOOL="%{buildroot}%{_libexecdir}/bpi-m4-spi-image" OPENSSL_MODULES=/nonexistent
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
    ! grep -aFq 'BPI_M4_FC_BOOT' "$out/u-boot.bin"
    for option in BPI_M4_SPI CMD_SYSBOOT FS_EXT4 EFI_PARTITION ENV_IS_NOWHERE OF_BOARD_SETUP GICV2; do
        grep -Fx "CONFIG_$option=y" "$out/.config"
    done
    ! grep -Fx 'CONFIG_MMC_WRITE=y' "$out/.config"
    pen_start=$(nm "$out/u-boot" | awk '$3 == "bpi_m4_secondary_pen" {print $1}')
    pen_end=$(nm "$out/u-boot" | awk '$3 == "bpi_m4_secondary_pen_end" {print $1}')
    test -n "$pen_start" && test -n "$pen_end"
    test "$((0x$pen_end - 0x$pen_start))" -gt 0
    test "$((0x$pen_end - 0x$pen_start))" -le "$((0x1000))"
    readelf -r "$out/board/bananapi/bpi-m4-fc/secondary.o" >"$out/secondary-relocations.log"
    ! grep -Fq "'.rela.text'" "$out/secondary-relocations.log"
    objdump -d --disassemble=bpi_m4_secondary_pen "$out/u-boot" >"$out/secondary-disassembly.log"
    grep -Eq 'ldr[[:space:]]+w0,[[:space:]]*\[x16\]' "$out/secondary-disassembly.log"
    test "$(stat -c %%s firmware/${ram}GB/boot.bin)" -le "$((0x200000))"
    cmp vendor/bootimage/rtd1395/0001/fsbl-loader-spi-00.00-bootcode-addr-0x00100000.bin.enc firmware/${ram}GB/Bind/fsbl.bin
    (cd "%{buildroot}%{_prefix}/lib/bpi-m4/spi/${ram}GB"; sha256sum boot.bin header-key.bin uboot.config build-info layout.json >SHA256SUMS)
done
# DDR raw and encrypted/signed bytes were captured from the pinned x86 references.
sha256sum --check --strict <<'SHA'
b4be8dc31693663542610c7dbd289a0626bea3f433075246181671dfb6a8e98a  firmware/1GB/hwsetting.raw
7ad150575f74baaf80af542d9d6b614539faeb39b9ac6f3a4748fe150ab59a67  firmware/2GB/hwsetting.raw
dbb44b38c5c5ec1db4c80b10dbd9f294389c67e132bd70a18c5df5bed9181d4c  firmware/1GB/Bind/hwsetting.bin
3318d415ec07d54c7e27a9f2d578ac83b2d5492e5c5705b8df42508a5b11a8fd  firmware/2GB/Bind/hwsetting.bin
SHA
# Verify the exact installed helper/script as well as both firmware variants.
(cd "%{buildroot}"; sha256sum ./usr/libexec/bpi-m4-spi-image ./usr/sbin/bpi-m4-spi \
    ./usr/lib/bpi-m4/spi/{SPICRC.BIN,handoff-template.bin} \
    ./usr/lib/bpi-m4/spi/{1,2}GB/{boot.bin,header-key.bin,uboot.config,build-info,layout.json} \
    >usr/lib/bpi-m4/spi/SHA256SUMS)
base=$PWD
mkdir format-checks
cd format-checks
for size in 0 1 15 16 55 56 63 64 65 127 128 4096; do
    head -c "$size" /dev/zero >input
    "$base/sha-reference" input reference-pad reference-digest >sha.log
    "$base/spi-tools" pad input padding digest
    cmp padding reference-pad
    cmp digest reference-digest
done
for vector in 0 1; do
    if (( vector == 0 )); then
        cp "$base/vendor/image/aes_module_id.bin" module
        cp "$base/vendor/image/aes_sck_flash.bin" sck
        cp "$base/vendor/image/aes_vendor_id.bin" vendor-id
    else
        printf 0123456789abcdef >module
        printf fedcba9876543210 >sck
        printf rt1395-test-data >vendor-id
    fi
    for size in 16 64 96 4096; do
        head -c "$size" /dev/zero >input
        "$base/spi-tools" obfuscate module sck vendor-id input aes-$vector-$size.bin
    done
done
sha256sum --check --strict <<'SHA'
05ea8f7c8f8e97495dd8a61dfc5ed259566fb826a3f84647d5beeb3bc6c7adc2  aes-0-16.bin
2049c7e0551067dd5cb1acf6f6148a6792337e58bdac9f409eb6d8965f7b596d  aes-0-64.bin
fa35103705760018c57c29c3fadbe80c8a227e349bc53bdc6942dbc261b9a62e  aes-0-96.bin
51560a61390027ef5a1761187b359d1a34cc37e2674adc78f885278fb3be0ced  aes-0-4096.bin
c4db8fcbfdc17a37b52a67b860972ee5d630d935f2c8c1c364e27b2ae3a6dba6  aes-1-16.bin
e5bdbdece982e7219e0c9e6e86c947e608e3aba5948c169cdc8e3f3f0d3c7cbb  aes-1-64.bin
d02107d69be642165aeaec848bd3984d2a9845676eef314c787675400fd10991  aes-1-96.bin
1a38217c458af5659e78e5db05871bd715d19e6c8fbe1a40d3c7e6aae01586ac  aes-1-4096.bin
SHA
mkdir reference-bin
cat >reference-bin/openssl <<'SH'
#!/usr/bin/bash
set -euo pipefail
if [[ $1 == rsautl && $2 == -encrypt && $3 == -inkey && $5 == -raw && $6 == -in && $# == 7 ]]; then
    exec /usr/bin/openssl pkeyutl -encrypt -inkey "$4" -pkeyopt rsa_padding_mode:none -in "$7"
fi
exec /usr/bin/openssl "$@"
SH
chmod +x reference-bin/openssl
export PATH="$PWD/reference-bin:$PATH"
sed '/^use Switch/d' "$base/vendor/tools/script/gen_rsa_pattern64_0001.pl" >rsa-reference.pl
for name in rsa_key_2048.pem rsa_key_2048.fw.pem rsa_key_2048.tee.pem; do
    key="$base/vendor/image/$name"
    /usr/bin/openssl rsa -text -in "$key" -out key.text 2>rsa.log
    /usr/bin/openssl pkeyutl -sign -inkey "$key" -in digest -pkeyopt rsa_padding_mode:pkcs1 -out signature
    perl rsa-reference.pl --key key.text --msg signature --binary >>rsa.log 2>&1
    cat msg.bin RRModN.bin np_inv32.bin >reference-signature
    "$base/spi-tools" sign "$key" digest signed
    cmp signed reference-signature
done
printf 'PASS: both RAM variants; ELF/mailbox/boot contract; DDR/FSBL; 12 SHA, 8 AES, 3 RSA references.\n'

%files
%license library-licenses/* bpi-m4-spi/LICENSE.md bpi-m4-spi/licenses/GPL-2.0.txt Licenses/README
%doc bpi-m4-spi/README.md bpi-m4-spi/docs/SPI-INSTALL.md bpi-m4-spi/docs/PROVENANCE.md
%{_prefix}/lib/bpi-m4/spi
%{_libexecdir}/bpi-m4-spi-image
%{_sbindir}/bpi-m4-spi
%dir %{_localstatedir}/lib/bpi-m4-spi

%changelog
* Mon Nov 30 2026 user <user@localhost> - 2027.01~rc3-1
- Build both RAM variants natively in COPR; consolidate packing and checks.
- Show repository/revision in the banner; use a native image helper and mtd-utils.
