# Validation and release status

The independent SPI build passed U-Boot compilation, source/configuration checks,
packer/crypto comparisons, DDR/FSBL checks, layout and secondary-entry disassembly.
All four controller fault regressions passed in regular-user Mock. Exact source,
artifact and tool identities are in [validation.json](validation.json).

The current Linux updater uses upstream distribution `mtd-utils`, rather than
an in-repository C flasher. Software checks exercise read-only local and SSH
preparation, `flashcp -p` delegation, complete readback, stale-baseline/no-op
checks, failure restoration and regeneration of original UART recovery helpers.
All thirteen regressions passed locally and in regular-user Mock. Local
bundle assembly and complete file hashes passed. Hardware reads, writes and
rollback with this backend remain unqualified.

Earlier runs [46292527461](https://github.com/BOPOHA/BPI-M4-SPI/actions/runs/46292527461)
and [46320155502](https://github.com/BOPOHA/BPI-M4-SPI/actions/runs/46320155502)
passed their historical 12/14-test suites and artifact checks, including the
now-retired static helper. These are historical results, not downloads for the
current `mtd-utils` guide. The earlier source and hashes remain in Git history
and `validation.json`. Use a successful newer workflow run and
[SPI-LOCAL.md](SPI-LOCAL.md) or [SPI-INSTALL.md](SPI-INSTALL.md).

Historical hardware results describe earlier installed artifacts, not a rebuilt
release candidate:

- [CPU-fix cold boots and kernel lifecycle](https://github.com/BOPOHA/BPI-M4-fc/blob/ab5375ceb78cdb83a8fc3d87257f866a81a5d35d/docs/hardware/spi-cpu-flash-2026-11-26.md)
- [Server/Media handoff and full-chip readback](https://github.com/BOPOHA/BPI-M4-fc/blob/ab5375ceb78cdb83a8fc3d87257f866a81a5d35d/docs/hardware/spi-modes-flash-2026-11-27.md)
- [Backup and installed-header audit](https://github.com/BOPOHA/BPI-M4-fc/blob/ab5375ceb78cdb83a8fc3d87257f866a81a5d35d/docs/hardware/spi-backup-2026-11-26.md)
- [USB recovery observations](https://github.com/BOPOHA/BPI-M4-fc/blob/ab5375ceb78cdb83a8fc3d87257f866a81a5d35d/docs/hardware/usb-rescue-2026-11-27.md)

Vendor redistribution rights and new hardware qualification remain unresolved.
Build checks do not establish either. No release binary is published by this cleanup.
