# TODO: read-only eMMC boot in the modern SPI loader

Status: not implemented, 2026-11-29. This task is separate from
[SPI installation and rollback](SPI-UPDATE.md). The Linux RW driver and early
root-mount work belong to
[BPI-M4-COPR's eMMC TODO](https://github.com/BOPOHA/BPI-M4-COPR/blob/main/docs/EMMC-RW.md).
They are prerequisites for a usable RW eMMC OS; SPI reader development and
read-only tests can proceed in parallel. Do not claim OS support from either
component alone.

## Starting state and decisions

Original BPI-M4 / RTD1395, 2 GiB, Fedora 45 aarch64. Modern SPI is pinned
U-Boot v2027.01-rc3 with retained vendor DDR/FSBL. It reads SD only:
`src/spi/spi-boot.c:do_bpispiboot()` calls `find_mmc_device(0)` and passes
SD-specific CID, capacity and write bounds in `bpi_sd_args`.
`src/spi/sd-init.c` and `src/u-boot/sd.c` implement the read-only SD controller.
An ext4 root containing `/boot/extlinux/extlinux.conf` is sufficient; there is
no need for FAT or an eMMC U-Boot second stage when booting through our SPI.

Linux currently sees the internal card as `/dev/mmcblk1`, `8GTF4R`, CID
`150100384754463452067cbd8cc79813`, 7,818,182,656 bytes. The owner confirmed
on 2026-11-29 that this development eMMC is disposable and authorized read/
write, partitioning and mount tests without backup. Preserve SD recovery and
SPI backups. This permission does not apply to another user's eMMC.

Follow AGENTS.md: agents never execute sudo or hardware flash operations;
prepare commands and wait for the operator's results. No SPI update is
authorized merely by this TODO. Keep the repositories independent.

## Work sequence

1. Implement a separate read-only RTD1395 eMMC host in U-Boot. Use the pinned
   vendor `linux-rtk/drivers/mmc/host/rtkemmc.c` and `u-boot-rtk` host source
   for register semantics, and COPR's clock/DMA evidence. Do not reuse the SD
   register backend: eMMC is DesignWare MSHC at `0x98012000`, inherited PLL
   80 MHz (`PLL_EMMC3=00464388`), CKGEN `00002100`, VERID `5342290a`, HCON
   `00c46d41`. Initially retain one-bit legacy transfers, at most 20 MHz,
   bounded coherent DMA and strict busy/completion/error handling. No SPI-side
   eMMC writes, boot-partition changes, tuning or PLL reprogramming are needed.
2. Register the reader through `src/spi/board.dts`, `Kconfig`, `Makefile` and
   `defconfig`; add new sources to `packaging/bpi-m4-spi.spec` and the source
   staging in `scripts/build-spi.bash`. Preserve payload-size checks.
3. Extend boot-device selection. Default to SD recovery when a bootable SD is
   present, and eMMC when SD is absent. Provide an explicit operator eMMC
   selection for testing with SD inserted. Device selection is based on host/
   card type, not an assumed Linux mmc index. Preserve the current behavior of
   returning to the console after a selected kernel boot fails; do not silently
   boot another OS or add a persistent environment dependency.
4. Scan each chosen device's bounded partitions and extlinux config, retaining
   PARTUUID root selection. Coordinate a storage-type/CID/full-capacity/write-
   policy argument contract with COPR's initramfs. Preserve compatibility with
   older SD packages using `${bpi_sd_args}`. Pass eMMC-specific arguments only
   for eMMC, and reject duplicate/cloned root identities during preparation.
5. Preserve the 0x100000 CPU0 entry, verified 112-byte secondary loop at
   0x30000, mailbox contract, RAM fixups, MAC policy and Media handoff v1.
   Extend the actual-function boot tests under `tests/`; exercise SD-present,
   SD-absent, explicit eMMC selection, malformed partitions, read errors and
   boot failure without changing existing SD behavior.
6. Run `make checks`, `make test`, and `make spi SPI_DRAM_GIB=2 JOBS=8` as a
   regular user through `/usr/bin/mock`. Build the 1 GiB variant separately
   before advertising it. Packaging/build success is not hardware validation.
7. Once Linux RW and early eMMC root support pass, have IMAGE prepare a
   distinct-identity eMMC OS with one ext4 partition. Use the separately
   reviewed SPI installation/rollback procedure, performed manually. Cold boot
   without SD, verify eMMC root RW, SSH, four CPUs and expected RAM. Test DNF
   kernel updates/reboot and restoring SD recovery with both media attached.

## Done when

The loader reads kernel/DTB/initramfs from eMMC and reaches a verified eMMC RW
root without SD; SD recovery and rollback still work; root identities are
unambiguous; both profile boot bundles and updates work. Record exact loader,
RPM, source and device identities with UART/SSH evidence in `docs/VALIDATION.md`
and `docs/validation.json`. Keep untested cases explicit.
