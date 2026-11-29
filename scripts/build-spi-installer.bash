#!/usr/bin/bash
# SPDX-License-Identifier: GPL-2.0-or-later
set -Eeuo pipefail
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
cd "$repo"
[[ $EUID != 0 ]] || { echo 'Run as your regular user.' >&2; exit 1; }
[[ $(uname -m) == aarch64 ]] || { echo 'Build this static helper on a native ARM64 host.' >&2; exit 1; }
work=work/rpms/installer
mkdir -p "$work/SOURCES" "$work/srpm-result" "$work/result" out/installer
cp src/installer/spi-mtd.c "$work/SOURCES/"
id=$(sha256sum src/installer/spi-mtd.c)
./scripts/build-srpm.bash "$repo/packaging/rpkg.conf" "$repo/packaging/bpi-m4-spi-installer.spec" \
    "$repo/$work" "${id:0:12}" server 1
srpms=("$work/srpm-result/"*.src.rpm)
(( ${#srpms[@]} == 1 ))
./scripts/build-rpm.bash /etc/mock/fedora-45-aarch64.cfg "$repo/${srpms[0]}" \
    "$repo/$work" "bpi-m4-spi-installer-${id:0:12}" 4
rpms=("$work/result/"*.aarch64.rpm)
(( ${#rpms[@]} == 1 ))
mkdir -p "$work/extract"
(cd "$work/extract"; rpm2cpio "$repo/${rpms[0]}" | cpio --quiet -idm --no-absolute-filenames)
cp "$work/extract/usr/libexec/bpi-m4/spi-mtd" out/installer/spi-mtd-aarch64
cp "${rpms[0]}" out/installer/
(cd out/installer; sha256sum spi-mtd-aarch64 >SHA256SUMS)
