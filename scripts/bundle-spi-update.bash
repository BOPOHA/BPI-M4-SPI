#!/usr/bin/bash
# SPDX-License-Identifier: GPL-2.0-or-later
set -Eeuo pipefail
(( $# == 3 )) || { echo 'Usage: bundle-spi-update.bash LOADER_DIR DRAM OUTPUT_DIR' >&2; exit 2; }
loader=$(realpath "$1") dram=$2 output=$3
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
[[ $dram == 1 || $dram == 2 ]]
[[ $(jq -r .dram_gib "$loader/build-audit.json") == "$dram" ]]
[[ ! -e $output ]]
(cd "$loader"; sha256sum --check --strict SHA256SUMS bpi-m4-spi.rpm.sha256)
mkdir -p "$output"
stage="$output/bpi-m4-spi-${dram}GB"
mkdir -m 700 "$stage"
cp "$loader/"{spi-boot-region.bin,spi-layout.json,header-key.bin,build-audit.json,bpi-m4-spi.rpm} "$stage/"
cp "$loader/"{SPICRC.BIN,handoff-template.bin} "$stage/"
cp "$repo/scripts/"{bpi-m4-install-spi,bpi-m4-spi-local,prepare-spi-update.py} "$stage/"
cp "$repo/docs/SPI-INSTALL.md" "$stage/INSTALL.md"
cp "$repo/docs/SPI-LOCAL.md" "$stage/LOCAL.md"
cp "$repo/licenses/GPL-2.0.txt" "$stage/COPYING"
chmod 755 "$stage/"{bpi-m4-install-spi,bpi-m4-spi-local,prepare-spi-update.py}
(cd "$stage"; sha256sum spi-boot-region.bin spi-layout.json header-key.bin build-audit.json \
    bpi-m4-spi.rpm bpi-m4-install-spi bpi-m4-spi-local prepare-spi-update.py INSTALL.md LOCAL.md COPYING \
    SPICRC.BIN handoff-template.bin >SHA256SUMS)
tar --sort=name --owner=0 --group=0 --numeric-owner -C "$output" \
    -czf "$output/bpi-m4-spi-${dram}GB.tar.gz" "bpi-m4-spi-${dram}GB"
(cd "$output"; sha256sum "bpi-m4-spi-${dram}GB.tar.gz" >"bpi-m4-spi-${dram}GB.tar.gz.sha256")
