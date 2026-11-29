%global debug_package %{nil}
%global _build_id_links none
Name: bpi-m4-spi-installer
Version: 1
Release: 1
Summary: Static userspace NOR MTD helper for original BPI-M4 Linux
License: GPL-2.0-or-later
Source0: spi-mtd.c
BuildRequires: gcc
BuildRequires: glibc-static
BuildRequires: kernel-headers
BuildRequires: binutils
AutoReqProv: no

%description
Experimental bounded SPI updater. Captures the whole chip twice and verifies
full readback after programming. Explicit apply is required for hardware writes.
Linux 4.9 driver qualification must be recorded separately.

%prep
cp %{SOURCE0} .

%build
gcc -O2 -std=gnu11 -Wall -Wextra -Werror -static spi-mtd.c -o spi-mtd

%install
install -Dpm0755 spi-mtd %{buildroot}/usr/libexec/bpi-m4/spi-mtd

%check
! readelf -l spi-mtd | grep -Fq INTERP
! readelf -d spi-mtd | grep -Fq NEEDED
./spi-mtd >usage.txt 2>&1 && exit 1 || test "$?" = 1
grep -Fq 'Usage: spi-mtd' usage.txt

%files
/usr/libexec/bpi-m4/spi-mtd
