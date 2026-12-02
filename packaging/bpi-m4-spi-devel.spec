%global debug_package %{nil}
%global _build_id_links none
%global _binary_payload w9.gzdio
%global _buildshell /bin/bash
Name: bpi-m4-spi-devel
Version: 1
Source99: source-revision
%global source_revision %(cat %{SOURCE99} 2>/dev/null || printf unknown)
Release: 3.git%{source_revision}%{?dist}
Summary: Build tools and board compatibility data for BPI-M4 SPI
License: GPL-2.0-or-later
URL: https://github.com/BOPOHA/BPI-M4-SPI
Source0: bpi-m4-spi-port.tar.gz
ExclusiveArch: aarch64
BuildRequires: gcc
BuildRequires: openssl-devel
BuildRequires: python3

%description
Native loader packing tool, metadata writer, and board compatibility hashes.
This package is a build dependency for bpi-m4-spi. It contains no vendor boot
code, DDR firmware, or encrypted FSBL. Board users do not need this package.

%prep
%setup -q -n bpi-m4-spi

%build
gcc %{build_cflags} -std=gnu11 -Wall -Wextra -Werror src/spi/loader-pack.c \
    %{build_ldflags} -lcrypto -o loader-pack

%install
install -Dpm0755 loader-pack %{buildroot}%{_libexecdir}/bpi-m4-spi-devel/loader-pack
install -Dpm0755 scripts/spi-metadata.py %{buildroot}%{_libexecdir}/bpi-m4-spi-devel/spi-metadata
install -Dpm0644 data/spi-compatibility.json %{buildroot}%{_datadir}/bpi-m4-spi-devel/compatibility.json

%check
SPI_PACK_TOOL="$PWD/loader-pack" PYTHONDONTWRITEBYTECODE=1 \
    python3 -m unittest discover -s tests -p test_loader_pack.py -v

%files
%license LICENSE.md licenses/GPL-2.0.txt
%doc docs/BUILD.md
%{_libexecdir}/bpi-m4-spi-devel
%{_datadir}/bpi-m4-spi-devel

%changelog
* Wed Dec 02 2026 Anatolii Vorona <vorona.tolik@gmail.com> - 1-3
- Keep the development package documentation and test discovery current.

* Tue Dec 01 2026 Anatolii Vorona <vorona.tolik@gmail.com> - 1-2
- Include current build and update documentation.
