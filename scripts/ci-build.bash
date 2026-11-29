#!/usr/bin/bash
# SPDX-License-Identifier: GPL-2.0-or-later
# Root setup is confined to a disposable CI container. Mock runs as builder.
set -Eeuo pipefail
[[ $EUID == 0 && -n ${GITHUB_ACTIONS:-} ]] || { echo 'CI container setup only.' >&2; exit 1; }
dnf -y install mock mock-core-configs rpkg rpm-build git jq bzip2 gzip cpio \
    python3 gcc make openssl util-linux
useradd -m -G mock builder
chown -R builder:builder /repo
# The hosted VM's privileged container provides the sandbox; simple chroots
# avoid nesting systemd-nspawn under Docker.
printf "\nconfig_opts['isolation'] = 'simple'\n" >>/etc/mock/site-defaults.cfg
cd /repo
case $1 in
    loader)
        runuser -u builder -- make checks
        runuser -u builder -- make spi "SPI_DRAM_GIB=$2" JOBS=8
        runuser -u builder -- make test
        ;;
    installer) runuser -u builder -- ./scripts/build-spi-installer.bash ;;
    *) exit 2 ;;
esac
