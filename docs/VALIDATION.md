# Validation and release status

The independent SPI build passed U-Boot compilation, source/configuration checks,
packer/crypto comparisons, DDR/FSBL checks, layout and secondary-entry disassembly.
All four controller fault regressions passed in regular-user Mock. Exact source,
artifact and tool identities are in [validation.json](validation.json).

The SPI installer now has twelve passing regressions, including the actual
MTD apply/program functions with injected erase/write faults, baseline mismatch,
no-op detection and restoration. The 2 GiB bundle build passed in regular-user
Mock. Preparing from the saved original 16 MiB chip captures preserved outer
bytes and extracted the exact historically tested 527,776-byte RAM writer;
the generated 76-byte handoff also matched the tested helper byte for byte.
No SPI was flashed in this work. The new Linux 4.9 SSH/MTD path and original
device installation/restoration cold boots remain unqualified. Use
[SPI-INSTALL.md](SPI-INSTALL.md) to record the first user's test.

[GitHub run 46292527461](https://github.com/BOPOHA/BPI-M4-SPI/actions/runs/46292527461)
passed both RAM variant builds, native ARM64 static helper checks, all twelve
regressions and bundle assembly. Both downloaded bundles passed their outer
and contained SHA256 checks; the packaged 2 GiB preparer accepted the saved
original capture and the packaged 1 GiB preparer rejected that 2 GiB DDR state.
Artifact links and hashes are recorded in `validation.json` and the user guide.

Board-local preparation and rollback now pass fourteen regressions both locally
and in regular-user Mock. The new flow verifies the bundle and original stage,
captures the current chip twice, generates a manual apply command and carries
the original UART recovery helpers with regenerated rollback image hashes.
Integration fixtures reject missing checksums, mismatched captures, overwritten
work directories and changed original images; their fake MTD helper rejects
any attempt to call apply during preparation. Local bundle assembly and every
contained hash passed. This is software evidence; no physical SPI read or write
was performed for the board-local flow. See [SPI-LOCAL.md](SPI-LOCAL.md).

Historical hardware results describe earlier installed artifacts, not a rebuilt
release candidate:

- [CPU-fix cold boots and kernel lifecycle](https://github.com/BOPOHA/BPI-M4-fc/blob/ab5375ceb78cdb83a8fc3d87257f866a81a5d35d/docs/hardware/spi-cpu-flash-2026-11-26.md)
- [Server/Media handoff and full-chip readback](https://github.com/BOPOHA/BPI-M4-fc/blob/ab5375ceb78cdb83a8fc3d87257f866a81a5d35d/docs/hardware/spi-modes-flash-2026-11-27.md)
- [Backup and installed-header audit](https://github.com/BOPOHA/BPI-M4-fc/blob/ab5375ceb78cdb83a8fc3d87257f866a81a5d35d/docs/hardware/spi-backup-2026-11-26.md)
- [USB recovery observations](https://github.com/BOPOHA/BPI-M4-fc/blob/ab5375ceb78cdb83a8fc3d87257f866a81a5d35d/docs/hardware/usb-rescue-2026-11-27.md)

Vendor redistribution rights and new hardware qualification remain unresolved.
Build checks do not establish either. No release binary is published by this cleanup.
